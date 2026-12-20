#include "pwm_guard.h"
#include "unity.h"
#include <math.h>

/* 仅用于离线注入，所有时间单位为 µs，速度为 rad/s。 */
static const pwm_limits limits = {
    .max_counts = 2000, .rise_counts_per_ms = 500, .max_speed_rad_s = 10.0f,
    .hold_us = 1500, .ack_timeout_us = 4000, .tick_timeout_us = 2000,
    .feedback_timeout_us = 3000, .link_timeout_us = 8000,
    .command_timeout_us = 5000, .run_us = 30000
};

static pwm_guard g;
static pwm_input in;

/* 每例从冷启动开始，默认输入为新鲜的合成数据。 */
void setUp(void)
{
    g = (pwm_guard){0};
    in = (pwm_input){.duty = 0.75f, .feedback_ok = true, .command_ok = true,
                     .link_ok = true, .travel_ok = true, .both_low = true};
}

void tearDown(void) {}

/* 核对两路预期比较计数及主输出许可，允许值来自手算。 */
static void expect_output(uint16_t right, uint16_t left)
{
    TEST_ASSERT_EQUAL_UINT16(right, g.right);
    TEST_ASSERT_EQUAL_UINT16(left, g.left);
    TEST_ASSERT_EQUAL_INT(right || left, g.enable);
}

/* 以指定微秒数推进模型，同时检查方向互斥。 */
static void advance(uint32_t dt_us)
{
    in.now_us += dt_us;
    pwm_guard_step(&g, &in);
    TEST_ASSERT_FALSE(g.right && g.left);
}

/* 从明确许可到首次正向脉冲，模拟硬件在第 1 ms 确认双零。 */
static void start_forward(void)
{
    TEST_ASSERT_TRUE(pwm_guard_arm(&g, &limits, in.now_us));
    in.zero_ack = g.zero_seq;
    advance(1000);
    advance(1000);
    advance(1000);
    expect_output(500, 0);
}

/* 无许可或限值无效时不得产生非零比较值。 */
static void test_missing_limits(void)
{
    advance(1000);
    expect_output(0, 0);
    pwm_limits bad = limits;
    bad.hold_us = 0;
    TEST_ASSERT_FALSE(pwm_guard_arm(&g, &bad, in.now_us));
    TEST_ASSERT_EQUAL_INT(PWM_BAD_LIMITS, g.fault);
    TEST_ASSERT_FALSE(pwm_guard_arm(&g, &limits, in.now_us));
    expect_output(0, 0);
}

/* 双零确认前不能累计等待时间。回绕后仍按确认时刻计时，限制上升斜率和幅值。 */
static void test_ack_hold_and_ramp(void)
{
    in.now_us = UINT32_MAX - 3200u;
    TEST_ASSERT_TRUE(pwm_guard_arm(&g, &limits, in.now_us));
    TEST_ASSERT_NOT_EQUAL(0, g.zero_seq);
    advance(1000);
    advance(1000);
    expect_output(0, 0);
    in.zero_ack = g.zero_seq;
    advance(1000);
    advance(1499);
    expect_output(0, 0);
    advance(1000);
    expect_output(500, 0);
    advance(500);
    expect_output(750, 0);
    advance(1000);
    advance(1000);
    advance(1000);
    expect_output(2000, 0);
    in.duty = 0.125f;
    advance(1000);
    expect_output(625, 0);
}

/* 反向时丢弃先前确认，保持全低后只读取当拍请求。 */
static void test_reverse_requires_new_ack(void)
{
    start_forward();
    uint32_t old = g.zero_seq;
    in.duty = -0.25f;
    advance(1000);
    expect_output(0, 0);
    TEST_ASSERT_NOT_EQUAL(old, g.zero_seq);
    advance(1000);
    advance(1000);
    expect_output(0, 0);
    in.zero_ack = g.zero_seq;
    advance(1000);
    advance(1000);
    expect_output(0, 0);
    in.duty = -0.0625f;
    advance(500);
    expect_output(0, 250);
    advance(1000);
    expect_output(0, 312);
    in.duty = 0.75f;
    advance(1000);
    expect_output(0, 0);
}

/* 零请求不能绕过换向互锁，保持期内检测到高电平立即锁存。 */
static void test_zero_then_reverse(void)
{
    start_forward();
    in.duty = 0.0f;
    advance(1000);
    expect_output(0, 0);
    in.zero_ack = g.zero_seq;
    in.duty = -1.0f;
    advance(1000);
    expect_output(0, 0);
    in.both_low = false;
    advance(1000);
    TEST_ASSERT_EQUAL_INT(PWM_NOT_LOW, g.fault);
    expect_output(0, 0);
}

/* 确认超时边界不接受迟到的双零回执。 */
static void test_ack_deadline(void)
{
    TEST_ASSERT_TRUE(pwm_guard_arm(&g, &limits, 0));
    for (unsigned i = 0; i < 3; ++i) {
        advance(1000);
    }
    in.zero_ack = g.zero_seq;
    advance(1000);
    TEST_ASSERT_EQUAL_INT(PWM_ACK_TIMEOUT, g.fault);
    expect_output(0, 0);
}

