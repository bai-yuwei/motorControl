#include "unity.h"
#include "diagnostic.h"
#include "observation.h"
#include <math.h>
#include <string.h>

/* 每个测试独立使用局部实例，Unity 无额外初始化和清理工作。 */
void setUp(void) {}
void tearDown(void) {}

/* 模拟连续 60 秒，跨越 TIM5 回绕点，逐拍核实外环相位。 */
static void test_schedule(void)
{
    diagnostic d = {0};
    uint32_t now = UINT32_MAX - 1500u;
    diag_start(&d, true, now);
    for (uint32_t i = 0; i < 60000u; ++i) {
        now += TICK_US;
        diag_tick(&d, now, true);
        diag_finish(&d, now + 7u, false);
        diag_check_liveness(&d, now + 999u);
        TEST_ASSERT_EQUAL_UINT32(i / 4u + 1u, d.outer_ticks);
    }
    TEST_ASSERT_EQUAL_UINT32(60000, d.ticks);
    TEST_ASSERT_EQUAL_UINT32(15000, d.outer_ticks);
    TEST_ASSERT_EQUAL_UINT32(0, d.max_jitter_us);
    TEST_ASSERT_EQUAL_UINT32(7, d.max_work_us);
    TEST_ASSERT_EQUAL_INT(STANDBY, d.state);
}

/* 自检未通过时，再次启动不得解锁。 */
static void test_failed_start(void)
{
    diagnostic d = {0};
    diag_start(&d, false, 12);
    diag_start(&d, true, 20);
    TEST_ASSERT_EQUAL_INT(FAULT, d.state);
    TEST_ASSERT_EQUAL_INT(INIT_FAILED, d.first_fault);
    TEST_ASSERT_EQUAL_UINT32(12, d.fault_us);
}

/* 故障复归必须同时满足人工确认、双低和重新自检，不能直接解除锁存。 */
static void test_recovery(void)
{
    diagnostic d = {0};
    TEST_ASSERT_FALSE(diag_recovery_request(NULL, 0, true, true));
    diag_start(&d, true, 100);
    diag_fail(&d, OUTPUT_HIGH, 120);
    TEST_ASSERT_FALSE(diag_recovery_request(&d, 200, false, true));
    TEST_ASSERT_EQUAL_INT(FAULT, d.state);
    TEST_ASSERT_FALSE(diag_recovery_request(&d, 200, true, false));
    TEST_ASSERT_EQUAL_INT(FAULT, d.state);
    TEST_ASSERT_TRUE(diag_recovery_request(&d, 200, true, true));
    TEST_ASSERT_EQUAL_INT(SELF_TEST, d.state);
    TEST_ASSERT_EQUAL_UINT32(200, d.last_us);
    TEST_ASSERT_EQUAL_INT(OUTPUT_HIGH, d.first_fault);
    TEST_ASSERT_FALSE(diag_recovery_request(&d, 300, true, true));
    diag_start(&d, true, 201);
    TEST_ASSERT_EQUAL_INT(STANDBY, d.state);
    diag_fail(&d, TICK_LOST, 400);
    TEST_ASSERT_EQUAL_INT(TICK_LOST, d.first_fault);
    TEST_ASSERT_EQUAL_UINT32(400, d.fault_us);
}

/* 验证首故障不被后续超期、恢复或输入字节计数覆盖。 */
static void test_latched_output(void)
{
    diagnostic d = {0};
    diag_start(&d, true, 0);
    diag_tick(&d, 1000, false);
    diag_finish(&d, 2000, false);
    diag_tick(&d, 3000, true);
    TEST_ASSERT_EQUAL_INT(FAULT, d.state);
    TEST_ASSERT_EQUAL_INT(OUTPUT_HIGH, d.first_fault);
    TEST_ASSERT_EQUAL_UINT32(1000, d.fault_us);
    TEST_ASSERT_EQUAL_UINT32(1, d.overruns);
    TEST_ASSERT_EQUAL_UINT32(1, d.gaps);
}

/* 入口有早有晚，处理时长小于一拍但下一拍已挂起。 */
static void test_pending(void)
{
    diagnostic d = {0};
    diag_start(&d, true, 0);
    diag_tick(&d, 1020, true);
    diag_tick(&d, 1999, true);
    diag_finish(&d, 2500, true);
    TEST_ASSERT_EQUAL_UINT32(21, d.max_jitter_us);
    TEST_ASSERT_EQUAL_INT(TICK_OVERRUN, d.first_fault);
    TEST_ASSERT_EQUAL_UINT32(501, d.max_work_us);
}

/* 无中断与中断延迟两种漏拍检测都必须生效。 */
static void test_stall(void)
{
    diagnostic d = {0};
    diag_start(&d, true, 0);
    diag_check_liveness(&d, 1999);
    TEST_ASSERT_EQUAL_INT(STANDBY, d.state);
    diag_check_liveness(&d, 2000);
    TEST_ASSERT_EQUAL_INT(TICK_LOST, d.first_fault);
    d = (diagnostic){0};
    diag_start(&d, true, 0);
    diag_tick(&d, 2000, true);
    TEST_ASSERT_EQUAL_INT(TICK_LOST, d.first_fault);
}

