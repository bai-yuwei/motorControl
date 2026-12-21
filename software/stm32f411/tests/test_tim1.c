#include "main.h"
#include "app.h"
#include "diagnostic.h"
#include "pwm_guard.h"
#include "tim1_preload.h"
#include "unity.h"
#include <string.h>

TIM_HandleTypeDef htim2 = {.PSC = 99, .ARR = 999};
TIM_HandleTypeDef htim5 = {.PSC = 99, .ARR = UINT32_MAX};
TIM_TypeDef timer1;
GPIO_TypeDef port_a, port_b;
RCC_TypeDef rcc;
USART_TypeDef serial = {.BRR = 434, .SR = USART_SR_TXE};
uint32_t millis, irq_mask;
static uint32_t active_right, active_left;
static tim1_preload port;
static pwm_guard guard;
static pwm_input input;

/* 仅用于合成输入，时间单位 µs，速度单位 rad/s。 */
static const pwm_limits limits = {
    .max_counts = 2000, .rise_counts_per_ms = 500, .max_speed_rad_s = 10.0f,
    .hold_us = 1500, .ack_timeout_us = 4000, .tick_timeout_us = 2000,
    .feedback_timeout_us = 3000, .link_timeout_us = 8000,
    .command_timeout_us = 5000, .run_us = 30000
};

/* 模拟外设复位，同时清除影子寄存器和活动值（计数）。 */
void reset_tim1(void)
{
    rcc.APB2RSTR |= RCC_APB2RSTR_TIM1RST;
    timer1 = (TIM_TypeDef){0};
    active_right = active_left = 0;
}

/* 引脚初始化只接受推挽 GPIO 模式，记录 PA8/PA9 方向。 */
void HAL_GPIO_Init(GPIO_TypeDef *gpio, GPIO_InitTypeDef *pins)
{
    TEST_ASSERT_EQUAL_UINT32(GPIO_MODE_OUTPUT_PP, pins->Mode);
    if (gpio == GPIOA) {
        TEST_ASSERT_EQUAL_HEX32(0x300, pins->Pin);
        gpio->MODER = 0x50000;
    }
}

/* 模拟清除 TIM2 挂起中断，无返回值。 */
void HAL_NVIC_ClearPendingIRQ(int irq) { TEST_ASSERT_EQUAL_INT(TIM2_IRQn, irq); }

/* 只允许 TIM5 自由计时，成功返回 HAL_OK。 */
int HAL_TIM_Base_Start(TIM_HandleTypeDef *timer) { return timer == TIM5 ? HAL_OK : 1; }
/* 只允许 TIM2 中断计时，成功返回 HAL_OK。 */
int HAL_TIM_Base_Start_IT(TIM_HandleTypeDef *timer) { return timer == TIM2 ? HAL_OK : 1; }

/* 各用例从早期禁能和全零实例开始。 */
void setUp(void)
{
    app_early();
    port = (tim1_preload){0};
    guard = (pwm_guard){0};
    input = (pwm_input){.feedback_ok = true, .command_ok = true, .link_ok = true,
                        .travel_ok = true, .now_us = UINT32_MAX - 2200u};
}

/* 各例结束时不允许引脚复用或开放任何输出。 */
void tearDown(void)
{
    TEST_ASSERT_EQUAL_HEX32(0x50000, GPIOA->MODER);
    TEST_ASSERT_EQUAL_UINT32(0, TIM1->CCER | TIM1->BDTR);
}

/* 模拟一次自然溢出，只有允许更新时才把预装载值移入活动寄存器。 */
static void overflow(void)
{
    TEST_ASSERT_EQUAL_HEX32(0x85, TIM1->CR1);
    TEST_ASSERT_EQUAL_HEX32(0x6868, TIM1->CCMR1);
    TEST_ASSERT_EQUAL_UINT32(0, TIM1->CCER | TIM1->BDTR | TIM1->DIER);
    TEST_ASSERT_EQUAL_UINT32(0, TIM1->PSC | TIM1->RCR);
    TEST_ASSERT_EQUAL_UINT32(4999, TIM1->ARR);
    active_right = TIM1->CCR1;
    active_left = TIM1->CCR2;
    TEST_ASSERT_FALSE(active_right && active_left);
    TIM1->SR |= TIM_SR_UIF;
}

