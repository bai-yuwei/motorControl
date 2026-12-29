#include "main.h"
#include "app.h"
#include "app_log.h"
#include "motion_jog.h"
#include "diag_protocol.h"
#include "diagnostic.h"
#include "encoder_port.h"
#include "unity.h"
#include <string.h>

TIM_HandleTypeDef htim2 = {.PSC = 99, .ARR = 999};
TIM_HandleTypeDef htim5 = {.PSC = 99, .ARR = UINT32_MAX};
GPIO_TypeDef port_a, port_b;
RCC_TypeDef rcc;
USART_TypeDef serial = {.BRR = 434, .SR = USART_SR_TXE};
FLASH_TypeDef flash = {.OPTCR = FLASH_OPTCR_WDG_SW};
uint32_t millis, irq_mask;
static unsigned starts, feeds, sensor_polls, encoder_ticks;
static bool timer_running, init_error, feed_error, in_tick, inhibited;
static IWDG_HandleTypeDef *watchdog;

void setUp(void) {}
void tearDown(void) { TEST_ASSERT_EQUAL_UINT32(0, irq_mask); }

/* 模拟 HAL 外设边界。初始化引脚前应已清除输出锁存器。 */
void HAL_GPIO_Init(GPIO_TypeDef *port, GPIO_InitTypeDef *pins)
{
    TEST_ASSERT_EQUAL_HEX32(pins->Pin << 16, port->BSRR);
}

void HAL_NVIC_ClearPendingIRQ(int irq) { TEST_ASSERT_EQUAL_INT(TIM2_IRQn, irq); }
int HAL_TIM_Base_Start(TIM_HandleTypeDef *timer) { return timer == TIM5 ? HAL_OK : 1; }

/* 记录节拍是否启动，实际中断由用例注入。 */
int HAL_TIM_Base_Start_IT(TIM_HandleTypeDef *timer)
{
    timer_running = timer == TIM2;
    return timer_running ? HAL_OK : 1;
}

/* 只接受标称 32 kHz 下的 100 ms 诊断配置，拒绝在中断内初始化。 */
int HAL_IWDG_Init(IWDG_HandleTypeDef *wd)
{
    TEST_ASSERT_FALSE(in_tick);
    TEST_ASSERT_EQUAL_INT(IWDG, wd->Instance);
    TEST_ASSERT_EQUAL_UINT32(IWDG_PRESCALER_32, wd->Init.Prescaler);
    TEST_ASSERT_EQUAL_UINT32(99, wd->Init.Reload);
    watchdog = wd;
    starts++;
    return init_error ? 1 : HAL_OK;
}

/* 喂狗只能发生在主循环完成外设服务后，判定和刷新之间不能被中断打断。 */
int HAL_IWDG_Refresh(IWDG_HandleTypeDef *wd)
{
    TEST_ASSERT_EQUAL_PTR(watchdog, wd);
    TEST_ASSERT_FALSE(in_tick);
    TEST_ASSERT_TRUE(sensor_polls > feeds);
    TEST_ASSERT_EQUAL_UINT32(1, irq_mask);
    feeds++;
    return feed_error ? 1 : HAL_OK;
}

/* 替代传感器外设，仅统计被调用的服务次数。 */
bool encoder_start(void) { return true; }
bool sensors_start(void) { return true; }
void sensors_inhibit(void) { inhibited = true; }
void encoder_tick(uint32_t us) { (void)us; encoder_ticks++; }
current_pair sensors_tick(uint32_t us)
{
    return (current_pair){.right = 12, .left = 34, .timestamp_us = us - 980u,
                          .sequence = encoder_ticks, .valid = true};
}
void encoder_poll(void) {}
void sensors_poll(void) { sensor_polls++; }
encoder_snapshot encoder_latest(void) { return (encoder_snapshot){0}; }
sensor_snapshot sensors_latest(void) { return (sensor_snapshot){0}; }

