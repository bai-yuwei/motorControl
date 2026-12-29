#include "control.h"
#include "unity.h"

#include <math.h>

static const control_v1_config v1_config = {
    .speed_pi = {
        .kp = 0.25f, .ki = 2.0f, .kaw = 8.0f, .dt_s = 0.001f,
        .output_min = -1.0f, .output_max = 1.0f,
    },
};

static const control_v2_config v2_config = {
    .position_kp = 4.0f,
    .max_speed_ref_rad_s = 3.0f,
    .outer_period_ticks = 4u,
    .speed = v1_config,
};

void setUp(void) {}
void tearDown(void) {}

static void test_pi_init_and_step(void)
{
    control_pi_state state;
    TEST_ASSERT_TRUE(control_pi_init(&state, &v1_config.speed_pi));
    TEST_ASSERT_FLOAT_WITHIN(1e-7f, 0.0f, state.integral);
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.5f,
                             control_pi_step(&state, &v1_config.speed_pi, 2.0f, 0.0f));
    TEST_ASSERT_TRUE(isfinite(state.integral));
}

static void test_pi_anti_windup_and_release(void)
{
    const control_pi_config config = {
        .kp = 0.0f, .ki = 10.0f, .kaw = 20.0f, .dt_s = 0.1f,
        .output_min = -1.0f, .output_max = 1.0f,
    };
    control_pi_state state;
    TEST_ASSERT_TRUE(control_pi_init(&state, &config));
    float output = 0.0f;
    for (unsigned i = 0u; i < 20u; ++i) {
        output = control_pi_step(&state, &config, 1.0f, 0.0f);
    }
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 1.0f, output);
    TEST_ASSERT_FLOAT_WITHIN(1e-5f, 1.0f, state.integral);
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 1.0f,
                             control_pi_step(&state, &config, -1.0f, 0.0f));
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.0f,
                             control_pi_step(&state, &config, -1.0f, 0.0f));
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, -1.0f,
                             control_pi_step(&state, &config, -1.0f, 0.0f));
}

static void test_v1_rejects_nonfinite_input(void)
{
    control_v1_state state;
    TEST_ASSERT_TRUE(control_v1_init(&state, &v1_config));
    TEST_ASSERT_FALSE(control_v1_step(
                          &state, &v1_config,
                          &(control_v1_input){.speed_ref_rad_s = NAN,
                                              .speed_feedback_rad_s = 0.0f,
                                              .feedforward = 0.0f})
                          .valid);
    TEST_ASSERT_FLOAT_WITHIN(1e-7f, 0.0f, state.speed_pi.integral);
}

static void test_invalid_config_does_not_produce_valid_output(void)
{
    control_v1_state state;
    control_v1_config bad = v1_config;
    bad.speed_pi.output_max = bad.speed_pi.output_min;
    TEST_ASSERT_TRUE(control_v1_init(&state, &v1_config));
    TEST_ASSERT_FALSE(control_v1_step(
                          &state, &bad,
                          &(control_v1_input){.speed_ref_rad_s = 1.0f})
                          .valid);
    control_v2_config bad_v2 = v2_config;
    bad_v2.position_kp = NAN;
    TEST_ASSERT_FALSE(control_v2_init(&(control_v2_state){0}, &bad_v2));
}

static void test_v2_updates_outer_loop_every_four_ticks(void)
{
    control_v2_state state;
    TEST_ASSERT_TRUE(control_v2_init(&state, &v2_config));
    const control_v2_input input = {
        .position_ref_rad = 2.0f, .position_feedback_rad = 0.0f,
        .speed_feedback_rad_s = 0.0f, .feedforward = 0.0f,
    };
    control_v2_output output = control_v2_step(&state, &v2_config, &input, 0u);
    TEST_ASSERT_TRUE(output.valid);
    TEST_ASSERT_TRUE(output.outer_updated);
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 3.0f, output.speed_ref_rad_s);
    output = control_v2_step(&state, &v2_config, &input, 1u);
    TEST_ASSERT_FALSE(output.outer_updated);
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 3.0f, output.speed_ref_rad_s);
    output = control_v2_step(&state, &v2_config, &input, 4u);
    TEST_ASSERT_TRUE(output.outer_updated);
}

static void test_instances_are_independent(void)
{
    control_v1_state first;
    control_v1_state second;
    TEST_ASSERT_TRUE(control_v1_init(&first, &v1_config));
    TEST_ASSERT_TRUE(control_v1_init(&second, &v1_config));
    (void)control_v1_step(&first, &v1_config,
                          &(control_v1_input){.speed_ref_rad_s = 1.0f});
    TEST_ASSERT_FLOAT_WITHIN(1e-7f, 0.0f, second.speed_pi.integral);
}

int main(void)
{
    UNITY_BEGIN();
    RUN_TEST(test_pi_init_and_step);
    RUN_TEST(test_pi_anti_windup_and_release);
    RUN_TEST(test_v1_rejects_nonfinite_input);
    RUN_TEST(test_invalid_config_does_not_produce_valid_output);
    RUN_TEST(test_v2_updates_outer_loop_every_four_ticks);
    RUN_TEST(test_instances_are_independent);
    return UNITY_END();
}
