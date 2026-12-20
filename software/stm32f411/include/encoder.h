#ifndef ENCODER_H
#define ENCODER_H

#include "observation.h"

/* 无动力诊断的采集参数，不用于运动保护。 */
#define HALL_WINDOW 8u
#define AS_PERIOD_US 4000u
#define AS_TIMEOUT_US 2000u
#define AS_MAX_AGE_US 8000u
#define AS_MAX_FAILURES 3u
#define AS_ADDRESS 0x36u
#define AS_STATUS_REG 0x0bu

typedef struct {
    uint16_t raw;
    uint32_t timestamp_us;
    int32_t total;
    int32_t delta;
    uint32_t dt_us;
    int32_t window_delta;
    uint32_t window_us;
    uint32_t rejected;
    bool valid;
} hall_snapshot;

typedef struct {
    hall_snapshot data;
    int32_t delta[HALL_WINDOW];
    uint32_t period[HALL_WINDOW];
    unsigned index;
    unsigned filled;
    bool initialized;
} hall_tracker;

typedef enum { AS_WAIT, AS_DONE, AS_NACK, AS_BUS_ERROR, AS_TIMEOUT, AS_BAD_DATA } as_event;
typedef enum { AS_IDLE, AS_READ, AS_RESET } as_action;

typedef struct {
    sample angle;
    uint8_t status;
    as_event last_error;
    uint32_t errors;
    unsigned consecutive;
} as_snapshot;

typedef struct {
    as_snapshot data;
    uint32_t start_us;
    bool started;
    bool pending;
} as_reader;

typedef struct {
    hall_snapshot hall;
    as_snapshot joint;
} encoder_snapshot;

void hall_update(hall_tracker *h, uint16_t raw, uint32_t now_us, uint16_t max_step);
float hall_speed(int32_t delta, uint32_t dt_us);
as_action as_step(as_reader *r, uint32_t now_us, as_event event, const uint8_t frame[3]);

#endif
