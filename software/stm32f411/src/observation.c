#include "observation.h"
#include <math.h>

#define TURN_RAD 6.2831853071795864769f

/* 取最近的带符号计数差。半圈时方向不唯一，返回假且不修改结果。 */
static bool wrapped_delta(int32_t diff, int32_t modulus, int32_t *result)
{
    const int32_t half = modulus / 2;
    if (diff == half || diff == -half) {
        return false;
    }
    if (diff > half) {
        diff -= modulus;
    } else if (diff < -half) {
        diff += modulus;
    }
    *result = diff;
    return true;
}

/* TIM3 两拍原码按模 65536 作差，超过每拍计数上限返回假。 */
bool hall_delta(uint16_t previous, uint16_t current, uint16_t limit, int32_t *counts)
{
    int32_t delta;
    if (limit == 0u || limit >= 32768u ||
        !wrapped_delta((int32_t)current - previous, 65536, &delta) ||
        delta > (int32_t)limit || delta < -(int32_t)limit) {
        return false;
    }
    *counts = delta;
    return true;
}

/* TIM3 两拍之间的输出轴角增量（rad）。限值按每拍计数传入，异常返回假。 */
bool hall_step(uint16_t previous, uint16_t current, uint16_t limit, float *delta_rad)
{
    int32_t delta;
    if (!hall_delta(previous, current, limit, &delta)) {
        return false;
    }
    *delta_rad = (float)delta * HALL_RAD_PER_COUNT;
    return true;
}

/* AS5600 的 MD、ML、MH 分别为 1、0、0 时返回真。 */
bool as_magnet_ok(uint8_t status)
{
    return (status & 0x38u) == 0x20u;
}

/* AS5600 相对机械零位的关节角（rad），方向为 ±1。磁场或原码异常返回假。 */
bool joint_angle(uint16_t zero, int direction, uint8_t status, uint16_t raw, float *rad)
{
    int32_t delta;
    if (!as_magnet_ok(status) || raw >= 4096u || zero >= 4096u ||
        (direction != 1 && direction != -1) ||
        !wrapped_delta((int32_t)raw - zero, 4096, &delta)) {
        return false;
    }
    *rad = (float)(direction * delta) * (TURN_RAD / 4096.0f);
    return true;
}

/* 单路 A128 模拟读出，输入为就绪时刻（µs）、24 位原码和整帧时钟数。 */
void hx711_read(sample *channel, uint32_t ready_us, uint32_t bits, unsigned pulses)
{
    channel->valid = pulses == 25u && bits <= 0xffffffu;
    if (channel->valid) {
        channel->raw = (int32_t)(bits ^ 0x800000u) - 0x800000;
        channel->timestamp_us = ready_us;
        channel->sequence++;
    }
}

/* 样本必须有效且未超龄。调用方在一个 32 位计数周期内检查，单位为 µs。 */
bool sample_fresh(const sample *s, uint32_t now_us, uint32_t max_age_us)
{
    return s->valid && max_age_us != 0u && now_us - s->timestamp_us <= max_age_us;
}

/* 以实测参考电压（V）换算单个 12 位 ADC 码，非法输入返回假，不估算安培数。 */
bool adc_volts(uint16_t code, float vref, float *volts)
{
    if (code > 4095u || !isfinite(vref) || vref <= 0.0f || vref > 3.6f) {
        return false;
    }
    *volts = (float)code * (vref / 4095.0f);
    return true;
}
