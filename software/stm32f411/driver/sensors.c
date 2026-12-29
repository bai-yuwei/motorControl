#include "sensors.h"
#include "main.h"
#include "timebase.h"

extern ADC_HandleTypeDef hadc1;


typedef struct {
    uint16_t dt, sck;
    volatile uint32_t ready_us;
    volatile bool pending;
    uint32_t last_activity_us;
    bool timed_out;
    force_channel channel;
} hx711;

static hx711 e5 = {.dt = HX1_DT_Pin, .sck = HX1_SCK_Pin};
static hx711 e6 = {.dt = HX2_DT_Pin, .sck = HX2_SCK_Pin};
static volatile bool enabled;
static volatile uint32_t trigger_seq;
static volatile current_pair adc, tick_pair;
static __ALIGNED(4) volatile uint16_t scan[4];

/* 由故障路径撤销采集许可，禁止新的就绪事件。 */
void sensors_inhibit(void)
{
    enabled = false;
}

/* 由下降沿中断锁存本路时间（µs）。读帧前屏蔽本线，另一通道仍可独立就绪。 */
void HAL_GPIO_EXTI_Callback(uint16_t pin)
{
    if (!enabled || (pin != e5.dt && pin != e6.dt)) {
        return;
    }
    hx711 *h = pin == e5.dt ? &e5 : &e6;
    if (!h->pending) {
        EXTI->IMR &= ~(uint32_t)pin;
        h->ready_us = TIM5->CNT;
        h->pending = true;
    }
}

/* 100 MHz 下 32 个 NOP 至少留出 0.32 µs。禁止用依赖中断的延时。 */
static inline void settle(void)
{
#pragma GCC unroll 32
    for (unsigned i = 0; i < 32; ++i) {
        __NOP();
    }
}

/* 每个时钟只在高电平期间屏蔽抢占。返回读出的位，记录高电平耗时上界（µs）。 */
static uint32_t pulse(const hx711 *h, uint32_t *peak_us)
{
    uint32_t mask = __get_PRIMASK();
    __disable_irq();
    /* 在拉高前的同一临界区复核，防止从故障中断返回后再发一个时钟。 */
    if (!enabled) {
        __set_PRIMASK(mask);
        return 0;
    }
    uint32_t start = TIM5->CNT;
    HAL_GPIO_WritePin(GPIOB, h->sck, GPIO_PIN_SET);
    settle();
    uint32_t bit = HAL_GPIO_ReadPin(GPIOB, h->dt) == GPIO_PIN_SET;
    HAL_GPIO_WritePin(GPIOB, h->sck, GPIO_PIN_RESET);
    uint32_t elapsed = TIM5->CNT - start;
    __set_PRIMASK(mask);
    settle();
    if (elapsed > *peak_us) {
        *peak_us = elapsed;
    }
    return bit;
}

/* 主循环每次最多读本路一帧。DT 释放失败、超时或过长高电平均不推进样本序号。 */
static void service_force(hx711 *h)
{
    force_channel *c = &h->channel;
    if (!h->pending) {
        if (!h->timed_out && TIM5->CNT - h->last_activity_us > FORCE_MAX_AGE_US) {
            c->value.valid = false;
            c->timeouts++;
            h->timed_out = true;
        }
        return;
    }

    const uint32_t ready = h->ready_us;
    uint32_t bits = 0, peak = 0;
    bool ok = HAL_GPIO_ReadPin(GPIOB, h->dt) == GPIO_PIN_RESET;
    if (ok) {
        for (unsigned i = 0; i < 24 && enabled; ++i) {
            bits = (bits << 1) | pulse(h, &peak);
        }
        (void)pulse(h, &peak);
        if (!enabled) {
            return;
        }
        ok = HAL_GPIO_ReadPin(GPIOB, h->dt) == GPIO_PIN_SET &&
             peak < 50u && TIM5->CNT - ready <= FORCE_MAX_AGE_US;
    }
    if (peak > c->max_high_us) {
        c->max_high_us = peak;
    }
    if (ok) {
        c->interval_us = c->value.valid ? ready - c->value.timestamp_us : 0;
        hx711_read(&c->value, ready, bits, 25);
    } else {
        c->value.valid = false;
        c->errors++;
    }
    h->last_activity_us = ready;
    h->timed_out = false;
    /* 数据位也会置 EXTI 挂起位。清除本路后再开放，避免清掉另一路的就绪边沿。 */
    uint32_t mask = __get_PRIMASK();
    __disable_irq();
    __HAL_GPIO_EXTI_CLEAR_IT(h->dt);
    h->pending = false;
    EXTI->IMR |= h->dt;
    __set_PRIMASK(mask);
}

/* 更新中断按入口时间（µs）锁存上一周期的完整扫描，返回同一对原码给日志。 */
current_pair sensors_tick(uint32_t now_us)
{
    if (!adc.errors && adc.sequence != trigger_seq) {
        HAL_ADC_ErrorCallback(&hadc1);
    }
    if (adc.valid && now_us - adc.timestamp_us > ADC_MAX_AGE_US) {
        adc.valid = false;
    }
    tick_pair = adc;
    trigger_seq++;
    return tick_pair;
}

/* ADC 故障锁存至复位，避免丢通道后继续把错位数据当作电流。 */
void HAL_ADC_ErrorCallback(ADC_HandleTypeDef *handle)
{
    if (handle == &hadc1) {
        adc.valid = false;
        adc.errors++;
    }
}

