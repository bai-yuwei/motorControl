#ifndef CONTROL_H
#define CONTROL_H

#include <stdbool.h>
#include <stdint.h>

/* 速度 PI 的参数和状态。时间单位为秒，输出为归一化占空比。 */
typedef struct {
    float kp;
    float ki;
    float kaw;
    float dt_s;
    float output_min;
    float output_max;
} control_pi_config;

typedef struct {
    float integral;
} control_pi_state;

/* V1 速度环输入，角速度单位为 rad/s，前馈和输出均为归一化量。 */
typedef struct {
    float speed_ref_rad_s;
    float speed_feedback_rad_s;
    float feedforward;
} control_v1_input;

typedef struct {
    float control_u;
    bool valid;
} control_v1_output;

typedef struct {
    control_pi_config speed_pi;
} control_v1_config;

typedef struct {
    control_pi_state speed_pi;
} control_v1_state;

/* V2 外环参数。position_kp 单位为 1/s，角度单位为 rad。 */
typedef struct {
    float position_kp;
    float max_speed_ref_rad_s;
    uint32_t outer_period_ticks;
    control_v1_config speed;
} control_v2_config;

typedef struct {
    float position_ref_rad;
    float position_feedback_rad;
    float speed_feedback_rad_s;
    float feedforward;
} control_v2_input;

typedef struct {
    float speed_ref_rad_s;
    float control_u;
    bool outer_updated;
    bool valid;
} control_v2_output;

typedef struct {
    control_v1_state speed;
    float speed_ref_rad_s;
} control_v2_state;

/* 初始化 PI 实例。返回 false 表示参数非有限或量程无效。 */
bool control_pi_init(control_pi_state *state, const control_pi_config *config);

/* 执行一次 PI，error 无单位时输出为归一化占空比。 */
float control_pi_step(control_pi_state *state, const control_pi_config *config,
                      float error, float feedforward);

/* 初始化 V1 速度 PI 实例。 */
bool control_v1_init(control_v1_state *state, const control_v1_config *config);

/* 执行一次 1 ms 速度环，输入输出单位见 control_v1_input。 */
control_v1_output control_v1_step(control_v1_state *state,
                                  const control_v1_config *config,
                                  const control_v1_input *input);

/* 初始化 V2 位置 P 串速度 PI 实例。 */
bool control_v2_init(control_v2_state *state, const control_v2_config *config);

/* 执行一拍 V2。tick 从 0 开始，每 outer_period_ticks 拍更新位置外环。 */
control_v2_output control_v2_step(control_v2_state *state,
                                  const control_v2_config *config,
                                  const control_v2_input *input, uint32_t tick);

#endif
