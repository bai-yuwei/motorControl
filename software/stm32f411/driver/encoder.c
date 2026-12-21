#include "encoder.h"
#include <limits.h>
#include <math.h>

/* 记录 TIM3 本拍原码和时间（µs）。首次只建立基准，超出每拍计数上限则重建窗口。 */
void hall_update(hall_tracker *h, uint16_t raw, uint32_t now_us, uint16_t max_step)
{
    hall_snapshot *s = &h->data;
    uint32_t dt = now_us - s->timestamp_us;
    int32_t delta = 0;
    bool ok = h->initialized && dt != 0u && dt < UINT32_MAX / HALL_WINDOW &&
              hall_delta(s->raw, raw, max_step, &delta);
    s->raw = raw;
    s->timestamp_us = now_us;
    if (!ok || (delta > 0 && s->total > INT32_MAX - delta) ||
        (delta < 0 && s->total < INT32_MIN - delta)) {
        s->rejected += h->initialized;
        h->initialized = true;
        h->index = h->filled = 0;
        s->valid = false;
        s->delta = s->window_delta = 0;
        s->dt_us = s->window_us = 0;
        return;
    }
    s->valid = true;
    s->delta = delta;
    s->total += delta;
    s->dt_us = dt;
    if (h->filled == HALL_WINDOW) {
        s->window_delta -= h->delta[h->index];
        s->window_us -= h->period[h->index];
    } else {
        h->filled++;
    }
    h->delta[h->index] = delta;
    h->period[h->index] = dt;
    h->index = (h->index + 1u) % HALL_WINDOW;
    s->window_delta += delta;
    s->window_us += dt;
}

/* 以计数差和实际时间差（µs）换算减速箱输出轴平均速度（rad/s）。无时间基准返回 NaN。 */
float hall_speed(int32_t delta, uint32_t dt_us)
{
    return dt_us ? (float)delta * (HALL_RAD_PER_COUNT * 1.0e6f) / (float)dt_us : NAN;
}

/* 主循环推进一次 AS5600 读出。只在 AS_DONE 时使用连续的 STATUS、RAW_H、RAW_L。
 * 返回本轮唯一的总线动作。所有时间均为 µs，失败后必须先取消旧传输再重试。 */
as_action as_step(as_reader *r, uint32_t now_us, as_event event, const uint8_t frame[3])
{
    const uint32_t elapsed = now_us - r->start_us;
    as_snapshot *s = &r->data;
    if (s->angle.valid && !sample_fresh(&s->angle, now_us, AS_MAX_AGE_US)) {
        s->angle.valid = false;
    }
    if (!r->pending) {
        if (event == AS_WAIT && s->consecutive < AS_MAX_FAILURES &&
            (!r->started || elapsed >= AS_PERIOD_US)) {
            r->started = r->pending = true;
            r->start_us = now_us;
            return AS_READ;
        }
        return AS_IDLE;
    }
    if (elapsed >= AS_TIMEOUT_US) {
        event = AS_TIMEOUT;
    } else if (event == AS_WAIT) {
        return AS_IDLE;
    }
    r->pending = false;
    s->angle.valid = false;
    if (event == AS_DONE && frame && (frame[1] & 0xf0u) == 0u) {
        s->status = frame[0];
        s->angle.raw = ((uint16_t)frame[1] << 8) | frame[2];
        /* 以开始读的时刻保守计算年龄，不把总线时间扣除。 */
        s->angle.timestamp_us = r->start_us;
        s->angle.sequence++;
        s->angle.valid = as_magnet_ok(s->status);
        s->consecutive = 0;
        return AS_IDLE;
    }
    s->last_error = event == AS_DONE ? AS_BAD_DATA : event;
    s->errors++;
    s->consecutive++;
    return AS_RESET;
}
