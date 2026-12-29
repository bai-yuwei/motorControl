#include "control.h"

#include <math.h>

static bool finite_pi_config(const control_pi_config *config)
{
    return config != NULL && isfinite(config->kp) && isfinite(config->ki) &&
           isfinite(config->kaw) && isfinite(config->dt_s) &&
           isfinite(config->output_min) && isfinite(config->output_max) &&
           config->kp >= 0.0f && config->ki >= 0.0f && config->kaw >= 0.0f &&
           config->dt_s > 0.0f && config->output_min < config->output_max;
}

static float clamp_output(float value, float minimum, float maximum)
{
    if (value < minimum) {
        return minimum;
    }
    if (value > maximum) {
        return maximum;
    }
    return value;
}

static bool finite_v2_config(const control_v2_config *config)
{
    return config != NULL && isfinite(config->position_kp) &&
           isfinite(config->max_speed_ref_rad_s) && config->position_kp >= 0.0f &&
           config->max_speed_ref_rad_s > 0.0f && config->outer_period_ticks != 0u &&
           finite_pi_config(&config->speed.speed_pi);
}

bool control_pi_init(control_pi_state *state, const control_pi_config *config)
{
    if (state == NULL || !finite_pi_config(config)) {
        return false;
    }
    state->integral = 0.0f;
    return true;
}

float control_pi_step(control_pi_state *state, const control_pi_config *config,
                      float error, float feedforward)
{
    if (state == NULL || !finite_pi_config(config) || !isfinite(error) ||
        !isfinite(feedforward) || !isfinite(state->integral)) {
        if (state != NULL) {
            state->integral = 0.0f;
        }
        return 0.0f;
    }

    const float unsaturated = config->kp * error + state->integral + feedforward;
    const float output = clamp_output(unsaturated, config->output_min,
                                      config->output_max);
    float integration = config->ki * error;
    const bool at_upper = output >= config->output_max && unsaturated >= output;
    const bool at_lower = output <= config->output_min && unsaturated <= output;
    /* 输出已饱和且误差仍把它推向饱和端时冻结积分，避免离散反复振荡。 */
    if ((at_upper && error > 0.0f) || (at_lower && error < 0.0f)) {
        integration = 0.0f;
    } else {
        integration += config->kaw * (output - unsaturated);
    }
    state->integral += config->dt_s * integration;
    if (!isfinite(state->integral)) {
        state->integral = 0.0f;
        return 0.0f;
    }
    return output;
}

bool control_v1_init(control_v1_state *state, const control_v1_config *config)
{
    return state != NULL && control_pi_init(&state->speed_pi,
                                            config != NULL ? &config->speed_pi : NULL);
}

control_v1_output control_v1_step(control_v1_state *state,
                                  const control_v1_config *config,
                                  const control_v1_input *input)
{
    control_v1_output output = {.control_u = 0.0f, .valid = false};
    if (state == NULL || !finite_pi_config(config != NULL ? &config->speed_pi : NULL) ||
        input == NULL ||
        !isfinite(input->speed_ref_rad_s) || !isfinite(input->speed_feedback_rad_s) ||
        !isfinite(input->feedforward)) {
        if (state != NULL) {
            state->speed_pi.integral = 0.0f;
        }
        return output;
    }
    output.control_u = control_pi_step(&state->speed_pi, &config->speed_pi,
                                      input->speed_ref_rad_s -
                                          input->speed_feedback_rad_s,
                                      input->feedforward);
    output.valid = isfinite(output.control_u);
    if (!output.valid) {
        output.control_u = 0.0f;
    }
    return output;
}

bool control_v2_init(control_v2_state *state, const control_v2_config *config)
{
    if (state == NULL || !finite_v2_config(config) ||
        !control_v1_init(&state->speed, &config->speed)) {
        return false;
    }
    state->speed_ref_rad_s = 0.0f;
    return true;
}

control_v2_output control_v2_step(control_v2_state *state,
                                  const control_v2_config *config,
                                  const control_v2_input *input, uint32_t tick)
{
    control_v2_output output = {
        .speed_ref_rad_s = 0.0f, .control_u = 0.0f,
        .outer_updated = false, .valid = false,
    };
    if (state == NULL || !finite_v2_config(config) || input == NULL ||
        !isfinite(input->position_ref_rad) || !isfinite(input->position_feedback_rad) ||
        !isfinite(input->speed_feedback_rad_s) || !isfinite(input->feedforward)) {
        if (state != NULL) {
            state->speed.speed_pi.integral = 0.0f;
            state->speed_ref_rad_s = 0.0f;
        }
        return output;
    }

    if (tick % config->outer_period_ticks == 0u) {
        const float requested = config->position_kp *
                                (input->position_ref_rad - input->position_feedback_rad);
        state->speed_ref_rad_s = clamp_output(requested,
                                              -config->max_speed_ref_rad_s,
                                              config->max_speed_ref_rad_s);
        output.outer_updated = true;
    }
    output.speed_ref_rad_s = state->speed_ref_rad_s;
    const control_v1_output inner = control_v1_step(
        &state->speed, &config->speed,
        &(control_v1_input){.speed_ref_rad_s = state->speed_ref_rad_s,
                            .speed_feedback_rad_s = input->speed_feedback_rad_s,
                            .feedforward = input->feedforward});
    output.control_u = inner.control_u;
    output.valid = inner.valid;
    return output;
}