/* 复位后寄存器必须保持清零，普通提交不能恢复计时。 */
static void expect_reset(void)
{
    TEST_ASSERT_TRUE(RCC->APB2RSTR & RCC_APB2RSTR_TIM1RST);
    TEST_ASSERT_EQUAL_UINT32(0, TIM1->CCR1 | TIM1->CCR2 | TIM1->CR1);
    TEST_ASSERT_EQUAL_UINT32(0, active_right | active_left);
    TEST_ASSERT_EQUAL_HEX32(0x3000000, GPIOA->BSRR);
}

/* 旧 UIF、写入和重复请求均不能代替本次更新；序号回绕跳过零。 */
static void test_fresh_update(void)
{
    TEST_ASSERT_EQUAL_UINT32(PWM_PERIOD_COUNTS, TIM1_PERIOD_COUNTS);
    TEST_ASSERT_TRUE(tim1_preload_start(&port, UINT32_MAX));
    TEST_ASSERT_EQUAL_UINT32(TIM_EGR_UG, TIM1->EGR);
    TIM1->EGR = 0;
    TEST_ASSERT_TRUE(tim1_preload_poll(&port));
    TEST_ASSERT_EQUAL_UINT32(0, port.zero_ack);
    overflow();
    TEST_ASSERT_TRUE(tim1_preload_zero(&port, UINT32_MAX));
    TEST_ASSERT_TRUE(tim1_preload_poll(&port));
    TEST_ASSERT_EQUAL_UINT32(UINT32_MAX, port.zero_ack);
    overflow();
    TEST_ASSERT_TRUE(tim1_preload_zero(&port, 1));
    TEST_ASSERT_TRUE(tim1_preload_poll(&port));
    TEST_ASSERT_EQUAL_UINT32(0, port.zero_ack);
    TEST_ASSERT_EQUAL_UINT32(0, TIM1->EGR);
    overflow();
    TEST_ASSERT_TRUE(tim1_preload_poll(&port));
    TEST_ASSERT_EQUAL_UINT32(1, port.zero_ack);
}

/* 用实驱动回读构造本拍互锁输入，推进 1 ms，停机立即复位。 */
static void step(float duty)
{
    input.now_us += 1000;
    input.duty = duty;
    input.both_low = tim1_preload_poll(&port);
    input.zero_ack = port.zero_ack;
    pwm_guard_step(&guard, &input);
    if (guard.state == PWM_FAULT || guard.state == PWM_STANDBY) {
        tim1_preload_stop(&port);
    } else if (guard.enable) {
        TEST_ASSERT_TRUE(tim1_preload_stage(&port, guard.zero_seq, guard.right, guard.left));
    } else {
        TEST_ASSERT_TRUE(tim1_preload_zero(&port, guard.zero_seq));
    }
}

/* 模拟已授权的主机用例，保持 1500 µs 后产生首对比较值，尚未生效。 */
static void first_pair(float duty)
{
    TEST_ASSERT_TRUE(pwm_guard_arm(&guard, &limits, input.now_us));
    TEST_ASSERT_TRUE(tim1_preload_start(&port, guard.zero_seq));
    overflow();
    step(duty);
    step(duty);
    TEST_ASSERT_FALSE(guard.enable);
    step(duty);
    TEST_ASSERT_TRUE(guard.enable);
    TEST_ASSERT_EQUAL_UINT32(0, active_right | active_left);
}

/* 正反两个方向换向，确认双零后重新计时，停止时丢弃未生效的比较对。 */
static void test_reverse(void)
{
    for (int sign = -1; sign <= 1; sign += 2) {
        first_pair((float)sign);
        overflow();
        TEST_ASSERT_EQUAL_UINT32(sign > 0 ? 500 : 0, active_right);
        TEST_ASSERT_EQUAL_UINT32(sign < 0 ? 500 : 0, active_left);
        step((float)-sign);
        TEST_ASSERT_EQUAL_UINT32(0, TIM1->CCR1 | TIM1->CCR2);
        TEST_ASSERT_EQUAL_UINT32(500, active_right + active_left);
        step((float)-sign);
        TEST_ASSERT_EQUAL_INT(PWM_WAIT_ZERO, guard.state);
        overflow();
        step((float)-sign);
        TEST_ASSERT_EQUAL_INT(PWM_HOLD, guard.state);
        step((float)-sign);
        TEST_ASSERT_EQUAL_UINT32(0, TIM1->CCR1 | TIM1->CCR2);
        step((float)-sign);
        overflow();
        TEST_ASSERT_EQUAL_UINT32(sign < 0 ? 500 : 0, active_right);
        TEST_ASSERT_EQUAL_UINT32(sign > 0 ? 500 : 0, active_left);
        step((float)-sign);
        TEST_ASSERT_EQUAL_UINT32(1000, TIM1->CCR1 + TIM1->CCR2);
        pwm_guard_stop(&guard);
        step(0);
        expect_reset();
    }
}

