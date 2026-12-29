#include "replay.h"
#include "unity.h"

static const control_v1_config v1_config = {
    .speed_pi = {
        .kp = 0.2f, .ki = 1.0f, .kaw = 4.0f, .dt_s = 0.001f,
        .output_min = -1.0f, .output_max = 1.0f,
    },
};

static const control_v2_config v2_config = {
    .position_kp = 2.0f,
    .max_speed_ref_rad_s = 2.0f,
    .outer_period_ticks = 4u,
    .speed = v1_config,
};

static control_replay_state state;

void setUp(void)
{
    TEST_ASSERT_TRUE(control_replay_init(&state, &v1_config, &v2_config, 10u));
}

void tearDown(void) {}

static void test_batches_keep_state_and_tick_sequence(void)
{
    const control_replay_sample first[] = {
        {.tick = 10u, .mode = 1u,
         .v1 = {.speed_ref_rad_s = 1.0f, .speed_feedback_rad_s = 0.0f}},
        {.tick = 11u, .mode = 1u,
         .v1 = {.speed_ref_rad_s = 1.0f, .speed_feedback_rad_s = 0.0f}},
    };
    control_replay_output outputs[2];
    size_t processed = 0u;
    TEST_ASSERT_EQUAL_INT(CONTROL_REPLAY_OK,
                          control_replay_run_batch(&state, &v1_config, &v2_config,
                                                   first, 2u, outputs, 2u, &processed));
    TEST_ASSERT_EQUAL_UINT(2u, processed);
    TEST_ASSERT_TRUE(outputs[1].v1.valid);
    TEST_ASSERT_TRUE(state.v1.speed_pi.integral > 0.0f);

    const control_replay_sample second[] = {
        {.tick = 12u, .mode = 2u,
         .v2 = {.position_ref_rad = 0.5f, .position_feedback_rad = 0.0f,
                .speed_feedback_rad_s = 0.0f}},
    };
    TEST_ASSERT_EQUAL_INT(CONTROL_REPLAY_OK,
                          control_replay_run_batch(&state, &v1_config, &v2_config,
                                                   second, 1u, outputs, 2u, &processed));
    TEST_ASSERT_EQUAL_UINT(1u, processed);
    TEST_ASSERT_EQUAL_UINT32(13u, state.next_tick);
}

static void test_replay_rejects_gap_and_bad_mode(void)
{
    const control_replay_sample gap = {
        .tick = 12u, .mode = 1u,
        .v1 = {.speed_ref_rad_s = 0.0f, .speed_feedback_rad_s = 0.0f},
    };
    control_replay_output output;
    TEST_ASSERT_EQUAL_INT(CONTROL_REPLAY_BAD_TICK,
                          control_replay_run_batch(&state, &v1_config, &v2_config,
                                                   &gap, 1u, &output, 1u, NULL));
    const control_replay_sample bad_mode = {.tick = 10u, .mode = 3u};
    TEST_ASSERT_EQUAL_INT(CONTROL_REPLAY_BAD_MODE,
                          control_replay_run_batch(&state, &v1_config, &v2_config,
                                                   &bad_mode, 1u, &output, 1u, NULL));
    TEST_ASSERT_EQUAL_UINT32(10u, state.next_tick);
}

static void test_replay_checks_output_capacity_before_processing(void)
{
    const control_replay_sample samples[2] = {
        {.tick = 10u, .mode = 1u}, {.tick = 11u, .mode = 1u},
    };
    control_replay_output output;
    size_t processed = 99u;
    TEST_ASSERT_EQUAL_INT(CONTROL_REPLAY_OUTPUT_CAPACITY,
                          control_replay_run_batch(&state, &v1_config, &v2_config,
                                                   samples, 2u, &output, 1u, &processed));
    TEST_ASSERT_EQUAL_UINT(0u, processed);
    TEST_ASSERT_EQUAL_UINT32(10u, state.next_tick);
}

int main(void)
{
    UNITY_BEGIN();
    RUN_TEST(test_batches_keep_state_and_tick_sequence);
    RUN_TEST(test_replay_rejects_gap_and_bad_mode);
    RUN_TEST(test_replay_checks_output_capacity_before_processing);
    return UNITY_END();
}
