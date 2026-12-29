#include "main.h"
#include "diagnostic.h"
#include "unity.h"
#include <string.h>

TIM_HandleTypeDef htim2 = {.PSC = 99, .ARR = 999, .CR2 = TIM_TRGO_UPDATE}, htim5;
EXTI_TypeDef fake_exti = {.IMR = HX1_DT_Pin | HX2_DT_Pin};
uint32_t irq_mask;
static DMA_HandleTypeDef dma;
ADC_HandleTypeDef hadc1 = {
    .Init = {.NbrOfConversion = 2, .ExternalTrigConv = ADC_EXTERNALTRIGCONV_T2_CC2,
             .ExternalTrigConvEdge = ADC_EXTERNALTRIGCONVEDGE_RISING},
    .DMA_Handle = &dma
};
static volatile uint16_t *scan;
static bool dma_fail;
typedef struct {
    uint32_t bits, clocks, high_us;
    bool ready, stuck, high;
} device;
static device a, b;
static bool interrupt_frame;

/* 模拟第七个下降沿之后发生故障中断。 */
void restore_interrupts(uint32_t mask)
{
    irq_mask = mask;
    if (!mask && interrupt_frame && a.clocks == 7) {
        interrupt_frame = false;
        sensors_inhibit();
    }
}

void setUp(void) {}
void tearDown(void) { TEST_ASSERT_EQUAL_UINT32(0, irq_mask); }

/* 仅挂接真实采集缓冲区，数据由各测试按半区写入。 */
int HAL_ADC_Start_DMA(ADC_HandleTypeDef *handle, uint32_t *buf, uint32_t size)
{
    TEST_ASSERT_EQUAL_PTR(&hadc1, handle);
    TEST_ASSERT_EQUAL_UINT32(4, size);
    TEST_ASSERT_EQUAL_UINT32(0, (uintptr_t)buf & 3u);
    if (dma_fail) {
        return 1;
    }
    scan = (volatile uint16_t *)buf;
    return HAL_OK;
}

/* 模拟 24 位高位在先，第 25 个时钟后释放 DT。 */
int HAL_GPIO_ReadPin(int port, uint16_t pin)
{
    TEST_ASSERT_EQUAL_INT(GPIOB, port);
    TEST_ASSERT_TRUE(pin == HX1_DT_Pin || pin == HX2_DT_Pin);
    device *d = pin == HX1_DT_Pin ? &a : &b;
    if (!d->ready || d->clocks >= 25) {
        return !d->stuck;
    }
    return d->clocks ? (int)((d->bits >> (24u - d->clocks)) & 1u) : 0;
}

/* 检查时钟的中断保护，模拟高电平耗时（µs）及数据位引起的挂起位。 */
void HAL_GPIO_WritePin(int port, uint16_t pin, int value)
{
    TEST_ASSERT_EQUAL_INT(GPIOB, port);
    TEST_ASSERT_TRUE(pin == HX1_SCK_Pin || pin == HX2_SCK_Pin);
    device *d = pin == HX1_SCK_Pin ? &a : &b;
    uint16_t dt = d == &a ? HX1_DT_Pin : HX2_DT_Pin;
    TEST_ASSERT_EQUAL_UINT32(1, irq_mask);
    TEST_ASSERT_EQUAL_UINT32(0, EXTI->IMR & dt);
    TEST_ASSERT_TRUE(d->high != (value == GPIO_PIN_SET));
    d->high = value == GPIO_PIN_SET;
    if (d->high) {
        d->clocks++;
        EXTI->PR |= dt;
    } else {
        htim5.CNT += d->high_us;
    }
}

/* 将指定通道置为就绪，并触发一次下降沿。 */
static void ready(device *d, uint32_t bits)
{
    *d = (device){.ready = true, .bits = bits, .high_us = 1};
    uint16_t dt = d == &a ? HX1_DT_Pin : HX2_DT_Pin;
    TEST_ASSERT_TRUE(EXTI->IMR & dt);
    HAL_GPIO_EXTI_Callback(dt);
}