/* DMA 每半区正好一对 R_IS、L_IS。只读取当前不归 DMA 的半区。 */
static void scan_complete(ADC_HandleTypeDef *handle, unsigned offset)
{
    if (!enabled || handle != &hadc1 || adc.errors) {
        return;
    }
    uint32_t mask = __get_PRIMASK();
    __disable_irq();
    const uint32_t phase = TIM2->CNT;
    const uint32_t now = TIM5->CNT;
    uint32_t seq = trigger_seq;
    uint32_t remaining = __HAL_DMA_GET_COUNTER(handle->DMA_Handle);
    uint16_t right = scan[offset], left = scan[offset + 1];
    __DMB();
    if (seq != adc.sequence + 1u || offset != 2u * ((seq - 1u) & 1u) ||
        remaining != offset + 2u || remaining != __HAL_DMA_GET_COUNTER(handle->DMA_Handle) ||
        (TIM2->SR & TIM_SR_UIF) || phase < ADC_SAMPLE_PHASE_US || phase >= TICK_US ||
        TIM2->CCR2 != ADC_SAMPLE_PHASE_US ||
        right > 4095u || left > 4095u) {
        HAL_ADC_ErrorCallback(handle);
    } else {
        adc.right = right;
        adc.left = left;
        /* 两个计数器同为 1 MHz。回推扫描触发时刻，消除中断入口和 DMA 延迟。 */
        adc.timestamp_us = now - (phase - ADC_SAMPLE_PHASE_US);
        adc.sequence = seq;
        adc.valid = true;
    }
    __set_PRIMASK(mask);
}

/* ADC1 半传输完成，低半区已交还给处理器。 */
void HAL_ADC_ConvHalfCpltCallback(ADC_HandleTypeDef *handle)
{
    scan_complete(handle, 0);
}

/* ADC1 传输完成，循环模式返回低半区。 */
void HAL_ADC_ConvCpltCallback(ADC_HandleTypeDef *handle)
{
    scan_complete(handle, 2);
}

/* 在 TIM5 启动后、TIM2 启动前挂接 ADC DMA。首次已低的 DT 以观察时刻计时。 */
bool sensors_start(void)
{
    if (!hadc1.DMA_Handle || hadc1.Init.NbrOfConversion != 2 ||
        hadc1.Init.ExternalTrigConv != ADC_EXTERNALTRIGCONV_T2_CC2 ||
        (TIM2->CR2 & TIM_CR2_MMS) != TIM_TRGO_UPDATE ||
        hadc1.Init.ExternalTrigConvEdge != ADC_EXTERNALTRIGCONVEDGE_RISING ||
        TIM2->PSC != 99u || TIM2->ARR != TICK_US - 1u || (TIM2->CR1 & TIM_CR1_CEN) ||
        (TIM2->CCER & TIM_CCER_CC2E) ||
        (TIM2->CCMR1 & (TIM_CCMR1_CC2S | TIM_CCMR1_OC2M | TIM_CCMR1_OC2PE))) {
        return false;
    }
    /* CH2 冻结模式，只用内部比较事件，不映射 GPIO。首轮计数先比较，后更新。 */
    TIM2->CCR2 = ADC_SAMPLE_PHASE_US;
    if (TIM2->CCR2 != ADC_SAMPLE_PHASE_US ||
        HAL_ADC_Start_DMA(&hadc1, (uint32_t *)scan, 4) != HAL_OK) {
        return false;
    }
    trigger_seq = 1u;
    TIM2->CCER |= TIM_CCER_CC2E;
    uint32_t mask = __get_PRIMASK();
    __disable_irq();
    e5.last_activity_us = e6.last_activity_us = TIM5->CNT;
    enabled = true;
    if (HAL_GPIO_ReadPin(GPIOB, e5.dt) == GPIO_PIN_RESET) {
        HAL_GPIO_EXTI_Callback(e5.dt);
    }
    if (HAL_GPIO_ReadPin(GPIOB, e6.dt) == GPIO_PIN_RESET) {
        HAL_GPIO_EXTI_Callback(e6.dt);
    }
    __set_PRIMASK(mask);
    return true;
}

/* 只在主循环处理就绪数据，不等待任一路的下次转换。 */
void sensors_poll(void)
{
    if (enabled) {
        service_force(&e5);
    }
    if (enabled) {
        service_force(&e6);
    }
}

/* 主循环在短临界区取完整原码快照，时间戳均为 TIM5 微秒数。 */
sensor_snapshot sensors_latest(void)
{
    /* 快照可能与 DMA/EXTI 回调并发更新，保存外层 PRIMASK 以支持嵌套调用。 */
    const uint32_t mask = __get_PRIMASK();
    __disable_irq();
    sensor_snapshot s = {e5.channel, e6.channel, tick_pair};
    __set_PRIMASK(mask);
    if (!enabled) {
        s.e5.value.valid = s.e6.value.valid = s.adc.valid = false;
        return s;
    }
    /* 两个节拍之间也可能越过年龄上限，按快照时刻复核。 */
    const uint32_t now = TIM5->CNT;
    s.e5.value.valid = sample_fresh(&s.e5.value, now, FORCE_MAX_AGE_US);
    s.e6.value.valid = sample_fresh(&s.e6.value, now, FORCE_MAX_AGE_US);
    s.adc.errors = adc.errors;
    if (s.adc.errors || now - s.adc.timestamp_us > ADC_MAX_AGE_US) {
        s.adc.valid = false;
    }
    return s;
}