/* 停止立即撤权，正常输入不能续跑，重新许可也不沿用旧确认。 */
static void test_stop_and_rearm(void)
{
    start_forward();
    pwm_guard_stop(&g);
    expect_output(0, 0);
    advance(1000);
    TEST_ASSERT_EQUAL_INT(PWM_STANDBY, g.state);
    expect_output(0, 0);
    TEST_ASSERT_TRUE(pwm_guard_arm(&g, &limits, in.now_us));
    advance(1000);
    advance(1000);
    advance(1000);
    expect_output(0, 0);
    TEST_ASSERT_FALSE(pwm_guard_arm(&g, &limits, in.now_us));
}

/* 检查首故障、停机、人工停止后仍锁存，以及重连不能重启。 */
static void expect_fault(pwm_fault fault, uint32_t dt_us)
{
    advance(dt_us);
    uint32_t when = in.now_us;
    expect_output(0, 0);
    TEST_ASSERT_EQUAL_INT(fault, g.fault);
    pwm_guard_stop(&g);
    in = (pwm_input){.now_us = when, .duty = 0.5f, .feedback_ok = true,
                     .command_ok = true, .link_ok = true, .travel_ok = true};
    advance(1000);
    TEST_ASSERT_FALSE(pwm_guard_arm(&g, &limits, in.now_us));
    TEST_ASSERT_EQUAL_INT(PWM_FAULT, g.state);
    TEST_ASSERT_EQUAL_INT(fault, g.fault);
    TEST_ASSERT_EQUAL_UINT32(when, g.fault_us);
    expect_output(0, 0);
}

/* 任何非法请求均须在浮点转比较值之前截断输出。 */
static void test_nonfinite_duty(void)
{
    start_forward();
    in.duty = NAN;
    expect_fault(PWM_BAD_DUTY, 1000);
}

/* 反向超速同样需要停机。 */
static void test_overspeed(void)
{
    start_forward();
    in.speed_rad_s = -10.0f;
    expect_fault(PWM_OVERSPEED, 1000);
}

/* 反馈年龄达到本地微秒时限即失效。 */
static void test_expired_feedback(void)
{
    start_forward();
    in.feedback_age_us = 3000;
    expect_fault(PWM_FEEDBACK, 1000);
}

/* 健康链路不能延长旧命令的有效期。 */
static void test_expired_command(void)
{
    start_forward();
    advance(1000);
    in.command_age_us = 5000;
    expect_fault(PWM_COMMAND, 1000);
}

/* 显式掉线立即撤权。 */
static void test_link_loss(void)
{
    start_forward();
    in.link_ok = false;
    expect_fault(PWM_LINK, 1000);
}

/* 在换向等待期间心跳过期也要锁存故障。 */
static void test_expired_link(void)
{
    start_forward();
    in.duty = -1.0f;
    advance(1000);
    in.link_age_us = 8000;
    expect_fault(PWM_LINK, 1000);
}

/* 非有限速度不能参与限速比较。 */
static void test_nonfinite_feedback(void)
{
    start_forward();
    in.speed_rad_s = INFINITY;
    expect_fault(PWM_FEEDBACK, 1000);
}

/* 反馈新鲜但标为无效也不能继续输出。 */
static void test_invalid_feedback(void)
{
    start_forward();
    in.feedback_ok = false;
    expect_fault(PWM_FEEDBACK, 1000);
}

/* 无效命令不可在等待确认期间隐式保留许可。 */
static void test_invalid_command(void)
{
    TEST_ASSERT_TRUE(pwm_guard_arm(&g, &limits, 0));
    in.command_ok = false;
    expect_fault(PWM_COMMAND, 1000);
}

/* 超出归一化范围视为输入故障，不能用幅值限幅掩盖。 */
static void test_duty_range(void)
{
    start_forward();
    in.duty = -1.01f;
    expect_fault(PWM_BAD_DUTY, 1000);
}

/* 行程检查失败时不能继续输出。 */
static void test_travel_limit(void)
{
    start_forward();
    in.travel_ok = false;
    expect_fault(PWM_TRAVEL, 1000);
}

/* 两拍之间达到超时边界时停机。 */
static void test_lost_tick(void)
{
    start_forward();
    expect_fault(PWM_TICK, 2000);
}

/* 启动和换向等待也消耗单次授权时长，重复许可不能延长。 */
static void test_run_deadline(void)
{
    start_forward();
    for (unsigned i = 0; i < 26; ++i) {
        advance(1000);
    }
    TEST_ASSERT_FALSE(pwm_guard_arm(&g, &limits, in.now_us));
    expect_fault(PWM_EXPIRED, 1000);
}