/* 一次冷启动覆盖配置拒绝、独立读帧、时钟越界、断流与恢复。 */
static void test_dual_hx711(void)
{
    HAL_GPIO_EXTI_Callback(HX1_DT_Pin);
    htim2.CR2 = 0;
    TEST_ASSERT_FALSE(sensors_start());
    htim2.CR2 = TIM_TRGO_UPDATE;
    hadc1.Init.NbrOfConversion = 1;
    TEST_ASSERT_FALSE(sensors_start());
    hadc1.Init.NbrOfConversion = 2;
    hadc1.Init.ExternalTrigConv = 6u;
    TEST_ASSERT_FALSE(sensors_start());
    hadc1.Init.ExternalTrigConv = ADC_EXTERNALTRIGCONV_T2_CC2;
    hadc1.Init.ExternalTrigConvEdge = 0;
    TEST_ASSERT_FALSE(sensors_start());
    hadc1.Init.ExternalTrigConvEdge = ADC_EXTERNALTRIGCONVEDGE_RISING;
    htim2.CCER = TIM_CCER_CC2E;
    TEST_ASSERT_FALSE(sensors_start());
    htim2.CCER = 0;
    dma_fail = true;
    TEST_ASSERT_FALSE(sensors_start());
    dma_fail = false;
    const uint32_t start = UINT32_MAX - 8u;
    htim5.CNT = start;
    TEST_ASSERT_TRUE(sensors_start());
    TEST_ASSERT_EQUAL_UINT32(ADC_SAMPLE_PHASE_US, htim2.CCR2);
    TEST_ASSERT_TRUE(htim2.CCER & TIM_CCER_CC2E);
    TEST_ASSERT_NOT_NULL(scan);
    sensors_poll();
    TEST_ASSERT_FALSE(sensors_latest().e5.value.valid);
    ready(&a, 0x800000);
    TEST_ASSERT_EQUAL_UINT32(HX2_DT_Pin, EXTI->IMR);
    htim5.CNT++;
    HAL_GPIO_EXTI_Callback(HX1_DT_Pin);
    ready(&b, 0x7fffff);
    sensors_poll();
    sensor_snapshot s = sensors_latest();
    TEST_ASSERT_TRUE(s.e5.value.valid && s.e6.value.valid);
    TEST_ASSERT_EQUAL_UINT32(start, s.e5.value.timestamp_us);
    TEST_ASSERT_EQUAL_UINT32(start + 1u, s.e6.value.timestamp_us);
    TEST_ASSERT_EQUAL_INT32(-8388608, s.e5.value.raw);
    TEST_ASSERT_EQUAL_INT32(8388607, s.e6.value.raw);
    TEST_ASSERT_EQUAL_UINT32(25, a.clocks);
    TEST_ASSERT_EQUAL_UINT32(25, b.clocks);
    TEST_ASSERT_EQUAL_UINT32(0, EXTI->PR);
    TEST_ASSERT_EQUAL_UINT32(HX1_DT_Pin | HX2_DT_Pin, EXTI->IMR);

    /* 诊断串口可能在外层临界区调用快照，不能被内部复制意外开中断。 */
    irq_mask = 1;
    (void)sensors_latest();
    TEST_ASSERT_EQUAL_UINT32(1, irq_mask);
    irq_mask = 0;

    htim5.CNT = start + 12500u;
    ready(&a, 0xffffff);
    EXTI->PR = HX2_DT_Pin;
    sensors_poll();
    TEST_ASSERT_EQUAL_UINT32(HX2_DT_Pin, EXTI->PR);
    EXTI->PR = 0;
    TEST_ASSERT_EQUAL_INT32(-1, sensors_latest().e5.value.raw);
    TEST_ASSERT_EQUAL_UINT32(12500, sensors_latest().e5.interval_us);
    htim5.CNT = start + 100001u;
    ready(&b, 123);
    ready(&a, 12);
    a.stuck = true;
    sensors_poll();
    s = sensors_latest();
    TEST_ASSERT_FALSE(s.e5.value.valid);
    TEST_ASSERT_TRUE(s.e6.value.valid);
    TEST_ASSERT_EQUAL_UINT32(100000, s.e6.interval_us);
    TEST_ASSERT_EQUAL_INT32(123, s.e6.value.raw);
    ready(&a, 1);
    a.high_us = 50;
    sensors_poll();
    s = sensors_latest();
    TEST_ASSERT_EQUAL_UINT32(50, s.e5.max_high_us);
    TEST_ASSERT_EQUAL_UINT32(2, s.e5.errors);
    TEST_ASSERT_EQUAL_UINT32(2, s.e5.value.sequence);
    htim5.CNT += FORCE_MAX_AGE_US + 1u;
    sensors_poll();
    sensors_poll();
    s = sensors_latest();
    TEST_ASSERT_FALSE(s.e6.value.valid);
    TEST_ASSERT_EQUAL_UINT32(1, s.e6.timeouts);
    ready(&b, 321);
    sensors_poll();
    s = sensors_latest();
    TEST_ASSERT_TRUE(s.e6.value.valid);
    TEST_ASSERT_EQUAL_UINT32(3, s.e6.value.sequence);
    TEST_ASSERT_EQUAL_UINT32(0, s.e6.interval_us);
    TEST_ASSERT_FALSE(s.e5.value.valid);
}