/* 清空模拟写寄存器，后续检查是否在当前故障路径重新下发双低。 */
static void forget_writes(void)
{
    port_a.BSRR = port_b.BSRR = 0;
}

/* 模拟冷启动，首次 GPIO 清零不能掩盖后面的停机断言。 */
static void boot(void)
{
    app_early();
    forget_writes();
    app_start();
}

/* 核对外设复位及两组端口清零操作。 */
static void expect_off(void)
{
    TEST_ASSERT_TRUE(rcc.APB2RSTR & RCC_APB2RSTR_TIM1RST);
    TEST_ASSERT_EQUAL_HEX32(0x03000000, port_a.BSRR);
    TEST_ASSERT_EQUAL_HEX32(0x10010000, port_b.BSRR);
    TEST_ASSERT_TRUE(inhibited);
}

/* 注入完整 1 ms 中断，入口和出口相隔 7 µs，不运行主循环。 */
static void tick(void)
{
    TEST_ASSERT_TRUE(timer_running);
    in_tick = true;
    millis++;
    htim5.CNT += 993;
    app_tick_begin();
    htim5.CNT += 7;
    app_tick_end();
    in_tick = false;
}

/* 从模拟 USART2 实际发送寄存器接收首行，检查故障码与复位原因。 */
static void expect_report(const char *fields)
{
    char line[DIAG_CAPACITY] = {0};
    for (size_t i = 0; i < sizeof line - 1; ++i) {
        app_poll();
        line[i] = (char)serial.DR;
        if (line[i] == '\n') {
            break;
        }
    }
    TEST_ASSERT_NOT_NULL_MESSAGE(strstr(line, fields), line);
    TEST_ASSERT_NOT_NULL(strstr(line, "fw=04A-watchdog-1 "));
    TEST_ASSERT_NOT_NULL(strstr(line, " motion=disabled\r\n"));
}

/* 模拟接收溢出及发送忙，核对首帧计数、逐字节发送和主循环进度。 */
static void uart_busy(void)
{
    boot();
    serial.SR = USART_SR_RXNE | USART_SR_ORE | USART_SR_FE;
    serial.DR = 0xa5u;
    app_poll();
    TEST_ASSERT_EQUAL_HEX32(0xa5u, serial.DR);
    serial.SR = 0;
    tick();
    app_poll();
    TEST_ASSERT_EQUAL_UINT32(1, feeds);
    TEST_ASSERT_EQUAL_HEX32(0xa5u, serial.DR);
    serial.SR = USART_SR_TXE;
    expect_report(" rx_drop=1 rx_err=1 ");
}

static size_t make_command(uint8_t *out, uint8_t type, uint32_t session,
                           uint32_t sequence)
{
    out[0] = 0xa5u;
    out[1] = 0x5au;
    out[2] = DIAG_PROTOCOL_VERSION;
    out[3] = type;
    out[4] = out[5] = 0u;
    for (unsigned i = 0; i < 4u; ++i) {
        out[6u + i] = (uint8_t)(session >> (8u * i));
        out[10u + i] = (uint8_t)(sequence >> (8u * i));
    }
    const uint16_t crc = diag_protocol_crc16(out + 2, 12u);
    out[14] = (uint8_t)crc;
    out[15] = (uint8_t)(crc >> 8);
    return 16u;
}

