#ifndef DIAGNOSTIC_H
#define DIAGNOSTIC_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "timebase.h"

#ifdef F411_ENCODERS
#include "encoder.h"
#ifdef F411_SENSORS
#include "sensors.h"
#ifdef F411_WATCHDOG
#define DIAG_VERSION "04A-watchdog-1"
#else
#define DIAG_VERSION "04A-sensors-2"
#endif
#define SENSOR_CAPACITY 416u
size_t sensor_report(char line[SENSOR_CAPACITY], const sensor_snapshot *s);
#else
#define DIAG_VERSION "04A-enc-2"
#endif
#define DIAG_PERIOD_MS 100u
#define ENCODER_CAPACITY 384u
size_t encoder_report(char line[ENCODER_CAPACITY], const encoder_snapshot *s);
#else
#ifdef F411_TIM1_ZERO
#define DIAG_VERSION "04A-tim1-zero-1"
#else
#define DIAG_VERSION "04A-diag-2"
#endif
#define DIAG_PERIOD_MS 1000u
#endif
#define DIAG_CAPACITY 320u

typedef enum { SELF_TEST, STANDBY, FAULT } diag_state;
typedef enum {
    NO_FAULT, INIT_FAILED, OUTPUT_HIGH, TICK_LOST, TICK_OVERRUN,
    WATCHDOG_RESET, SUPERVISION_LOST, WATCHDOG_FAILED
} diag_fault;

typedef struct {
    diag_state state;
    diag_fault first_fault;
    uint32_t fault_us;
    uint32_t ticks;
    uint32_t outer_ticks;
    uint32_t last_us;
    uint32_t max_jitter_us;
    uint32_t max_work_us;
    uint32_t overruns;
    uint32_t gaps;
} diagnostic;

typedef struct {
    uint32_t reset_flags;
    uint32_t discarded;
    uint32_t errors;
} diag_io;

void diag_fail(volatile diagnostic *d, diag_fault cause, uint32_t now_us);
void diag_start(volatile diagnostic *d, bool ready, uint32_t now_us);
void diag_tick(volatile diagnostic *d, uint32_t now_us, bool outputs_low);
void diag_finish(volatile diagnostic *d, uint32_t end_us, bool pending);
void diag_check_liveness(volatile diagnostic *d, uint32_t now_us);
size_t diag_report(char line[DIAG_CAPACITY], const diagnostic *d, const diag_io *io);

#endif
