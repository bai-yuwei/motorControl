#ifndef PWM_GUARD_H
#define PWM_GUARD_H

#include <stdbool.h>
#include <stdint.h>

/* 04A.6 离线模型，100 MHz、ARR=4999。计数只用于核对拟提交的比较值。 */
#define PWM_PERIOD_COUNTS 5000u

typedef enum { PWM_STANDBY, PWM_WAIT_ZERO, PWM_HOLD, PWM_ACTIVE, PWM_FAULT } pwm_state;
typedef enum {
    PWM_OK, PWM_BAD_LIMITS, PWM_BAD_DUTY, PWM_FEEDBACK, PWM_OVERSPEED, PWM_TRAVEL,
    PWM_COMMAND, PWM_LINK, PWM_TICK, PWM_EXPIRED, PWM_ACK_TIMEOUT, PWM_NOT_LOW
} pwm_fault;

typedef struct {
    uint16_t max_counts, rise_counts_per_ms;
    float max_speed_rad_s;
    uint32_t hold_us, ack_timeout_us, tick_timeout_us;
    uint32_t feedback_timeout_us, link_timeout_us, command_timeout_us, run_us;
} pwm_limits;

typedef struct {
    float duty, speed_rad_s;
    uint32_t now_us, feedback_age_us, link_age_us, command_age_us;
    bool feedback_ok, command_ok, link_ok, travel_ok;
    /* 确认序号须对应已生效的双零，保持期间每拍检查引脚双低。 */
    uint32_t zero_ack;
    bool both_low;
} pwm_input;

typedef struct {
    pwm_limits limits;
    pwm_state state;
    pwm_fault fault;
    uint32_t fault_us, start_us, last_us, phase_us, zero_seq;
    uint16_t right, left;
    bool enable;
} pwm_guard;

/* 实例冷启动时清零。模拟上层已完成自检和单次授权，时间单位 µs。 */
bool pwm_guard_arm(pwm_guard *g, const pwm_limits *limits, uint32_t now_us);
void pwm_guard_step(pwm_guard *g, const pwm_input *in);
void pwm_guard_stop(pwm_guard *g);

#endif
