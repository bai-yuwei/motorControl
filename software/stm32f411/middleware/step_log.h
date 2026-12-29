#ifndef STEP_LOG_H
#define STEP_LOG_H

#include <stdbool.h>
#include <stdint.h>

#define STEP_LOG_CAPACITY 256u
#define STEP_LOG_ADC_VALID 1u

/* 固定容量的逐拍诊断记录，适用于上板前短窗口采集。 */
typedef struct {
    uint32_t timestamp_us;
    uint32_t tick;
    uint32_t adc_sequence;
    uint32_t adc_age_us;
    uint16_t adc_right, adc_left;
    uint32_t jitter_us;
    uint32_t work_us;
    /* 预留控制字段，禁能诊断不提供控制器数据。 */
    float reference;
    float feedback;
    float control_u;
    float applied_u;
    uint8_t state;
    uint8_t fault;
    uint8_t flags;
    uint8_t reserved;
} step_log_record;

typedef struct {
    step_log_record records[STEP_LOG_CAPACITY];
    uint16_t count;
    uint16_t next;
    uint32_t dropped;
    bool overflowed;
} step_log;

void step_log_init(step_log *log);
bool step_log_append(step_log *log, const step_log_record *record);
uint16_t step_log_count(const step_log *log);
const step_log_record *step_log_at(const step_log *log, uint16_t index);
bool step_log_overflowed(const step_log *log);
uint32_t step_log_dropped(const step_log *log);
void step_log_clear(step_log *log);

#endif
