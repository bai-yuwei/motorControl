#include "pwm_guard.h"
#include <math.h>

/* 停止立即撤销输出和授权，保留首故障与双零序号。 */
void pwm_guard_stop(pwm_guard *g)
{
    g->enable = false;
    g->right = g->left = 0;
    if (g->state != PWM_FAULT) {
        g->state = PWM_STANDBY;
    }
}

/* 先关断再锁存首个异常和本地微秒时间。 */
static void trip(pwm_guard *g, pwm_fault fault, uint32_t now_us)
{
    pwm_guard_stop(g);
    if (g->state != PWM_FAULT) {
        g->fault = fault;
        g->fault_us = now_us;
        g->state = PWM_FAULT;
    }
}

/* 时间限制单位 µs，限制在半个 TIM5 计数周期内，禁止零值。 */
static bool duration_ok(uint32_t us)
{
    return us != 0 && us <= INT32_MAX;
}

/* 首次许可、归零或换向开始新一轮双零确认，序号 0 保留给未确认状态。 */
static void request_zero(pwm_guard *g, uint32_t now_us)
{
    g->enable = false;
    g->right = g->left = 0;
    g->phase_us = now_us;
    g->state = PWM_WAIT_ZERO;
    if (++g->zero_seq == 0) {
        ++g->zero_seq;
    }
}

/* 只从待机接受一组完整限值，锁定至本轮结束，返回是否接受。 */
bool pwm_guard_arm(pwm_guard *g, const pwm_limits *l, uint32_t now_us)
{
    if (g->state != PWM_STANDBY) {
        return false;
    }
    if (!l || !l->max_counts || l->max_counts > PWM_PERIOD_COUNTS ||
        !l->rise_counts_per_ms || l->rise_counts_per_ms > l->max_counts ||
        !isfinite(l->max_speed_rad_s) || l->max_speed_rad_s <= 0.0f ||
        !duration_ok(l->hold_us) || !duration_ok(l->ack_timeout_us) ||
        !duration_ok(l->tick_timeout_us) || !duration_ok(l->feedback_timeout_us) ||
        !duration_ok(l->link_timeout_us) || !duration_ok(l->command_timeout_us) ||
        !duration_ok(l->run_us) || l->hold_us >= l->run_us) {
        trip(g, PWM_BAD_LIMITS, now_us);
        return false;
    }
    g->limits = *l;
    g->last_us = g->start_us = now_us;
    request_zero(g, now_us);
    return true;
}

/* 双零确认等待与保持均用本地微秒时钟。只在连续确认双低满间隔后放行。 */
static bool ready(pwm_guard *g, const pwm_input *in)
{
    const uint32_t elapsed = in->now_us - g->phase_us;
    if (g->state == PWM_ACTIVE) {
        return true;
    }
    if (g->state == PWM_WAIT_ZERO) {
        if (elapsed >= g->limits.ack_timeout_us) {
            trip(g, PWM_ACK_TIMEOUT, in->now_us);
        } else if (in->zero_ack == g->zero_seq) {
            if (!in->both_low) {
                trip(g, PWM_NOT_LOW, in->now_us);
            } else {
                g->phase_us = in->now_us;
                g->state = PWM_HOLD;
            }
        }
        return false;
    }
    if (g->state != PWM_HOLD || !in->both_low || in->zero_ack != g->zero_seq) {
        trip(g, PWM_NOT_LOW, in->now_us);
        return false;
    }
    return elapsed >= g->limits.hold_us;
}

/* 按实际间隔（µs）限制幅值上升，迟拍不补发。返回向下取整的比较计数。 */
static uint16_t magnitude(const pwm_guard *g, float duty, uint32_t dt_us)
{
    const uint32_t span = dt_us < 1000u ? dt_us : 1000u;
    const uint32_t rise = g->limits.rise_counts_per_ms * span / 1000u;
    const uint32_t ceiling = g->right + g->left + rise;
    uint32_t target = (uint32_t)(fabsf(duty) * PWM_PERIOD_COUNTS);
    if (target > g->limits.max_counts) {
        target = g->limits.max_counts;
    }
    return (uint16_t)(target < ceiling ? target : ceiling);
}

/* 检查本地时限（µs）、速度（rad/s）和归一化输入，返回首个不满足的保护条件。 */
static pwm_fault check_input(const pwm_guard *g, const pwm_input *in, uint32_t dt_us)
{
    const pwm_limits *l = &g->limits;
    if (!dt_us || dt_us >= l->tick_timeout_us) {
        return PWM_TICK;
    }
    const uint32_t elapsed = in->now_us - g->start_us;
    if (elapsed >= l->run_us) {
        return PWM_EXPIRED;
    }
    if (!in->link_ok || in->link_age_us >= l->link_timeout_us) {
        return PWM_LINK;
    }
    /* 停机前的命令即使未超过通常的有效期，也不能带入新一轮许可。 */
    if (!in->command_ok || in->command_age_us > elapsed ||
        in->command_age_us >= l->command_timeout_us) {
        return PWM_COMMAND;
    }
    if (!in->feedback_ok || !isfinite(in->speed_rad_s) ||
        in->feedback_age_us >= l->feedback_timeout_us) {
        return PWM_FEEDBACK;
    }
    if (fabsf(in->speed_rad_s) >= l->max_speed_rad_s) {
        return PWM_OVERSPEED;
    }
    if (!in->travel_ok) {
        return PWM_TRAVEL;
    }
    if (!isfinite(in->duty) || fabsf(in->duty) > 1.0f) {
        return PWM_BAD_DUTY;
    }
    return PWM_OK;
}

/* 每拍仅生成一对拟提交值，零请求与换向立即关断，无硬件写操作。 */
void pwm_guard_step(pwm_guard *g, const pwm_input *in)
{
    if (g->state == PWM_STANDBY || g->state == PWM_FAULT) {
        return;
    }
    const uint32_t dt = in->now_us - g->last_us;
    g->last_us = in->now_us;
    const pwm_fault fault = check_input(g, in, dt);
    if (fault != PWM_OK) {
        trip(g, fault, in->now_us);
        return;
    }
    if (!ready(g, in)) {
        return;
    }
    const uint16_t count = magnitude(g, in->duty, dt);
    const bool forward = in->duty > 0.0f;
    if (!count || (forward ? g->left : g->right)) {
        if (g->state == PWM_ACTIVE) {
            request_zero(g, in->now_us);
        }
        return;
    }
    g->right = forward ? count : 0;
    g->left = forward ? 0 : count;
    g->enable = true;
    g->state = PWM_ACTIVE;
}
