#include "unity.h"
#include "diagnostic.h"
#include <math.h>
#include <string.h>

/* 每个测试使用独立的传感器实例，Unity 不需要公共准备和清理。 */
void setUp(void) {}
void tearDown(void) {}

/* 计数和时间戳同时回绕，反向跨零时应回到起点。 */
static void test_wrap(void)
{
    hall_tracker h = {0};
    hall_update(&h, 65535, UINT32_MAX - 99u, 2);
    TEST_ASSERT_FALSE(h.data.valid);
    hall_update(&h, 1, 900, 2);
    TEST_ASSERT_EQUAL_INT32(2, h.data.delta);
    TEST_ASSERT_EQUAL_UINT32(1000, h.data.dt_us);
    hall_update(&h, 65535, 1900, 2);
    TEST_ASSERT_EQUAL_INT32(-2, h.data.delta);
    TEST_ASSERT_EQUAL_INT32(0, h.data.total);
    TEST_ASSERT_EQUAL_INT32(0, h.data.window_delta);
    TEST_ASSERT_EQUAL_UINT32(2000, h.data.window_us);
}

/* 模拟 1 ms 一拍，每四拍增加一计数。比较单拍量化和八拍平均速度（rad/s）。 */
static void test_slow_speed(void)
{
    hall_tracker h = {0};
    for (uint32_t i = 0; i <= 32; ++i) {
        hall_update(&h, (uint16_t)(i / 4), i * 1000u, 2);
        if (i >= HALL_WINDOW) {
            TEST_ASSERT_FLOAT_WITHIN(0.001f, i % 4 == 0 ? 2.55f : 0.0f,
                                     hall_speed(h.data.delta, h.data.dt_us));
            TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.6375f,
                                     hall_speed(h.data.window_delta, h.data.window_us));
        }
    }
    TEST_ASSERT_EQUAL_INT32(8, h.data.total);
    TEST_ASSERT_TRUE(isnan(hall_speed(1, 0)));
}

/* 匀速直接反转时第 4 拍平均值为零，停转后第 8 拍窗口清空。 */
static void test_reversal_and_stop(void)
{
    hall_tracker h = {0};
    for (uint32_t i = 0; i <= 24; ++i) {
        uint16_t raw = i <= 8 ? i : (i <= 16 ? 16u - i : 0u);
        hall_update(&h, raw, 1000u * i, 1);
        if (i == 9) {
            TEST_ASSERT_EQUAL_INT32(-1, h.data.delta);
            TEST_ASSERT_EQUAL_INT32(6, h.data.window_delta);
        }
        if (i == 12) {
            TEST_ASSERT_EQUAL_INT32(0, h.data.window_delta);
        }
        if (i == 16) {
            TEST_ASSERT_EQUAL_INT32(-8, h.data.window_delta);
        }
    }
    TEST_ASSERT_EQUAL_INT32(0, h.data.window_delta);
    TEST_ASSERT_EQUAL_INT32(0, h.data.total);
}

/* 检查超限、歧义、时间异常和累计溢出。异常增量不计入累计值。 */
static void test_reject_and_resync(void)
{
    hall_tracker h = {0};
    hall_update(&h, 0, 0, 2);
    hall_update(&h, 1, 1000, 2);
    hall_update(&h, 4, 2000, 2);
    TEST_ASSERT_FALSE(h.data.valid);
    TEST_ASSERT_EQUAL_INT32(1, h.data.total);
    hall_update(&h, 5, 3010, 2);
    TEST_ASSERT_TRUE(h.data.valid);
    TEST_ASSERT_EQUAL_UINT32(1010, h.data.window_us);
    TEST_ASSERT_EQUAL_INT32(1, h.data.window_delta);
    hall_update(&h, 32773, 4010, INT16_MAX);
    hall_update(&h, 32773, 4010, 2);
    h.data.total = INT32_MAX;
    hall_update(&h, 32774, 5000, 2);
    TEST_ASSERT_EQUAL_INT32(INT32_MAX, h.data.total);
    h.data.total = INT32_MIN;
    hall_update(&h, 32773, 6000, 2);
    TEST_ASSERT_EQUAL_INT32(INT32_MIN, h.data.total);
    TEST_ASSERT_EQUAL_UINT32(5, h.data.rejected);
}

