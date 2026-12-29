#ifndef MOTION_JOG_H
#define MOTION_JOG_H

#include <stdbool.h>
#include <stdint.h>

typedef enum {
    JOG_IDLE,
    JOG_ACTIVE,
    JOG_FAULT
} jog_state;

typedef enum {
    JOG_NO_FAULT,
    JOG_BAD_LIMITS,
    JOG_NOT_READY,
    JOG_BAD_DUTY,
    JOG_STOPPED,
    JOG_EXPIRED,
    JOG_SAFETY
} jog_fault;

typedef struct {
    uint32_t max_duration_us;
    float max_abs_duty;
} jog_limits;

typedef struct {
    jog_state state;
    jog_fault fault;
    uint32_t token;
    uint32_t start_us;
    uint32_t duration_us;
    float duty;
} jog_authority;

typedef struct {
    uint32_t now_us;
    bool stop;
    bool safety_ok;
} jog_input;

/* 初始化一次性点动授权实例，状态为待机。 */
void jog_authority_init(jog_authority *authority);

/*
 * 接受一份显式单次授权。自检和输出双低均须在调用前确认，时间单位为 µs，
 * 占空比为归一化值。每次成功调用都会生成新的非零 token。
 */
bool jog_authorize(jog_authority *authority, const jog_limits *limits,
                   uint32_t now_us, float duty, uint32_t duration_us,
                   bool self_test_ok, bool outputs_low);

/*
 * 推进授权状态并返回本拍允许的占空比。停止请求优先于其它输入，超时和安全
 * 条件失败均撤销授权，duty_out 为空或不允许运行时返回 false。
 */
bool jog_step(jog_authority *authority, const jog_input *input, float *duty_out);

/* 立即撤销授权并保持零输出，供停止命令和故障路径调用。 */
void jog_stop(jog_authority *authority);

#endif
