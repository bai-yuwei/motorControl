#include "app.h"
#include "diag_uart.h"
#include "diagnostic.h"
#include "main.h"
#include "output_safety.h"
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

/* 在 HAL 初始化前隔离输出，保留并清除本次上电的复位标志。 */
void app_early(void)
{
    diag_uart_reset();
    output_safety_init();
    io.reset_flags = RCC->CSR & 0xfe000000u;
    __HAL_RCC_CLEAR_RESET_FLAGS();
}

/* TIM2 中断用户区入口，采样 TIM5 微秒计数，不等待外设。 */
void app_tick_begin(void)
{
    const uint32_t now = TIM5->CNT;
    diag_tick(&stats, now, outputs_low());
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
    watchdog_check_progress(&stats, now);
#endif
    if (stats.state == FAULT) {
        force_outputs_low();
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