/* 诊断上报能容纳最坏长度，接收统计不会改变状态。 */
static void test_report(void)
{
    diagnostic d = {.state = FAULT, .first_fault = TICK_LOST, .fault_us = UINT32_MAX,
                    .ticks = UINT32_MAX, .outer_ticks = UINT32_MAX,
                    .max_jitter_us = UINT32_MAX, .max_work_us = UINT32_MAX,
                    .gaps = UINT32_MAX, .overruns = UINT32_MAX};
    diag_io io = {0x02000000u, UINT32_MAX, UINT32_MAX};
    char line[DIAG_CAPACITY];
    size_t n = diag_report(line, &d, &io);
    TEST_ASSERT_TRUE(n > 0 && n < sizeof line);
    TEST_ASSERT_EQUAL_UINT32(n, strlen(line));
    TEST_ASSERT_NOT_NULL(strstr(line, "reset=0x02000000 state=2 fault=3"));
    TEST_ASSERT_NOT_NULL(strstr(line, "rx_drop=4294967295 rx_err=4294967295 motion=disabled\r\n"));
    TEST_ASSERT_EQUAL_INT(FAULT, d.state);
}

/* 编码器过零、机械轴每转计数与不可信增量。限值仅用于合成输入。 */
static void test_hall(void)
{
    float rad;
    TEST_ASSERT_TRUE(hall_step(65535, 0, 1, &rad));
    TEST_ASSERT_FLOAT_WITHIN(0.000001f, 0.00255f, rad);
    TEST_ASSERT_TRUE(hall_step(0, 65535, 1, &rad));
    TEST_ASSERT_FLOAT_WITHIN(0.000001f, -0.00255f, rad);
    TEST_ASSERT_TRUE(hall_step(0, 2464, 2464, &rad));
    TEST_ASSERT_FLOAT_WITHIN(0.00001f, 6.283185f, rad);
    TEST_ASSERT_FALSE(hall_step(0, 32768, 32767, &rad));
    TEST_ASSERT_FALSE(hall_step(0, 2, 1, &rad));
    TEST_ASSERT_FALSE(hall_step(0, 0, 0, &rad));
}

/* AS5600 跨零、方向与磁铁移位。 */
static void test_joint(void)
{
    float rad;
    TEST_ASSERT_TRUE(joint_angle(4095, 1, 0x20, 0, &rad));
    TEST_ASSERT_FLOAT_WITHIN(0.000001f, 0.001534f, rad);
    TEST_ASSERT_TRUE(joint_angle(0, 1, 0x20, 4095, &rad));
    TEST_ASSERT_FLOAT_WITHIN(0.000001f, -0.001534f, rad);
    TEST_ASSERT_TRUE(joint_angle(0, -1, 0x20, 1024, &rad));
    TEST_ASSERT_FLOAT_WITHIN(0.000001f, -1.570796f, rad);
    TEST_ASSERT_FALSE(joint_angle(0, 1, 0x20, 2048, &rad));
    TEST_ASSERT_FALSE(joint_angle(0, 1, 0x20, 4096, &rad));
    TEST_ASSERT_FALSE(joint_angle(0, 1, 0x00, 0, &rad));
    TEST_ASSERT_FALSE(joint_angle(0, 1, 0x30, 0, &rad));
    TEST_ASSERT_FALSE(joint_angle(0, 1, 0x28, 0, &rad));
}

/* 双路独立更新，伪帧不得推进时间戳和序号，过期判断跨回绕。 */
static void test_hx711(void)
{
    sample e5 = {0}, e6 = {0};
    TEST_ASSERT_FALSE(sample_fresh(&e5, 0, 10));
    hx711_read(&e5, UINT32_MAX - 2u, 0x800000, 25);
    hx711_read(&e6, 1, 0x7fffff, 25);
    TEST_ASSERT_EQUAL_INT32(-8388608, e5.raw);
    TEST_ASSERT_EQUAL_INT32(8388607, e6.raw);
    TEST_ASSERT_TRUE(sample_fresh(&e5, 7, 10));
    TEST_ASSERT_FALSE(sample_fresh(&e5, 8, 10));
    hx711_read(&e6, 9, 0, 24);
    TEST_ASSERT_FALSE(e6.valid);
    TEST_ASSERT_EQUAL_UINT32(1, e6.sequence);
    TEST_ASSERT_EQUAL_UINT32(1, e6.timestamp_us);
    hx711_read(&e5, 10, 0xffffff, 25);
    TEST_ASSERT_EQUAL_INT32(-1, e5.raw);
    TEST_ASSERT_EQUAL_UINT32(2, e5.sequence);
}

/* 电流通道只验证原码与电压（V），不引入未标定比例。 */
static void test_adc(void)
{
    float volts;
    TEST_ASSERT_TRUE(adc_volts(0, 3.3f, &volts));
    TEST_ASSERT_EQUAL_FLOAT(0, volts);
    TEST_ASSERT_TRUE(adc_volts(4095, 3.3f, &volts));
    TEST_ASSERT_FLOAT_WITHIN(0.00001f, 3.3f, volts);
    TEST_ASSERT_FALSE(adc_volts(4096, 3.3f, &volts));
    TEST_ASSERT_FALSE(adc_volts(4095, NAN, &volts));
    TEST_ASSERT_FALSE(adc_volts(4095, 0.0f, &volts));
}

/* 主机测试入口，返回失败数。 */
int main(void)
{
    UNITY_BEGIN();
    RUN_TEST(test_schedule);
    RUN_TEST(test_failed_start);
    RUN_TEST(test_recovery);
    RUN_TEST(test_latched_output);
    RUN_TEST(test_pending);
    RUN_TEST(test_stall);
    RUN_TEST(test_report);
    RUN_TEST(test_hall);
    RUN_TEST(test_joint);
    RUN_TEST(test_hx711);
    RUN_TEST(test_adc);
    return UNITY_END();
}
