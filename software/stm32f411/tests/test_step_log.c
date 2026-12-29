#include "step_log.h"
#include "unity.h"

void setUp(void) {}
void tearDown(void) {}

static void test_order_and_clear(void)
{
    step_log log;
    step_log_record first = {.timestamp_us = 10u, .tick = 1u};
    step_log_record second = {.timestamp_us = 20u, .tick = 2u};
    step_log_init(&log);
    TEST_ASSERT_TRUE(step_log_append(&log, &first));
    TEST_ASSERT_TRUE(step_log_append(&log, &second));
    TEST_ASSERT_EQUAL_UINT16(2u, step_log_count(&log));
    TEST_ASSERT_EQUAL_UINT32(10u, step_log_at(&log, 0u)->timestamp_us);
    TEST_ASSERT_EQUAL_UINT32(2u, step_log_at(&log, 1u)->tick);
    TEST_ASSERT_NULL(step_log_at(&log, 2u));
    step_log_clear(&log);
    TEST_ASSERT_EQUAL_UINT16(0u, step_log_count(&log));
    TEST_ASSERT_FALSE(step_log_overflowed(&log));
}

static void test_ring_overwrites_oldest(void)
{
    step_log log;
    step_log_record record = {0};
    step_log_init(&log);
    for (uint32_t i = 0; i < STEP_LOG_CAPACITY + 3u; ++i) {
        record.tick = i;
        TEST_ASSERT_TRUE(step_log_append(&log, &record));
    }
    TEST_ASSERT_EQUAL_UINT16(STEP_LOG_CAPACITY, step_log_count(&log));
    TEST_ASSERT_TRUE(step_log_overflowed(&log));
    TEST_ASSERT_EQUAL_UINT32(3u, step_log_dropped(&log));
    TEST_ASSERT_EQUAL_UINT32(3u, step_log_at(&log, 0u)->tick);
    TEST_ASSERT_EQUAL_UINT32(STEP_LOG_CAPACITY + 2u,
                             step_log_at(&log, STEP_LOG_CAPACITY - 1u)->tick);
}

static void test_invalid_arguments(void)
{
    step_log log;
    step_log_record record = {0};
    TEST_ASSERT_FALSE(step_log_append(NULL, &record));
    TEST_ASSERT_FALSE(step_log_append(&log, NULL));
    TEST_ASSERT_EQUAL_UINT16(0u, step_log_count(NULL));
    TEST_ASSERT_NULL(step_log_at(NULL, 0u));
}

int main(void)
{
    UNITY_BEGIN();
    RUN_TEST(test_order_and_clear);
    RUN_TEST(test_ring_overwrites_oldest);
    RUN_TEST(test_invalid_arguments);
    return UNITY_END();
}