/* 通过模拟 USART 逐字节发送命令并解析完整二进制响应。 */
static diag_protocol_frame send_command(uint8_t type, uint32_t session,
                                        uint32_t sequence)
{
    uint8_t request[DIAG_PROTOCOL_MAX_FRAME];
    const size_t request_length = make_command(request, type, session, sequence);
    for (size_t i = 0; i < request_length; ++i) {
        serial.SR = USART_SR_RXNE | USART_SR_TXE;
        serial.DR = request[i];
        app_poll();
    }
    /* 接收完整帧的同一轮若 TXE 置位，必须先发响应同步字。 */
    TEST_ASSERT_EQUAL_HEX8(0xa5u, serial.DR);
    diag_protocol parser;
    diag_protocol_frame response_frame = {0};
    diag_protocol_init(&parser);
    for (size_t i = 0; i < DIAG_PROTOCOL_MAX_FRAME; ++i) {
        const uint8_t byte = (uint8_t)serial.DR;
        if (diag_protocol_feed(&parser, byte, &response_frame) == DIAG_PROTOCOL_FRAME) {
            return response_frame;
        }
        serial.SR = USART_SR_TXE;
        app_poll();
    }
    TEST_FAIL_MESSAGE("protocol response timeout");
    return response_frame;
}

/* D29 四类禁能命令均走应用串口接收路径，停止重复请求保持双低。 */
static void protocol_commands(void)
{
    boot();
    diag_protocol_frame response_frame = send_command(1u, 0x1234u, 1u);
    TEST_ASSERT_EQUAL_UINT8(0x81u, response_frame.type);
    TEST_ASSERT_EQUAL_UINT8(0u, response_frame.payload[0]);
    response_frame = send_command(2u, 0x1234u, 2u);
    TEST_ASSERT_EQUAL_UINT8(0x82u, response_frame.type);
    TEST_ASSERT_EQUAL_UINT8(0u, response_frame.payload[0]);
    TEST_ASSERT_EQUAL_UINT8(STANDBY, response_frame.payload[2]);
    response_frame = send_command(3u, 0x1234u, 3u);
    TEST_ASSERT_EQUAL_UINT8(0u, response_frame.payload[0]);
    TEST_ASSERT_EQUAL_HEX32(0x03000000u, port_a.BSRR);
    response_frame = send_command(3u, 0x1234u, 3u);
    TEST_ASSERT_EQUAL_UINT8(0u, response_frame.payload[0]);
    response_frame = send_command(9u, 0x1234u, 4u);
    TEST_ASSERT_EQUAL_UINT8(1u, response_frame.payload[0]);
    TEST_ASSERT_EQUAL_UINT8(4u, response_frame.payload[1]);
}

/* 应用层点动入口必须只在待机接受一次授权，并在停止时统一关断。 */
static void app_jog_gate(void)
{
    const jog_limits limits = {.max_duration_us = 5000u, .max_abs_duty = 0.2f};
    float duty = 0.0f;
    boot();
    TEST_ASSERT_TRUE(app_jog_authorize(&limits, 100u, 0.1f, 1000u));
    TEST_ASSERT_TRUE(app_jog_step(200u, false, true, &duty));
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.1f, duty);
    TEST_ASSERT_FALSE(app_jog_step(300u, true, true, &duty));
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.0f, duty);
    expect_off();
    TEST_ASSERT_TRUE(app_jog_authorize(&limits, 400u, 0.1f, 1000u));
    app_jog_stop();
    expect_off();
}

/* 正常双进度跨两个时钟回绕，每拍至多喂一次，单独空转不能重复喂狗。 */
static void healthy(void)
{
    htim5.CNT = UINT32_MAX - 1500;
    millis = UINT32_MAX - 2;
    boot();
    TEST_ASSERT_EQUAL_UINT32(1, starts);
    app_poll();
    TEST_ASSERT_EQUAL_UINT32(0, feeds);
    for (unsigned i = 1; i <= 100; ++i) {
        tick();
        TEST_ASSERT_EQUAL_UINT32(i - 1, feeds);
        app_poll();
        app_poll();
        TEST_ASSERT_EQUAL_UINT32(i, feeds);
    }
}

/* 主循环卡死时 TIM2 不能代喂，主循环恢复后也不得补喂。 */
static void stalled_main(void)
{
    boot();
    for (unsigned i = 0; i < 10; ++i) {
        tick();
    }
    expect_off();
    expect_report(" state=2 fault=6 ");
    TEST_ASSERT_EQUAL_UINT32(0, feeds);
}

