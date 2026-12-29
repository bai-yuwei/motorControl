#ifndef APP_H
#define APP_H

#include <stdbool.h>
#include <stdint.h>

#include "motion_jog.h"

void app_early(void);
void app_start(void);
void app_poll(void);
void app_tick_begin(void);
void app_tick_end(void);

/* 仅接受待机态的显式单次点动授权，返回归一化占空比。 */
bool app_jog_authorize(const jog_limits *limits, uint32_t now_us, float duty,
                       uint32_t duration_us);

/* 推进点动授权，停止或保护失败时立即保持硬件输出为低。 */
bool app_jog_step(uint32_t now_us, bool stop, bool safety_ok, float *duty_out);

/* 应用层停止入口，撤销授权并执行统一输出关断。 */
void app_jog_stop(void);

#endif