/* 跨回绕解析连续三字节，年龄从发起读算起，不从完成时刻算起。 */
static void test_as_read(void)
{
    as_reader r = {0};
    const uint32_t t = UINT32_MAX - 299u;
    const uint8_t data[] = {0x20, 0x0f, 0xff};
    TEST_ASSERT_EQUAL_INT(AS_READ, as_step(&r, t, AS_WAIT, NULL));
    TEST_ASSERT_EQUAL_INT(AS_IDLE, as_step(&r, t + 100, AS_WAIT, NULL));
    TEST_ASSERT_EQUAL_INT(AS_IDLE, as_step(&r, t + 600, AS_DONE, data));
    TEST_ASSERT_EQUAL_INT32(4095, r.data.angle.raw);
    TEST_ASSERT_EQUAL_UINT32(1, r.data.angle.sequence);
    TEST_ASSERT_TRUE(sample_fresh(&r.data.angle, t + AS_MAX_AGE_US, AS_MAX_AGE_US));
    TEST_ASSERT_FALSE(sample_fresh(&r.data.angle, t + AS_MAX_AGE_US + 1, AS_MAX_AGE_US));
    TEST_ASSERT_EQUAL_INT(AS_IDLE, as_step(&r, t + AS_PERIOD_US - 1, AS_WAIT, NULL));
    TEST_ASSERT_EQUAL_INT(AS_READ, as_step(&r, t + AS_MAX_AGE_US + 1, AS_WAIT, NULL));
    TEST_ASSERT_FALSE(r.data.angle.valid);
}

/* 磁铁移位是无效观测，不消耗总线重试次数，磁场恢复后读数可重新有效。 */
static void test_magnetic_status(void)
{
    as_reader r = {0};
    const uint8_t flags[] = {0, 0x30, 0x28, 0x20};
    for (unsigned i = 0; i < sizeof flags; ++i) {
        uint32_t t = AS_PERIOD_US * i;
        const uint8_t data[] = {flags[i], 0x0a, 0x35};
        TEST_ASSERT_EQUAL_INT(AS_READ, as_step(&r, t, AS_WAIT, NULL));
        TEST_ASSERT_EQUAL_INT(AS_IDLE, as_step(&r, t + 500, AS_DONE, data));
        TEST_ASSERT_EQUAL_INT(i == 3, r.data.angle.valid);
        TEST_ASSERT_EQUAL_UINT32(i + 1, r.data.angle.sequence);
    }
    TEST_ASSERT_EQUAL_UINT32(0, r.data.errors);
}

/* 传输异常不能伪造样本，恢复只清连续次数，保留错误记录。 */
static void test_retry(void)
{
    as_reader r = {0};
    const uint8_t data[] = {0x20, 0, 1};
    as_step(&r, 0, AS_WAIT, NULL);
    as_step(&r, 500, AS_DONE, data);
    as_step(&r, 4000, AS_WAIT, NULL);
    TEST_ASSERT_EQUAL_INT(AS_RESET, as_step(&r, 4200, AS_NACK, NULL));
    TEST_ASSERT_FALSE(r.data.angle.valid);
    TEST_ASSERT_EQUAL_INT(AS_IDLE, as_step(&r, 4300, AS_DONE, data));
    TEST_ASSERT_EQUAL_UINT32(1, r.data.angle.sequence);
    TEST_ASSERT_EQUAL_UINT32(0, r.data.angle.timestamp_us);
    TEST_ASSERT_EQUAL_INT(AS_READ, as_step(&r, 8000, AS_WAIT, NULL));
    TEST_ASSERT_EQUAL_INT(AS_RESET, as_step(&r, 8001, AS_BUS_ERROR, NULL));
    TEST_ASSERT_EQUAL_INT(AS_READ, as_step(&r, 12000, AS_WAIT, NULL));
    TEST_ASSERT_EQUAL_INT(AS_IDLE, as_step(&r, 12500, AS_DONE, data));
    TEST_ASSERT_TRUE(r.data.angle.valid);
    TEST_ASSERT_EQUAL_UINT32(2, r.data.angle.sequence);
    TEST_ASSERT_EQUAL_INT(AS_BUS_ERROR, r.data.last_error);
    TEST_ASSERT_EQUAL_UINT32(2, r.data.errors);
    TEST_ASSERT_EQUAL_UINT32(0, r.data.consecutive);
}

