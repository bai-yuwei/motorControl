#include "app.h"
#include "diag_uart.h"
#include "diagnostic.h"
#include "main.h"
#include "output_safety.h"
#include "app_log.h"
#ifdef F411_WATCHDOG
#include "watchdog.h"
#endif
#ifdef F411_ENCODERS
#include "encoder_port.h"
#endif
#ifdef F411_SENSORS
#include "sensors.h"
#endif

extern TIM_HandleTypeDef htim2;
extern TIM_HandleTypeDef htim5;
static volatile diagnostic stats;
static diag_io io;
static uint32_t last_check;
static step_log tick_log;
static step_log_record record;
static bool log_frozen;
static jog_authority jog;

/* 在 HAL 初始化前隔离输出，保留并清除本次上电的复位标志。 */
void app_early(void)
{
    output_safety_init();
    diag_uart_reset();
    step_log_init(&tick_log);
    jog_authority_init(&jog);
    log_frozen = false;
    io.reset_flags = RCC->CSR & 0xfe000000u;
    __HAL_RCC_CLEAR_RESET_FLAGS();
}

/* 待机态才允许建立一次点动授权，复位、故障和运行态均拒绝。 */
bool app_jog_authorize(const jog_limits *limits, uint32_t now_us, float duty,
                       uint32_t duration_us)
{
    return stats.state == STANDBY &&
           jog_authorize(&jog, limits, now_us, duty, duration_us,
                         stats.state == STANDBY, outputs_low());
}

/* 点动输出由上层互锁继续限幅，授权状态机只负责时限和撤权。 */
bool app_jog_step(uint32_t now_us, bool stop, bool safety_ok, float *duty_out)
{
    const bool active = jog_step(&jog, &(jog_input){
        .now_us = now_us, .stop = stop, .safety_ok = safety_ok,
    }, duty_out);
    if (!active) {
        force_outputs_low();
    }
    return active;
}

/* 统一停止点动并清除实际输出。 */
void app_jog_stop(void)
{
    jog_stop(&jog);
    force_outputs_low();
}

/* TIM2 中断用户区入口，采样 TIM5 微秒计数，不等待外设。 */
void app_tick_begin(void)
{
    const uint32_t now = TIM5->CNT;
    const uint32_t interval = now - stats.last_us;
    diag_tick(&stats, now, outputs_low());
    record = (step_log_record){
        .timestamp_us = now,
        .tick = stats.ticks - 1u,
        .jitter_us = interval > TICK_US ? interval - TICK_US : TICK_US - interval,
    };
#ifdef F411_TIM1_ZERO
    output_zero_tick(&stats, now);
#endif
    if (stats.state == FAULT) {
        force_outputs_low();
        return;
    }
#ifdef F411_ENCODERS
    encoder_tick(now);
#endif
#ifdef F411_SENSORS
    const current_pair pair = sensors_tick(now);
    if (pair.valid) {
        record.flags = STEP_LOG_ADC_VALID;
        record.adc_sequence = pair.sequence;
        record.adc_age_us = now - pair.timestamp_us;
        record.adc_right = pair.right;
        record.adc_left = pair.left;
    }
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
    watchdog_check_progress(&stats, now);
#endif
    if (stats.state == FAULT) {
        force_outputs_low();
    }
    /* 关断优先，保留首次观察到故障的那一拍及其前序记录。 */
    if (!log_frozen) {
        record.work_us = now - stats.last_us;
        record.state = (uint8_t)stats.state;
        record.fault = (uint8_t)stats.first_fault;
        (void)step_log_append(&tick_log, &record);
        log_frozen = stats.state == FAULT;
    }
}

/* 主循环只复制一条记录，恢复调用前的中断屏蔽状态。 */
bool app_log_read(uint16_t index, step_log_record *out)
{
    if (!out) {
        return false;
    }
    const uint32_t mask = __get_PRIMASK();
    __disable_irq();
    const step_log_record *source = step_log_at(&tick_log, index);
    if (source) {
        *out = *source;
    }
    __set_PRIMASK(mask);
    return source != NULL;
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
    ready = ready && output_zero_start();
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
    ready = ready && watchdog_start(&stats);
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
        force_outputs_low();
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
            force_outputs_low();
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
    diag_uart_poll(&stats, &io);
#ifdef F411_WATCHDOG
    watchdog_poll(&stats);
#endif
}