/* 确认到达超时边界仍须停机，迟到的正常写入不能恢复。 */
static void test_late_ack(void)
{
    first_pair(1);
    overflow();
    step(0);
    for (unsigned i = 0; i < 3; i++) {
        step(0);
    }
    overflow();
    step(1);
    TEST_ASSERT_EQUAL_INT(PWM_ACK_TIMEOUT, guard.fault);
    TEST_ASSERT_FALSE(tim1_preload_stage(&port, guard.zero_seq, 100, 0));
    expect_reset();
}

/* 断链时同时丢弃已生效值和待更新值，重连不能恢复许可。 */
static void test_link_fault(void)
{
    first_pair(1);
    overflow();
    step(1);
    TEST_ASSERT_EQUAL_UINT32(500, active_right);
    TEST_ASSERT_EQUAL_UINT32(1000, TIM1->CCR1);
    input.link_ok = false;
    step(1);
    expect_reset();
    input.link_ok = true;
    step(1);
    TEST_ASSERT_EQUAL_INT(PWM_LINK, guard.fault);
    TEST_ASSERT_FALSE(guard.enable);
    expect_reset();
}

/* 非零提交前必须有匹配回执，禁止超界、双高、直接反向和未更新时覆盖。 */
static void test_invalid_pairs(void)
{
    const uint16_t pairs[][2] = {{0, 0}, {1, 1}, {5001, 0}, {0, 5001}};
    for (unsigned i = 0; i < sizeof pairs / sizeof pairs[0]; i++) {
        TEST_ASSERT_TRUE(tim1_preload_start(&port, 1));
        overflow();
        TEST_ASSERT_TRUE(tim1_preload_poll(&port));
        TEST_ASSERT_FALSE(tim1_preload_stage(&port, 1, pairs[i][0], pairs[i][1]));
        expect_reset();
    }
    TEST_ASSERT_TRUE(tim1_preload_start(&port, 1));
    TEST_ASSERT_FALSE(tim1_preload_stage(&port, 1, 1, 0));
    expect_reset();
    first_pair(1);
    TEST_ASSERT_FALSE(tim1_preload_stage(&port, guard.zero_seq, 100, 0));
    expect_reset();
    pwm_guard_stop(&guard);
    first_pair(1);
    overflow();
    TEST_ASSERT_FALSE(tim1_preload_stage(&port, guard.zero_seq, 0, 100));
    expect_reset();
}

/* 旧序号不能复用，未确认双零不能被新序号覆盖。 */
static void test_invalid_sequence(void)
{
    TEST_ASSERT_FALSE(tim1_preload_start(&port, 0));
    expect_reset();
    TEST_ASSERT_TRUE(tim1_preload_start(&port, 2));
    TEST_ASSERT_FALSE(tim1_preload_zero(&port, 3));
    expect_reset();
    first_pair(1);
    overflow();
    TEST_ASSERT_FALSE(tim1_preload_zero(&port, guard.zero_seq));
    expect_reset();
}

/* 跟踪预装载、时钟、输出门控和引脚漂移，异常当次即复位。 */
static void test_drift(void)
{
    uint32_t *regs[] = {&TIM1->ARR, &TIM1->CCMR1, &TIM1->CCR1, &TIM1->CCR2,
                        &TIM1->CR1, &TIM1->SMCR, &TIM1->DIER, &TIM1->CCER,
                        &TIM1->BDTR, &GPIOA->MODER, &GPIOA->OTYPER, &GPIOA->ODR,
                        &GPIOA->IDR, &RCC->APB2ENR, &RCC->AHB1ENR};
    const uint32_t bits[] = {1, 8, 1, 1, 1, 1, 1, 1, 0x8000, 0x30000, 256, 512, 256, 1, 1};
    for (unsigned i = 0; i < sizeof regs / sizeof regs[0]; i++) {
        TEST_ASSERT_TRUE(tim1_preload_start(&port, 1));
        overflow();
        const uint32_t saved = *regs[i];
        *regs[i] ^= bits[i];
        TEST_ASSERT_FALSE(tim1_preload_poll(&port));
        TEST_ASSERT_EQUAL_UINT32(0, port.zero_ack);
        expect_reset();
        *regs[i] = saved;
    }
}