/* 卡死、迟到与非法高位共三次，锁住读取，霍尔与空调度继续。 */
static void test_timeout_and_stop(void)
{
    as_reader r = {0};
    const uint8_t data[] = {0x20, 0, 0};
    const uint8_t bad[] = {0x20, 0x10, 0};
    const uint32_t t = UINT32_MAX - 20u;
    as_step(&r, t, AS_WAIT, NULL);
    TEST_ASSERT_EQUAL_INT(AS_IDLE, as_step(&r, t + 1999, AS_WAIT, NULL));
    TEST_ASSERT_EQUAL_INT(AS_RESET, as_step(&r, t + 2000, AS_WAIT, NULL));
    TEST_ASSERT_EQUAL_INT(AS_TIMEOUT, r.data.last_error);
    as_step(&r, t + 4000, AS_WAIT, NULL);
    TEST_ASSERT_EQUAL_INT(AS_RESET, as_step(&r, t + 6000, AS_DONE, data));
    TEST_ASSERT_EQUAL_INT(AS_TIMEOUT, r.data.last_error);
    as_step(&r, t + 8000, AS_WAIT, NULL);
    TEST_ASSERT_EQUAL_INT(AS_RESET, as_step(&r, t + 8300, AS_DONE, bad));
    TEST_ASSERT_EQUAL_INT(AS_BAD_DATA, r.data.last_error);
    TEST_ASSERT_EQUAL_UINT32(0, r.data.angle.sequence);
    TEST_ASSERT_EQUAL_UINT32(3, r.data.consecutive);
    hall_tracker h = {0};
    diagnostic d = {0};
    diag_start(&d, true, 0);
    for (unsigned i = 1; i <= 1000; ++i) {
        TEST_ASSERT_EQUAL_INT(AS_IDLE, as_step(&r, t + 9000 + 1000*i, AS_WAIT, NULL));
        diag_tick(&d, 1000*i, true);
        hall_update(&h, (uint16_t)i, 1000*i, 2);
        diag_finish(&d, 1000*i + 1, false);
    }
    TEST_ASSERT_EQUAL_INT32(999, h.data.total);
    TEST_ASSERT_EQUAL_UINT32(250, d.outer_ticks);
    TEST_ASSERT_EQUAL_INT(STANDBY, d.state);
}

/* 串口最小负数和最大序号均能完整表示，不输出虚构标定值。 */
static void test_encoder_line(void)
{
    encoder_snapshot s = {0};
    s.hall.total = INT32_MIN;
    s.hall.delta = -1;
    s.joint.angle.sequence = UINT32_MAX;
    char line[ENCODER_CAPACITY];
    size_t n = encoder_report(line, &s);
    TEST_ASSERT_TRUE(n > 0 && n < sizeof line);
    TEST_ASSERT_EQUAL_UINT32(n, strlen(line));
    TEST_ASSERT_NOT_NULL(strstr(line, "sum=-2147483648 d1=-1"));
    TEST_ASSERT_NOT_NULL(strstr(line, "seq=4294967295 as_ok=0"));
    TEST_ASSERT_EQUAL_STRING("\r\n", line + n - 2);
    /* 115200、8N1 的最坏双行发送时间必须小于报告周期。 */
    TEST_ASSERT_TRUE((DIAG_CAPACITY + ENCODER_CAPACITY) * 10000u < 115200u * DIAG_PERIOD_MS);
}

/* 主机测试入口，返回失败数。 */
int main(void)
{
    UNITY_BEGIN();
    RUN_TEST(test_wrap);
    RUN_TEST(test_slow_speed);
    RUN_TEST(test_reversal_and_stop);
    RUN_TEST(test_reject_and_resync);
    RUN_TEST(test_as_read);
    RUN_TEST(test_magnetic_status);
    RUN_TEST(test_retry);
    RUN_TEST(test_timeout_and_stop);
    RUN_TEST(test_encoder_line);
    return UNITY_END();
}
