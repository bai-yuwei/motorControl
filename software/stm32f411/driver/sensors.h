#ifndef SENSORS_H
#define SENSORS_H

#include "observation.h"

/* 阈值用于无动力诊断，允许 10 SPS 模块，不能用于运动保护。 */
#define FORCE_MAX_AGE_US 250000u
#define ADC_MAX_AGE_US 2000u
#define ADC_NOMINAL_MV 3300u
/* TIM2 每 1 ms 重装，ADC 在计数值 20 µs 处由 CH2 比较事件触发。 */
#define ADC_SAMPLE_PHASE_US 20u

typedef struct {
    sample value;
    uint32_t interval_us;
    uint32_t errors;
    uint32_t timeouts;
    uint32_t max_high_us;
} force_channel;

typedef struct {
    uint16_t right, left;
    uint32_t timestamp_us;
    uint32_t sequence;
    uint32_t errors;
    bool valid;
} current_pair;

typedef struct {
    force_channel e5, e6;
    current_pair adc;
} sensor_snapshot;

bool sensors_start(void);
void sensors_inhibit(void);
current_pair sensors_tick(uint32_t now_us);
void sensors_poll(void);
sensor_snapshot sensors_latest(void);

#endif