/* 模拟应用 1 ms 节拍，不注入串口命令。 */
static void tick(void)
{
    millis++;
    htim5.CNT += 1000;
    app_tick_begin();
    app_tick_end();
}

/* 核对只读诊断中的固件版本、状态和首故障字段。 */
static void report(const char *fields)
{
    char line[DIAG_CAPACITY] = {0};
    for (size_t i = 0; i < sizeof line - 1; i++) {
        app_poll();
        line[i] = (char)serial.DR;
        if (line[i] == '\n') {
            break;
        }
    }
    TEST_ASSERT_NOT_NULL_MESSAGE(strstr(line, fields), line);
    TEST_ASSERT_NOT_NULL(strstr(line, "fw=04A-tim1-zero-1 "));
    TEST_ASSERT_NOT_NULL(strstr(line, " motion=disabled\r\n"));
}

/* 只计数，连续 100 拍均须提交双零，不能开启物理输出。 */
static void healthy(void)
{
    app_start();
    for (unsigned i = 0; i < 100; i++) {
        overflow();
        tick();
        TEST_ASSERT_EQUAL_UINT32(0, TIM1->SR | TIM1->CCR1 | TIM1->CCR2);
    }
    report(" state=1 fault=0 ");
}

/* 上拍有更新，本拍缺失，不能沿用上次回执。 */
static void no_update(void)
{
    app_start();
    overflow();
    tick();
    tick();
    expect_reset();
    tick();
    expect_reset();
    report(" state=2 fault=3 ");
}

/* 主输出位漂移，应用当拍复位并锁存。 */
static void drift(void)
{
    app_start();
    overflow();
    TIM1->BDTR = 0x8000;
    tick();
    expect_reset();
    report(" state=2 fault=2 ");
}

/* 启动前引脚误设为复用，拒绝启动定时器。 */
static void bad_mode(void)
{
    GPIOA->MODER = 0xa0000;
    app_start();
    expect_reset();
    TEST_ASSERT_EQUAL_UINT32(0, RCC->APB2ENR & RCC_APB2ENR_TIM1EN);
    GPIOA->MODER = 0x50000;
    report(" state=2 fault=1 ");
}

/* 入口检查之后输出锁存异常，应在中断返回前停止。 */
static void exit_fault(void)
{
    app_start();
    overflow();
    htim5.CNT = 1000;
    app_tick_begin();
    GPIOA->ODR = LPWM_Pin;
    app_tick_end();
    expect_reset();
    report(" state=2 fault=2 ");
}

/* TIM2 停摆后由主循环撤销内部计数，恢复节拍不得续跑。 */
static void stalled(void)
{
    app_start();
    millis = 2;
    htim5.CNT = 2000;
    report(" state=2 fault=3 ");
    expect_reset();
    tick();
    expect_reset();
}

/* 无参数运行驱动组，单参数选择独立应用场景，返回失败数。 */
int main(int argc, char **argv)
{
    UNITY_BEGIN();
    if (argc == 1) {
        RUN_TEST(test_fresh_update);
        RUN_TEST(test_reverse);
        RUN_TEST(test_late_ack);
        RUN_TEST(test_link_fault);
        RUN_TEST(test_invalid_pairs);
        RUN_TEST(test_invalid_sequence);
        RUN_TEST(test_drift);
    } else if (!strcmp(argv[1], "healthy")) {
        RUN_TEST(healthy);
    } else if (!strcmp(argv[1], "no_update")) {
        RUN_TEST(no_update);
    } else if (!strcmp(argv[1], "drift")) {
        RUN_TEST(drift);
    } else if (!strcmp(argv[1], "bad_mode")) {
        RUN_TEST(bad_mode);
    } else if (!strcmp(argv[1], "exit_fault")) {
        RUN_TEST(exit_fault);
    } else if (!strcmp(argv[1], "stalled")) {
        RUN_TEST(stalled);
    } else {
        return 1;
    }
    return UNITY_END();
}
