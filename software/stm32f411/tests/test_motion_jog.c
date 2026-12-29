#include "motion_jog.h"
#include "unity.h"

#include <math.h>
#include <stdint.h>

static const jog_limits limits = {.max_duration_us = 10000u, .max_abs_duty = 0.25f};
static jog_authority authority;

void setUp(void)
{
    jog_authority_init(&authority);
}

void tearDown(void) {}

static void test_init_is_idle(void)
{
    TEST_ASSERT_EQUAL_INT(JOG_IDLE, authority.state);
    TEST_ASSERT_EQUAL_INT(JOG_NO_FAULT, authority.fault);
    TEST_ASSERT_EQUAL_UINT32(0u, authority.token);
}

static void test_authorize_and_step(void)
{
    float duty = 0.0f;
    TEST_ASSERT_TRUE(jog_authorize(&authority, &limits, 100u, 0.2f, 5000u, true, true));
    TEST_ASSERT_EQUAL_INT(JOG_ACTIVE, authority.state);
    TEST_ASSERT_NOT_EQUAL(0u, authority.token);
    TEST_ASSERT_TRUE(jog_step(&authority, &(jog_input){.now_us = 5099u, .safety_ok = true},
                              &duty));
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.2f, duty);
}

static void test_single_authorization_cannot_be_replaced(void)
{
    TEST_ASSERT_TRUE(jog_authorize(&authority, &limits, 0u, 0.1f, 1000u, true, true));
    TEST_ASSERT_FALSE(jog_authorize(&authority, &limits, 0u, 0.2f, 1000u, true, true));
    TEST_ASSERT_EQUAL_INT(JOG_NOT_READY, authority.fault);
}

static void test_requires_self_test_and_low_outputs(void)
{
    TEST_ASSERT_FALSE(jog_authorize(&authority, &limits, 0u, 0.1f, 1000u, false, true));
    TEST_ASSERT_EQUAL_INT(JOG_NOT_READY, authority.fault);
    TEST_ASSERT_FALSE(jog_authorize(&authority, &limits, 0u, 0.1f, 1000u, true, false));
    TEST_ASSERT_EQUAL_INT(JOG_NOT_READY, authority.fault);
}

static void test_limits_and_nonfinite_duty(void)
{
    jog_limits bad = limits;
    bad.max_duration_us = 0u;
    TEST_ASSERT_FALSE(jog_authorize(&authority, &bad, 0u, 0.1f, 1000u, true, true));
    TEST_ASSERT_EQUAL_INT(JOG_BAD_LIMITS, authority.fault);
    jog_authority_init(&authority);
    TEST_ASSERT_FALSE(jog_authorize(&authority, &limits, 0u, NAN, 1000u, true, true));
    TEST_ASSERT_EQUAL_INT(JOG_BAD_DUTY, authority.fault);
    jog_authority_init(&authority);
    TEST_ASSERT_FALSE(jog_authorize(&authority, &limits, 0u, 0.3f, 1000u, true, true));
    TEST_ASSERT_EQUAL_INT(JOG_BAD_DUTY, authority.fault);
}

static void test_stop_has_priority(void)
{
    float duty = 1.0f;
    TEST_ASSERT_TRUE(jog_authorize(&authority, &limits, 0u, 0.1f, 1000u, true, true));
    TEST_ASSERT_FALSE(jog_step(&authority, &(jog_input){.now_us = 10u, .stop = true,
                                                        .safety_ok = false}, &duty));
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.0f, duty);
    TEST_ASSERT_EQUAL_INT(JOG_IDLE, authority.state);
    TEST_ASSERT_EQUAL_INT(JOG_STOPPED, authority.fault);
}

static void test_expiry_is_zero_and_requires_new_authorization(void)
{
    float duty = 1.0f;
    TEST_ASSERT_TRUE(jog_authorize(&authority, &limits, UINT32_MAX - 100u, 0.1f,
                                   100u, true, true));
    TEST_ASSERT_FALSE(jog_step(&authority, &(jog_input){.now_us = 50u, .safety_ok = true},
                               &duty));
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.0f, duty);
    TEST_ASSERT_EQUAL_INT(JOG_EXPIRED, authority.fault);
    TEST_ASSERT_TRUE(jog_authorize(&authority, &limits, 100u, -0.1f, 100u, true, true));
}

static void test_safety_failure_revokes_authority(void)
{
    float duty = 1.0f;
    TEST_ASSERT_TRUE(jog_authorize(&authority, &limits, 0u, 0.1f, 1000u, true, true));
    TEST_ASSERT_FALSE(jog_step(&authority, &(jog_input){.now_us = 10u, .safety_ok = false},
                               &duty));
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.0f, duty);
    TEST_ASSERT_EQUAL_INT(JOG_FAULT, authority.state);
    TEST_ASSERT_EQUAL_INT(JOG_SAFETY, authority.fault);
    TEST_ASSERT_FALSE(jog_authorize(&authority, &limits, 20u, 0.1f, 100u, true, true));
}

static void test_wraparound_deadline(void)
{
    float duty = 0.0f;
    TEST_ASSERT_TRUE(jog_authorize(&authority, &limits, UINT32_MAX - 50u, 0.1f, 100u,
                                   true, true));
    TEST_ASSERT_TRUE(jog_step(&authority, &(jog_input){.now_us = 25u, .safety_ok = true},
                              &duty));
    TEST_ASSERT_FALSE(jog_step(&authority, &(jog_input){.now_us = 50u, .safety_ok = true},
                               &duty));
    TEST_ASSERT_EQUAL_INT(JOG_EXPIRED, authority.fault);
}

int main(void)
{
    UNITY_BEGIN();
    RUN_TEST(test_init_is_idle);
    RUN_TEST(test_authorize_and_step);
    RUN_TEST(test_single_authorization_cannot_be_replaced);
    RUN_TEST(test_requires_self_test_and_low_outputs);
    RUN_TEST(test_limits_and_nonfinite_duty);
    RUN_TEST(test_stop_has_priority);
    RUN_TEST(test_expiry_is_zero_and_requires_new_authorization);
    RUN_TEST(test_safety_failure_revokes_authority);
    RUN_TEST(test_wraparound_deadline);
    return UNITY_END();
}