/* 中断在帧中途撤销许可，不能补齐剩余时钟或开始另一通道。 */
static void test_inhibit(void)
{
    TEST_ASSERT_TRUE(sensors_start());
    ready(&a, 123);
    ready(&b, 456);
    interrupt_frame = true;
    sensors_poll();
    sensors_poll();
    TEST_ASSERT_FALSE(interrupt_frame);
    TEST_ASSERT_FALSE(a.high || b.high);
    TEST_ASSERT_EQUAL_UINT32(7, a.clocks);
    TEST_ASSERT_EQUAL_UINT32(0, b.clocks);
    TEST_ASSERT_EQUAL_UINT32(0, sensors_latest().e5.value.sequence);
    TEST_ASSERT_FALSE(sensors_latest().e5.value.valid);
}

/* 交替交接两半区，模拟跨回绕的采样时间（µs）、过期与漏拍。 */
static void test_adc_pairs(void)
{
    TEST_ASSERT_TRUE(sensors_start());
    TEST_ASSERT_NOT_NULL(scan);
    TEST_ASSERT_FALSE(sensors_latest().adc.valid);
    /* 首次比较发生在第一次更新中断之前，DMA 在比较后 14 µs 到达。 */
    const uint32_t start = UINT32_MAX - 4u;
    htim2.CNT = ADC_SAMPLE_PHASE_US + 14u;
    htim5.CNT = start + htim2.CNT;
    dma.remaining = 2;
    scan[0] = 0;
    scan[1] = 4095;
    ADC_HandleTypeDef other = {0};
    HAL_ADC_ConvHalfCpltCallback(&other);
    HAL_ADC_ErrorCallback(&other);
    TEST_ASSERT_FALSE(sensors_latest().adc.valid);
    HAL_ADC_ConvHalfCpltCallback(&hadc1);
    TEST_ASSERT_FALSE(sensors_latest().adc.valid);
    htim2.CNT = 5u;
    sensors_tick(htim5.CNT = start + TICK_US + htim2.CNT);
    current_pair c = sensors_latest().adc;
    TEST_ASSERT_TRUE(c.valid);
    TEST_ASSERT_EQUAL_UINT32(UINT32_MAX - 4u + ADC_SAMPLE_PHASE_US, c.timestamp_us);
    TEST_ASSERT_EQUAL_UINT16(0, c.right);
    TEST_ASSERT_EQUAL_UINT16(4095, c.left);
    dma.remaining = 4;
    scan[2] = 3456;
    scan[3] = 1234;
    htim2.CNT = ADC_SAMPLE_PHASE_US + 17u;
    htim5.CNT = start + TICK_US + htim2.CNT;
    HAL_ADC_ConvCpltCallback(&hadc1);
    TEST_ASSERT_EQUAL_UINT32(1, sensors_latest().adc.sequence);
    htim2.CNT = 0;
    sensors_tick(htim5.CNT = start + 2u * TICK_US);
    c = sensors_latest().adc;
    TEST_ASSERT_EQUAL_UINT32(start + TICK_US + ADC_SAMPLE_PHASE_US, c.timestamp_us);
    TEST_ASSERT_TRUE(c.valid);
    TEST_ASSERT_EQUAL_UINT32(2, c.sequence);
    TEST_ASSERT_EQUAL_UINT16(3456, c.right);
    TEST_ASSERT_EQUAL_UINT16(1234, c.left);
    htim5.CNT = c.timestamp_us + ADC_MAX_AGE_US;
    TEST_ASSERT_TRUE(sensors_latest().adc.valid);
    htim5.CNT++;
    TEST_ASSERT_FALSE(sensors_latest().adc.valid);
    HAL_ADC_ConvCpltCallback(&hadc1);
    TEST_ASSERT_EQUAL_UINT32(1, sensors_latest().adc.errors);
    TEST_ASSERT_EQUAL_UINT32(2, sensors_latest().adc.sequence);
}

