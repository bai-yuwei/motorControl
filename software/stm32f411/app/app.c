#include "app.h"
#include "diagnostic.h"
#include "main.h"
#ifdef F411_TIM1_ZERO
#include "tim1_preload.h"
static tim1_preload zero_timer;
#endif
#ifdef F411_ENCODERS
#include "encoder_port.h"
#endif

extern TIM_HandleTypeDef htim2;
extern TIM_HandleTypeDef htim5;
static volatile diagnostic stats;
static diag_io io;
static uint32_t last_check;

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

/* 检查四路引脚和 TIM1 隔离状态。仅双零诊断允许内部计数，全部安全返回真。 */
static bool outputs_low(void)
{
#ifdef F411_TIM1_ZERO
    if (zero_timer.running) {
        return tim1_preload_poll(&zero_timer) && (GPIOB->IDR & SCK_PINS) == 0u;
    }
#endif
    return (RCC->APB2RSTR & RCC_APB2RSTR_TIM1RST) != 0u &&
           (GPIOA->IDR & PWM_PINS) == 0u && (GPIOB->IDR & SCK_PINS) == 0u;
}

/* 每条故障路径当场保持 TIM1 复位并清空输出锁存器，不依赖下一次中断。 */
static void force_low(void)
{
#ifdef F411_TIM1_ZERO
    tim1_preload_stop(&zero_timer);
#else
    __HAL_RCC_TIM1_FORCE_RESET();
    GPIOA->BSRR = (uint32_t)PWM_PINS << 16;
#endif
    GPIOB->BSRR = (uint32_t)SCK_PINS << 16;
#ifdef F411_SENSORS
    sensors_inhibit();
#endif
}

#ifdef F411_WATCHDOG
/* 仅供无动力台架注入。LSI 标称 32 kHz，分频 32，100 个计数约 100 ms。 */
#define PROGRESS_LIMIT_MS 10u
static IWDG_HandleTypeDef watchdog = {
    .Instance = IWDG, .Init = {.Prescaler = IWDG_PRESCALER_32, .Reload = 99u}
};
static volatile uint32_t refresh_us;
static uint32_t refresh_ms, refresh_tick;

/* TIM5 已启动，TIM2 尚未启动。软件启动模式下只启动一次，不改选项字节。 */
static bool start_watchdog(void)
{
    if (!(FLASH->OPTCR & FLASH_OPTCR_WDG_SW) || HAL_IWDG_Init(&watchdog) != HAL_OK) {
        diag_fail(&stats, WATCHDOG_FAILED, TIM5->CNT);
        return false;
    }
    refresh_us = TIM5->CNT;
    refresh_ms = HAL_GetTick();
    refresh_tick = stats.ticks;
    return true;
}

/* 从中断和主循环两侧检查刷新间隔（µs）。即使主循环恢复也禁止补喂。 */
static void check_progress(uint32_t now_us)
{
    if (stats.state == STANDBY && now_us - refresh_us >= PROGRESS_LIMIT_MS * 1000u) {
        diag_fail(&stats, SUPERVISION_LOST, now_us);
    }
}

/* 只在一轮主循环末尾刷新。判定至写入在同一个临界区内，中断永不喂狗。 */
static void service_watchdog(void)
{
    if (stats.state != STANDBY || HAL_GetTick() == refresh_ms) {
        return;
    }
    __disable_irq();
    const uint32_t now_us = TIM5->CNT;
    const uint32_t now_ms = HAL_GetTick();
    diag_check_liveness(&stats, now_us);
    check_progress(now_us);
    if (now_ms - refresh_ms >= PROGRESS_LIMIT_MS) {
        diag_fail(&stats, SUPERVISION_LOST, now_us);
    }
    if (!outputs_low()) {
        diag_fail(&stats, OUTPUT_HIGH, now_us);
    }
    if (stats.state == STANDBY && stats.ticks != refresh_tick &&
        now_us != refresh_us && !(TIM2->SR & TIM_SR_UIF)) {
        if (HAL_IWDG_Refresh(&watchdog) == HAL_OK) {
            refresh_us = now_us;
            refresh_ms = now_ms;
            refresh_tick = stats.ticks;
        } else {
            diag_fail(&stats, WATCHDOG_FAILED, now_us);
        }
    }
    if (stats.state == FAULT) {
        force_low();
    }
    __enable_irq();
}
#endif