/* 即使仍在命令时限内，上一次许可发出的命令也不能在重新授权后生效。 */
static void test_pre_arm_command(void)
{
    start_forward();
    pwm_guard_stop(&g);
    advance(1000);
    TEST_ASSERT_TRUE(pwm_guard_arm(&g, &limits, in.now_us));
    in.zero_ack = g.zero_seq;
    in.command_age_us = 2000;
    expect_fault(PWM_COMMAND, 1000);
}

/* 序号回绕不能把默认的未确认值误当成本次确认。 */
static void test_zero_sequence_wrap(void)
{
    g.zero_seq = UINT32_MAX;
    TEST_ASSERT_TRUE(pwm_guard_arm(&g, &limits, 0));
    advance(1000);
    advance(1000);
    advance(1000);
    expect_output(0, 0);
    expect_fault(PWM_ACK_TIMEOUT, 1000);
}

/* 收到正确序号但输出未回低，不能开始保持计时。 */
static void test_ack_with_high_pin(void)
{
    TEST_ASSERT_TRUE(pwm_guard_arm(&g, &limits, 0));
    in.zero_ack = g.zero_seq;
    in.both_low = false;
    expect_fault(PWM_NOT_LOW, 1000);
}

/* 扫描 50 µs 周期内的更新相位。仅在定时器更新事件交接一对比较值。 */
static void test_update_phases(void)
{
    const float requests[] = {0.01f, 0.2f, 1.0f, -0.01f, -0.2f, -1.0f};
    for (unsigned k = 0; k < sizeof requests / sizeof requests[0]; ++k) {
        for (uint32_t offset = 1; offset <= 50; ++offset) {
            g = (pwm_guard){0};
            in.now_us = in.zero_ack = 0;
            TEST_ASSERT_TRUE(pwm_guard_arm(&g, &limits, 0));
            uint32_t off_us = 0;
            bool first = false, reversed = false;
            for (uint32_t t = offset; t <= 10000; t += 50) {
                /* 相位 50 µs 表示更新先于同一时刻的控制拍。 */
                if (t > in.now_us + 1000u) {
                    in.duty = in.now_us < 5000u ? requests[k] : -requests[k];
                    advance(1000);
                }
                TEST_ASSERT_TRUE(g.right <= 2000 && g.left <= 2000);
                TEST_ASSERT_EQUAL_INT(g.right || g.left, g.enable);
                in.both_low = !g.right && !g.left;
                if (in.both_low) {
                    in.zero_ack = g.zero_seq;
                    if (first && !off_us) {
                        off_us = t;
                    }
                } else if ((g.right > 0) == (requests[k] > 0.0f)) {
                    TEST_ASSERT_TRUE(t <= 6000);
                    first = true;
                } else {
                    TEST_ASSERT_TRUE(first && off_us && t - off_us >= 1500u);
                    reversed = true;
                }
            }
            TEST_ASSERT_TRUE(reversed);
        }
    }
}

/* 检查缺失、非有限、超周期和时间歧义等限值，测试表每行模拟一次冷启动。 */
static void test_invalid_limits(void)
{
    pwm_limits bad[7];
    for (unsigned i = 0; i < 7; ++i) {
        bad[i] = limits;
    }
    bad[0].max_counts = 5001;
    bad[1].max_speed_rad_s = NAN;
    bad[2].rise_counts_per_ms = 0;
    bad[3].link_timeout_us = 0;
    bad[4].run_us = UINT32_MAX;
    bad[5].hold_us = 30000;
    bad[6].feedback_timeout_us = 0;
    for (unsigned i = 0; i < 7; ++i) {
        pwm_guard cold = {0};
        TEST_ASSERT_FALSE(pwm_guard_arm(&cold, &bad[i], 100));
        TEST_ASSERT_EQUAL_INT(PWM_BAD_LIMITS, cold.fault);
        TEST_ASSERT_FALSE(cold.enable);
    }
}

/* 主机离线验证入口，返回失败数。 */
int main(void)
{
    UNITY_BEGIN();
    RUN_TEST(test_missing_limits);
    RUN_TEST(test_invalid_limits);
    RUN_TEST(test_ack_hold_and_ramp);
    RUN_TEST(test_reverse_requires_new_ack);
    RUN_TEST(test_zero_then_reverse);
    RUN_TEST(test_ack_deadline);
    RUN_TEST(test_stop_and_rearm);
    RUN_TEST(test_nonfinite_duty);
    RUN_TEST(test_overspeed);
    RUN_TEST(test_expired_feedback);
    RUN_TEST(test_expired_command);
    RUN_TEST(test_link_loss);
    RUN_TEST(test_expired_link);
    RUN_TEST(test_nonfinite_feedback);
    RUN_TEST(test_invalid_feedback);
    RUN_TEST(test_invalid_command);
    RUN_TEST(test_duty_range);
    RUN_TEST(test_travel_limit);
    RUN_TEST(test_lost_tick);
    RUN_TEST(test_run_deadline);
    RUN_TEST(test_pre_arm_command);
    RUN_TEST(test_zero_sequence_wrap);
    RUN_TEST(test_ack_with_high_pin);
    RUN_TEST(test_update_phases);
    return UNITY_END();
}