/* TIM2 停摆由主循环独立关断，恢复中断也不得解除故障。 */
static void stalled_timer(void)
{
    boot();
    millis = 2;
    htim5.CNT = 2000;
    app_poll();
    expect_off();
    tick();
    app_poll();
    TEST_ASSERT_EQUAL_UINT32(0, feeds);
}

/* SysTick 停止推进时，健康节拍和前台空转不足以喂狗。 */
static void stalled_systick(void)
{
    boot();
    for (unsigned i = 0; i < 11; ++i) {
        tick();
        millis = 0;
        app_poll();
    }
    expect_off();
    TEST_ASSERT_EQUAL_UINT32(0, feeds);
}

/* TIM5 卡死时，不能靠 SysTick 和 TIM2 计数蒙混过关。 */
static void stalled_clock(void)
{
    boot();
    for (unsigned i = 0; i < 20; ++i) {
        millis++;
        app_tick_begin();
        app_tick_end();
        app_poll();
    }
    TEST_ASSERT_EQUAL_UINT32(1, starts);
    TEST_ASSERT_EQUAL_UINT32(0, feeds);
}

/* 前两拍的入口抖动和执行时间不同，缓存须保留各自拍的值。 */
static void log_window(void)
{
    boot();
    tick();
    app_poll();
    tick();
    step_log_record r;
    TEST_ASSERT_FALSE(app_log_read(2, &r));
    TEST_ASSERT_TRUE(app_log_read(1, &r));
    TEST_ASSERT_EQUAL_UINT32(0, r.jitter_us);
    TEST_ASSERT_EQUAL_UINT32(7, r.work_us);
    TEST_ASSERT_EQUAL_UINT32(1, r.tick);
    TEST_ASSERT_EQUAL_UINT32(2, r.adc_sequence);
    TEST_ASSERT_EQUAL_UINT32(980, r.adc_age_us);
    TEST_ASSERT_EQUAL_UINT16(12, r.adc_right);
    TEST_ASSERT_EQUAL_UINT16(34, r.adc_left);
    TEST_ASSERT_TRUE(r.flags & STEP_LOG_ADC_VALID);
    irq_mask = 1;
    TEST_ASSERT_TRUE(app_log_read(0, &r));
    TEST_ASSERT_EQUAL_UINT32(1, irq_mask);
    irq_mask = 0;
    TEST_ASSERT_EQUAL_UINT32(993, r.timestamp_us);
    TEST_ASSERT_EQUAL_UINT32(7, r.jitter_us);
    app_poll();
    htim5.CNT += 993;
    app_tick_begin();
    htim5.CNT += 2;
    app_tick_end();
    TEST_ASSERT_TRUE(app_log_read(2, &r));
    TEST_ASSERT_EQUAL_UINT32(2, r.work_us);
    for (unsigned i = 0; i < STEP_LOG_CAPACITY; ++i) {
        app_poll();
        tick();
    }
    TEST_ASSERT_TRUE(app_log_read(0, &r));
    TEST_ASSERT_EQUAL_UINT32(3, r.tick);
}

/* 检查中断出口发现超期即刻关断，不等待下一拍。 */
static void overrun(void)
{
    boot();
    htim5.CNT = 1000;
    app_tick_begin();
    htim2.SR = TIM_SR_UIF;
    app_tick_end();
    expect_off();
    expect_report(" state=2 fault=4 ");
    tick();
    step_log_record r;
    TEST_ASSERT_TRUE(app_log_read(0, &r));
    TEST_ASSERT_EQUAL_UINT8(FAULT, r.state);
    TEST_ASSERT_EQUAL_UINT8(TICK_OVERRUN, r.fault);
    TEST_ASSERT_FALSE(app_log_read(1, &r));
    TEST_ASSERT_EQUAL_UINT32(0, feeds);
}

