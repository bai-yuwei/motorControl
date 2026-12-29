#include "motion_jog.h"

#include <math.h>

/* 采用无符号差值比较，要求授权时长不超过回绕周期的一半。 */
static bool duration_valid(uint32_t duration_us)
{
    return duration_us != 0u && duration_us <= INT32_MAX;
}

/* 撤销本次授权，保留最近一次原因供上层记录。 */
void jog_stop(jog_authority *authority)
{
    if (!authority) {
        return;
    }
    if (authority->state == JOG_FAULT) {
        authority->duty = 0.0f;
        return;
    }
    authority->state = JOG_IDLE;
    authority->duty = 0.0f;
    if (authority->fault == JOG_NO_FAULT) {
        authority->fault = JOG_STOPPED;
    }
}

/* 初始化一次性点动授权实例，状态为待机。 */
void jog_authority_init(jog_authority *authority)
{
    if (!authority) {
        return;
    }
    *authority = (jog_authority){
        .state = JOG_IDLE,
        .fault = JOG_NO_FAULT,
    };
}

/* 接受一份显式单次授权，失败时保持零输出并锁存本次拒绝原因。 */
bool jog_authorize(jog_authority *authority, const jog_limits *limits,
                   uint32_t now_us, float duty, uint32_t duration_us,
                   bool self_test_ok, bool outputs_low)
{
    if (!authority || !limits) {
        return false;
    }
    if (authority->state != JOG_IDLE) {
        authority->fault = JOG_NOT_READY;
        return false;
    }
    if (!duration_valid(limits->max_duration_us) ||
        !isfinite(limits->max_abs_duty) || limits->max_abs_duty <= 0.0f ||
        limits->max_abs_duty > 1.0f || !duration_valid(duration_us) ||
        duration_us > limits->max_duration_us) {
        authority->fault = JOG_BAD_LIMITS;
        authority->duty = 0.0f;
        return false;
    }
    if (!self_test_ok || !outputs_low) {
        authority->fault = JOG_NOT_READY;
        authority->duty = 0.0f;
        return false;
    }
    if (!isfinite(duty) || fabsf(duty) > limits->max_abs_duty) {
        authority->fault = JOG_BAD_DUTY;
        authority->duty = 0.0f;
        return false;
    }
    authority->start_us = now_us;
    authority->duration_us = duration_us;
    authority->duty = duty;
    if (++authority->token == 0u) {
        ++authority->token;
    }
    authority->fault = JOG_NO_FAULT;
    authority->state = JOG_ACTIVE;
    return true;
}

/* 单拍推进。停止、故障和超时都先清零，不能把旧授权带入下一拍。 */
bool jog_step(jog_authority *authority, const jog_input *input, float *duty_out)
{
    if (duty_out) {
        *duty_out = 0.0f;
    }
    if (!authority || !input || authority->state != JOG_ACTIVE) {
        return false;
    }
    if (input->stop) {
        jog_stop(authority);
        return false;
    }
    if (!input->safety_ok) {
        authority->fault = JOG_SAFETY;
        authority->state = JOG_FAULT;
        authority->duty = 0.0f;
        return false;
    }
    if (input->now_us - authority->start_us >= authority->duration_us) {
        authority->fault = JOG_EXPIRED;
        jog_stop(authority);
        authority->fault = JOG_EXPIRED;
        return false;
    }
    if (duty_out) {
        *duty_out = authority->duty;
    }
    return true;
}