/* TIM2 中断用户区入口，采样 TIM5 微秒计数，不等待外设。 */
void app_tick_begin(void)
{
    const uint32_t now = TIM5->CNT;
    diag_tick(&stats, now, outputs_low());
#ifdef F411_TIM1_ZERO
    /* 每毫秒至少一次自然更新。缺拍即锁存，禁止沿用上一次双零确认。 */
    if (stats.state == STANDBY) {
        const uint32_t seq = zero_timer.zero_seq;
        if (!seq || zero_timer.zero_ack != seq) {
            diag_fail(&stats, TICK_LOST, now);
        } else if (!tim1_preload_zero(&zero_timer, seq == UINT32_MAX ? 1u : seq + 1u)) {
            diag_fail(&stats, OUTPUT_HIGH, now);
        }
    }
#endif
    if (stats.state == FAULT) {
        force_low();
        return;
    }
#ifdef F411_ENCODERS
    encoder_tick(now);
#endif
#ifdef F411_SENSORS
    sensors_tick(now);
#endif
}

/* HAL 清中断标志后检查下一拍是否已挂起，统计用户区间的耗时。 */
void app_tick_end(void)
{
    const uint32_t now = TIM5->CNT;
#ifdef F411_TIM1_ZERO
    if (stats.state == STANDBY && !outputs_low()) {
        diag_fail(&stats, OUTPUT_HIGH, now);
    }
#endif
    diag_finish(&stats, now, (TIM2->SR & TIM_SR_UIF) != 0u);
#ifdef F411_WATCHDOG
    check_progress(now);
#endif
    if (stats.state == FAULT) {
        force_low();
    }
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
void app_start(void)
{
    HAL_RCC_EnableCSS();
    bool ready = HAL_RCC_GetHCLKFreq() == 100000000u &&
                 HAL_RCC_GetPCLK1Freq() == 50000000u &&
                 HAL_RCC_GetPCLK2Freq() == 100000000u &&
                 TIM2->PSC == 99u && TIM2->ARR == TICK_US - 1u &&
                 TIM5->PSC == 99u && TIM5->ARR == UINT32_MAX &&
                 USART2->BRR == 434u && outputs_low();
    ready = ready && HAL_TIM_Base_Start(&htim5) == HAL_OK;
#ifdef F411_TIM1_ZERO
    ready = ready && tim1_preload_start(&zero_timer, 1u);
#endif
#ifdef F411_WATCHDOG
    if (io.reset_flags & RCC_CSR_IWDGRSTF) {
        diag_fail(&stats, WATCHDOG_RESET, TIM5->CNT);
        ready = false;
    }
#endif
#ifdef F411_ENCODERS
    ready = ready && encoder_start();
#endif
#ifdef F411_SENSORS
    ready = ready && sensors_start();
#endif
#ifdef F411_WATCHDOG
    ready = ready && start_watchdog();
#endif
    /* 初始化写 EGR 可能留下 UIF，不能把它当作第 0 拍。 */
    TIM2->CNT = 0;
    __HAL_TIM_CLEAR_FLAG(&htim2, TIM_FLAG_UPDATE);
    HAL_NVIC_ClearPendingIRQ(TIM2_IRQn);
    diag_start(&stats, ready, TIM5->CNT);
    if (ready && HAL_TIM_Base_Start_IT(&htim2) != HAL_OK) {
        diag_fail(&stats, INIT_FAILED, TIM5->CNT);
    }
    if (stats.state == FAULT) {
        force_low();
    }
    last_check = HAL_GetTick();
}

/* 主循环推进一次外设、停摆检查和诊断，不等待下一拍。 */
void app_poll(void)
{
    const uint32_t now = HAL_GetTick();
    if (last_check != now) {
        last_check = now;
        __disable_irq();
        diag_check_liveness(&stats, TIM5->CNT);
        if (stats.state == FAULT) {
            force_low();
        }
        __enable_irq();
    }
#ifdef F411_ENCODERS
    if (stats.state == STANDBY) {
        encoder_poll();
    }
#endif
#ifdef F411_SENSORS
    if (stats.state == STANDBY) {
        sensors_poll();
    }
#endif
    poll_uart();
#ifdef F411_WATCHDOG
    service_watchdog();
#endif
}

/* CubeMX 用户区入口，应用只启动一次。 */
void app_run(void)
{
    app_start();
    for (;;) {
        app_poll();
    }
}