/* 引脚回读异常必须先关断，不能再进入本拍采集。 */
static void pin_fault(void)
{
    boot();
    port_a.IDR = RPWM_Pin;
    tick();
    expect_off();
    TEST_ASSERT_EQUAL_UINT32(0, encoder_ticks);
    expect_report(" state=2 fault=2 ");
    TEST_ASSERT_EQUAL_UINT32(0, feeds);
}

/* 更新已挂起时不在临界区补喂，正常处理后方可继续。 */
static void pending_update(void)
{
    boot();
    tick();
    htim2.SR = TIM_SR_UIF;
    app_poll();
    TEST_ASSERT_EQUAL_UINT32(0, feeds);
    htim2.SR = 0;
    tick();
    app_poll();
    TEST_ASSERT_EQUAL_UINT32(1, feeds);
}

/* 中断回读后、主循环刷新前引脚变高，必须拒绝本次刷新。 */
static void fault_before_feed(void)
{
    boot();
    tick();
    port_a.IDR = LPWM_Pin;
    app_poll();
    expect_off();
    TEST_ASSERT_EQUAL_UINT32(0, feeds);
    port_a.IDR = 0;
    tick();
    app_poll();
    TEST_ASSERT_EQUAL_UINT32(0, feeds);
}

/* 看门狗复位保留原始标志，进入可读故障，避免自动重复启动。 */
static void watchdog_reset(void)
{
    rcc.CSR = RCC_CSR_IWDGRSTF | 0x04000000u;
    boot();
    TEST_ASSERT_FALSE(timer_running);
    TEST_ASSERT_EQUAL_UINT32(0, starts);
    expect_off();
    expect_report(" reset=0x24000000 state=2 fault=5 ");
    TEST_ASSERT_EQUAL_UINT32(0, feeds);
}

/* 配置硬件启动看门狗时拒绝软件启动，不写选项字节。 */
static void wrong_option(void)
{
    flash.OPTCR = 0;
    boot();
    TEST_ASSERT_FALSE(timer_running);
    TEST_ASSERT_EQUAL_UINT32(0, starts);
    expect_off();
    expect_report(" state=2 fault=7 ");
}

/* 初始化失败不得进入正常调度。 */
static void failed_init(void)
{
    init_error = true;
    boot();
    TEST_ASSERT_EQUAL_UINT32(1, starts);
    TEST_ASSERT_FALSE(timer_running);
    expect_off();
    expect_report(" state=2 fault=7 ");
    TEST_ASSERT_EQUAL_UINT32(0, feeds);
}

/* 刷新报错立即关断，后续健康节拍不可重试。 */
static void failed_feed(void)
{
    feed_error = true;
    boot();
    tick();
    app_poll();
    expect_off();
    feed_error = false;
    tick();
    app_poll();
    TEST_ASSERT_EQUAL_UINT32(1, feeds);
}

/* 每次 CTest 独立进程模拟一次上电，不增加测试专用的固件复位入口。 */
int main(int argc, char **argv)
{
    if (argc != 2) {
        return 1;
    }
    UNITY_BEGIN();
#define SCENARIO(name) if (!strcmp(argv[1], #name)) { RUN_TEST(name); return UNITY_END(); }
    SCENARIO(log_window)
    SCENARIO(healthy)
    SCENARIO(uart_busy)
    SCENARIO(protocol_commands)
    SCENARIO(app_jog_gate)
    SCENARIO(stalled_main)
    SCENARIO(stalled_timer)
    SCENARIO(stalled_systick)
    SCENARIO(stalled_clock)
    SCENARIO(overrun)
    SCENARIO(pin_fault)
    SCENARIO(pending_update)
    SCENARIO(fault_before_feed)
    SCENARIO(watchdog_reset)
    SCENARIO(wrong_option)
    SCENARIO(failed_init)
    SCENARIO(failed_feed)
    return 1;
}