/* 进程隔离模拟各类不可恢复错误，确保同一拍后续正确回调也无法解除锁存。 */
static const char *fault;
static void test_adc_fault(void)
{
    a = (device){.ready = true, .bits = 7, .high_us = 1};
    TEST_ASSERT_TRUE(sensors_start());
    sensors_poll();
    TEST_ASSERT_EQUAL_INT32(7, sensors_latest().e5.value.raw);
    htim2.CNT = ADC_SAMPLE_PHASE_US + 14u;
    htim5.CNT = htim2.CNT;
    dma.remaining = 2;
    if (!strcmp(fault, "dma")) {
        HAL_ADC_ErrorCallback(&hadc1);
    } else if (!strcmp(fault, "ndtr")) {
        dma.remaining = 1;
    } else if (!strcmp(fault, "half")) {
        dma.remaining = 4;
        HAL_ADC_ConvCpltCallback(&hadc1);
    } else if (!strcmp(fault, "pending")) {
        htim2.SR = TIM_SR_UIF;
    } else if (!strcmp(fault, "late")) {
        sensors_tick(htim5.CNT = TICK_US);
    } else if (!strcmp(fault, "early")) {
        htim2.CNT = ADC_SAMPLE_PHASE_US - 1u;
    } else if (!strcmp(fault, "drift")) {
        htim2.CCR2++;
    } else if (!strcmp(fault, "range")) {
        scan[1] = 4096;
    } else {
        TEST_FAIL_MESSAGE("unknown fault");
    }
    HAL_ADC_ConvHalfCpltCallback(&hadc1);
    htim2.SR = 0;
    htim2.CCR2 = ADC_SAMPLE_PHASE_US;
    htim2.CNT = ADC_SAMPLE_PHASE_US + 14u;
    dma.remaining = 2;
    scan[1] = 1;
    HAL_ADC_ConvHalfCpltCallback(&hadc1);
    sensors_tick(htim5.CNT += TICK_US);
    current_pair c = sensors_latest().adc;
    TEST_ASSERT_FALSE(c.valid);
    TEST_ASSERT_EQUAL_UINT32(1, c.errors);
    TEST_ASSERT_EQUAL_UINT32(0, c.sequence);
}

/* 最大字段长度、标称毫伏换算和 115200 8N1 的字节预算。 */
static void test_report(void)
{
    force_channel h = {{-8388608, UINT32_MAX, UINT32_MAX, true},
                       UINT32_MAX, UINT32_MAX, UINT32_MAX, UINT32_MAX};
    sensor_snapshot s = {h, h, {4095, 2048, UINT32_MAX, UINT32_MAX, UINT32_MAX, false}};
    char line[SENSOR_CAPACITY];
    size_t n = sensor_report(line, &s);
    TEST_ASSERT_TRUE(n > 0 && n < sizeof line);
    TEST_ASSERT_EQUAL_UINT32(n, strlen(line));
    TEST_ASSERT_NOT_NULL(strstr(line, "e5=-8388608 "));
    TEST_ASSERT_NOT_NULL(strstr(line, " r_nom_mv=3300 l_nom_mv=1650 adc_ok=0 adc_err=4294967295\r\n"));
    TEST_ASSERT_TRUE((DIAG_CAPACITY + ENCODER_CAPACITY + SENSOR_CAPACITY) * 1000u
                     < 11520u * DIAG_PERIOD_MS);
}

/* 默认模拟一次上电，故障注入分别由 CTest 启动独立进程。 */
int main(int argc, char **argv)
{
    UNITY_BEGIN();
    if (argc == 2 && !strcmp(argv[1], "inhibit")) {
        RUN_TEST(test_inhibit);
    } else if (argc == 2 && !strcmp(argv[1], "pairs")) {
        RUN_TEST(test_adc_pairs);
    } else if (argc == 2) {
        fault = argv[1];
        RUN_TEST(test_adc_fault);
    } else {
        RUN_TEST(test_dual_hx711);
        RUN_TEST(test_report);
    }
    return UNITY_END();
}
