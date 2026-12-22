#include "watchdog.h"
#include "output_safety.h"
#include "main.h"

/* 仅供无动力台架注入。LSI 标称 32 kHz，分频 32，100 个计数约 100 ms。 */
#define PROGRESS_LIMIT_MS 10u
static IWDG_HandleTypeDef watchdog = {
    .Instance = IWDG, .Init = {.Prescaler = IWDG_PRESCALER_32, .Reload = 99u}
};
static volatile uint32_t refresh_us;
static uint32_t refresh_ms, refresh_tick;

/* 在 TIM5 与 TIM2 启动之间初始化 IWDG，成功返回真，失败写入 stats。 */
bool watchdog_start(volatile diagnostic *stats)
{
    if (!(FLASH->OPTCR & FLASH_OPTCR_WDG_SW) || HAL_IWDG_Init(&watchdog) != HAL_OK) {
        diag_fail(stats, WATCHDOG_FAILED, TIM5->CNT);
        return false;
    }
    refresh_us = TIM5->CNT;
    refresh_ms = HAL_GetTick();
    refresh_tick = stats->ticks;
    return true;
}

/* 中断和主循环共用 TIM5 时间戳 now_us（µs）检查刷新间隔，超时锁存到 stats。 */
void watchdog_check_progress(volatile diagnostic *stats, uint32_t now_us)
{
    if (stats->state == STANDBY && now_us - refresh_us >= PROGRESS_LIMIT_MS * 1000u) {
        diag_fail(stats, SUPERVISION_LOST, now_us);
    }
}

/* 仅在主循环末尾核对 stats 并刷新。判定至写入在同一临界区内，中断永不喂狗。 */
void watchdog_poll(volatile diagnostic *stats)
{
    if (stats->state != STANDBY || HAL_GetTick() == refresh_ms) {
        return;
    }
    __disable_irq();
    const uint32_t now_us = TIM5->CNT;
    const uint32_t now_ms = HAL_GetTick();
    diag_check_liveness(stats, now_us);
    watchdog_check_progress(stats, now_us);
    if (now_ms - refresh_ms >= PROGRESS_LIMIT_MS) {
        diag_fail(stats, SUPERVISION_LOST, now_us);
    }
    if (!outputs_low()) {
        diag_fail(stats, OUTPUT_HIGH, now_us);
    }
    if (stats->state == STANDBY && stats->ticks != refresh_tick &&
        now_us != refresh_us && !(TIM2->SR & TIM_SR_UIF)) {
        if (HAL_IWDG_Refresh(&watchdog) == HAL_OK) {
            refresh_us = now_us;
            refresh_ms = now_ms;
            refresh_tick = stats->ticks;
        } else {
            diag_fail(stats, WATCHDOG_FAILED, now_us);
        }
    }
    if (stats->state == FAULT) {
        force_outputs_low();
    }
    __enable_irq();
}
