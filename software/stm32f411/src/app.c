#include "app.h"
#include "diagnostic.h"
#include "main.h"
#ifdef F411_ENCODERS
#include "encoder_port.h"
#endif

extern TIM_HandleTypeDef htim2;
extern TIM_HandleTypeDef htim5;
static volatile diagnostic stats;
static diag_io io;

#define PWM_PINS (RPWM_Pin | LPWM_Pin)
#define SCK_PINS (HX1_SCK_Pin | HX2_SCK_Pin)

typedef char check_rev_b_pins[(RPWM_Pin == GPIO_PIN_8 && LPWM_Pin == GPIO_PIN_9 &&
                               HX1_SCK_Pin == GPIO_PIN_0 && HX2_SCK_Pin == GPIO_PIN_12) ? 1 : -1];

/* 在 HAL 和晶振初始化前锁住 TIM1，先清输出锁存器再切换到推挽输出。 */
void app_early(void)
{
    __HAL_RCC_TIM1_FORCE_RESET();
    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_GPIOB_CLK_ENABLE();
    GPIOA->BSRR = (uint32_t)PWM_PINS << 16;
    GPIOB->BSRR = (uint32_t)SCK_PINS << 16;
    GPIO_InitTypeDef pins = { .Pin = PWM_PINS, .Mode = GPIO_MODE_OUTPUT_PP,
                              .Pull = GPIO_NOPULL, .Speed = GPIO_SPEED_FREQ_LOW };
    HAL_GPIO_Init(GPIOA, &pins);
    pins.Pin = SCK_PINS;
    HAL_GPIO_Init(GPIOB, &pins);
    io.reset_flags = RCC->CSR & 0xfe000000u;
    __HAL_RCC_CLEAR_RESET_FLAGS();
}

/* 静态禁能期间，检查定时器复位状态及四路引脚电平，全部安全返回真。 */
static bool outputs_low(void)
{
    return (RCC->APB2RSTR & RCC_APB2RSTR_TIM1RST) != 0u &&
           (GPIOA->IDR & PWM_PINS) == 0u && (GPIOB->IDR & SCK_PINS) == 0u;
}

/* TIM2 中断用户区入口，采样 TIM5 微秒计数，不等待外设。 */
void app_tick_begin(void)
{
    const uint32_t now = TIM5->CNT;
    diag_tick(&stats, now, outputs_low());
#ifdef F411_ENCODERS
    encoder_tick(now);
#endif
#ifdef F411_SENSORS
    sensors_tick(now);
#endif
    if (stats.state == FAULT) {
        __HAL_RCC_TIM1_FORCE_RESET();
        GPIOA->BSRR = (uint32_t)PWM_PINS << 16;
        GPIOB->BSRR = (uint32_t)SCK_PINS << 16;
    }
}

/* HAL 清中断标志后检查下一拍是否已挂起，统计用户区间的耗时。 */
void app_tick_end(void)
{
    diag_finish(&stats, TIM5->CNT, (TIM2->SR & TIM_SR_UIF) != 0u);
}

/* 主循环以毫秒为单位安排诊断输出。逐字节轮询，不等待串口，不解释接收数据。 */
static void poll_uart(void)
{
#ifdef F411_SENSORS
    static char line[DIAG_CAPACITY + ENCODER_CAPACITY + SENSOR_CAPACITY];
#elif defined(F411_ENCODERS)
    static char line[DIAG_CAPACITY + ENCODER_CAPACITY];
#else
    static char line[DIAG_CAPACITY];
#endif
    static size_t used, sent;
    static uint32_t last_ms;
    static bool first = true;
    const uint32_t sr = USART2->SR;
    const uint32_t err = USART_SR_ORE | USART_SR_NE | USART_SR_FE | USART_SR_PE;
    if (sr & (USART_SR_RXNE | err)) {
        (void)USART2->DR;
        io.discarded += (sr & USART_SR_RXNE) != 0u;
        io.errors += (sr & err) != 0u;
    }
    const uint32_t now_ms = HAL_GetTick();
    if (sent == used && (first || now_ms - last_ms >= DIAG_PERIOD_MS)) {
        first = false;
        last_ms = now_ms;
        __disable_irq();
        const diagnostic s = stats;
#ifdef F411_ENCODERS
        encoder_snapshot enc = encoder_latest();
#endif
#ifdef F411_SENSORS
        sensor_snapshot sensors = sensors_latest();
#endif
        __enable_irq();
        used = diag_report(line, &s, &io);
#ifdef F411_ENCODERS
        if (s.state != STANDBY) {
            enc.hall.valid = false;
            enc.joint.angle.valid = false;
        }
        used += encoder_report(line + used, &enc);
#endif
#ifdef F411_SENSORS
        if (s.state != STANDBY) {
            sensors.e5.value.valid = sensors.e6.value.valid = sensors.adc.valid = false;
        }
        used += sensor_report(line + used, &sensors);
#endif
        sent = 0;
    }
    if (sent < used && (sr & USART_SR_TXE)) {
        USART2->DR = (uint8_t)line[sent++];
    }
}

/* 核对生成配置，最后启动节拍。初始化失败只保留可用的只读诊断。 */
void app_run(void)
{
    HAL_RCC_EnableCSS();
    bool ready = HAL_RCC_GetHCLKFreq() == 100000000u &&
                 HAL_RCC_GetPCLK1Freq() == 50000000u &&
                 HAL_RCC_GetPCLK2Freq() == 100000000u &&
                 TIM2->PSC == 99u && TIM2->ARR == TICK_US - 1u &&
                 TIM5->PSC == 99u && TIM5->ARR == UINT32_MAX &&
                 USART2->BRR == 434u && outputs_low();
    ready = ready && HAL_TIM_Base_Start(&htim5) == HAL_OK;
#ifdef F411_ENCODERS
    ready = ready && encoder_start();
#endif
#ifdef F411_SENSORS
    ready = ready && sensors_start();
#endif
    /* 初始化写 EGR 可能留下 UIF，不能把它当作第 0 拍。 */
    TIM2->CNT = 0;
    __HAL_TIM_CLEAR_FLAG(&htim2, TIM_FLAG_UPDATE);
    HAL_NVIC_ClearPendingIRQ(TIM2_IRQn);
    diag_start(&stats, ready, TIM5->CNT);
    if (ready && HAL_TIM_Base_Start_IT(&htim2) != HAL_OK) {
        diag_fail(&stats, INIT_FAILED, TIM5->CNT);
    }
    uint32_t last_check = HAL_GetTick();
    for (;;) {
        const uint32_t now = HAL_GetTick();
        if (last_check != now) {
            last_check = now;
            __disable_irq();
            diag_check_liveness(&stats, TIM5->CNT);
            __enable_irq();
        }
#ifdef F411_ENCODERS
        encoder_poll();
#endif
#ifdef F411_SENSORS
        if (stats.state == STANDBY) {
            sensors_poll();
        }
#endif
        poll_uart();
    }
}
