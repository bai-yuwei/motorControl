#include "diagnostic.h"
#include <string.h>

/* 锁存首次故障及微秒时间，复位前不清除。调用者串行化写入。 */
void diag_fail(volatile diagnostic *d, diag_fault cause, uint32_t now_us)
{
    if (d->state != FAULT) {
        d->first_fault = cause;
        d->fault_us = now_us;
        d->state = FAULT;
    }
}

/* 零初始化实例完成时基和输出自检后进入禁能待机。时间单位为 µs。 */
void diag_start(volatile diagnostic *d, bool ready, uint32_t now_us)
{
    if (!ready) {
        diag_fail(d, INIT_FAILED, now_us);
    } else if (d->state == SELF_TEST) {
        d->last_us = now_us;
        d->state = STANDBY;
    }
}

/* 只接受显式人工确认的单次复归。先回到自检态，禁止直接跳过重新自检。 */
bool diag_recovery_request(volatile diagnostic *d, uint32_t now_us,
                           bool outputs_low, bool self_test_ok)
{
    if (!d || d->state != FAULT || !outputs_low || !self_test_ok) {
        return false;
    }
    d->last_us = now_us;
    d->state = SELF_TEST;
    return true;
}

/* 记录本拍入口时间（µs）及输出回读。第 0 拍起每四拍调度一次空外环。 */
void diag_tick(volatile diagnostic *d, uint32_t now_us, bool outputs_low)
{
    const uint32_t dt = now_us - d->last_us;
    const uint32_t jitter = dt > TICK_US ? dt - TICK_US : TICK_US - dt;
    if (!outputs_low) {
        diag_fail(d, OUTPUT_HIGH, now_us);
    }
    if (jitter > d->max_jitter_us) {
        d->max_jitter_us = jitter;
    }
    if (dt >= 2u * TICK_US) {
        d->gaps++;
        diag_fail(d, TICK_LOST, now_us);
    }
    d->last_us = now_us;
    if (d->ticks % 4u == 0u) {
        d->outer_ticks++;
    }
    d->ticks++;
}

/* 更新处理时间上界（µs），处理结束前下一拍已挂起也算超期。 */
void diag_finish(volatile diagnostic *d, uint32_t end_us, bool pending)
{
    const uint32_t elapsed = end_us - d->last_us;
    if (elapsed > d->max_work_us) {
        d->max_work_us = elapsed;
    }
    if (pending || elapsed >= TICK_US) {
        d->overruns++;
        diag_fail(d, TICK_OVERRUN, end_us);
    }
}

/* 主循环独立检查 TIM2 停摆，时间取自同一自由运行计数器（µs）。 */
void diag_check_liveness(volatile diagnostic *d, uint32_t now_us)
{
    if (d->state == STANDBY && now_us - d->last_us >= 2u * TICK_US) {
        diag_fail(d, TICK_LOST, now_us);
    }
}

/* 向固定缓冲区追加十进制值或八位复位标志，返回写入字节数。 */
static size_t number(char *out, uint32_t value, unsigned base)
{
    char digits[10];
    size_t n = 0;
    do {
        digits[n++] = "0123456789abcdef"[value % base];
        value /= base;
    } while (value || (base == 16u && n < 8u));
    for (size_t i = 0; i < n; ++i) {
        out[i] = digits[n - i - 1];
    }
    return n;
}

/* 将一致快照格式化为一行只读日志，时间单位 µs。返回字节数，空间不足返回零。 */
size_t diag_report(char line[DIAG_CAPACITY], const diagnostic *d, const diag_io *io)
{
    const struct { const char *name; uint32_t value; unsigned base; } fields[] = {
        {"fw=" DIAG_VERSION " reset=0x", io->reset_flags, 16},
        {" state=", d->state, 10}, {" fault=", d->first_fault, 10},
        {" fault_us=", d->fault_us, 10}, {" ticks=", d->ticks, 10},
        {" outer=", d->outer_ticks, 10}, {" jitter_us=", d->max_jitter_us, 10},
        {" work_us=", d->max_work_us, 10}, {" gaps=", d->gaps, 10},
        {" overruns=", d->overruns, 10}, {" rx_drop=", io->discarded, 10},
        {" rx_err=", io->errors, 10}
    };
    static const char suffix[] = " motion=disabled\r\n";
    size_t used = 0;
    for (size_t i = 0; i < sizeof fields / sizeof fields[0]; ++i) {
        const size_t n = strlen(fields[i].name);
        if (used + n + 10u + sizeof suffix > DIAG_CAPACITY) {
            return 0;
        }
        memcpy(line + used, fields[i].name, n);
        used += n;
        used += number(line + used, fields[i].value, fields[i].base);
    }
    memcpy(line + used, suffix, sizeof suffix);
    return used + sizeof suffix - 1u;
}

#ifdef F411_ENCODERS
typedef struct { const char *label; int64_t value; } report_field;

/* 将带符号的 32 位原码和无符号计数写入一行，返回含换行的长度，越界返回零。 */
static size_t write_fields(char *line, size_t capacity, const report_field *fields, size_t count)
{
    size_t used = 0;
    for (size_t i = 0; i < count; ++i) {
        const size_t n = strlen(fields[i].label);
        if (used + n + 11u + 3u > capacity) {
            return 0;
        }
        memcpy(line + used, fields[i].label, n);
        used += n;
        int64_t v = fields[i].value;
        if (v < 0) {
            line[used++] = '-';
            v = -v;
        }
        used += number(line + used, (uint32_t)v, 10);
    }
    memcpy(line + used, "\r\n", 3);
    return used + 2u;
}

/* 输出上拍原码和差分。角度与速度的标定由后续实测确定。返回含换行的字节数。 */
size_t encoder_report(char line[ENCODER_CAPACITY], const encoder_snapshot *s)
{
    const hall_snapshot *h = &s->hall;
    const as_snapshot *a = &s->joint;
    const report_field fields[] = {
        {"enc_us=", h->timestamp_us}, {" hall=", h->raw}, {" sum=", h->total},
        {" d1=", h->delta}, {" us1=", h->dt_us},
        {" d8=", h->window_delta}, {" us8=", h->window_us},
        {" hall_ok=", h->valid}, {" rejected=", h->rejected},
        {" as_raw=", a->angle.raw}, {" status=", a->status}, {" as_us=", a->angle.timestamp_us},
        {" seq=", a->angle.sequence}, {" as_ok=", a->angle.valid},
        {" last_err=", a->last_error}, {" errors=", a->errors}, {" streak=", a->consecutive}
    };
    return write_fields(line, ENCODER_CAPACITY, fields, sizeof fields / sizeof fields[0]);
}
#endif

#ifdef F411_SENSORS
/* 两路测力原码和 ADC 对。电压按标称参考换算为 mV，返回含换行的字节数。 */
size_t sensor_report(char line[SENSOR_CAPACITY], const sensor_snapshot *s)
{
    const force_channel *a = &s->e5, *b = &s->e6;
    const current_pair *c = &s->adc;
    const report_field fields[] = {
        {"e5=", a->value.raw}, {" t5=", a->value.timestamp_us}, {" n5=", a->value.sequence},
        {" dt5=", a->interval_us}, {" ok5=", a->value.valid}, {" err5=", a->errors},
        {" to5=", a->timeouts}, {" hi5=", a->max_high_us},
        {" e6=", b->value.raw}, {" t6=", b->value.timestamp_us}, {" n6=", b->value.sequence},
        {" dt6=", b->interval_us}, {" ok6=", b->value.valid}, {" err6=", b->errors},
        {" to6=", b->timeouts}, {" hi6=", b->max_high_us},
        {" adc_us=", c->timestamp_us}, {" adc_n=", c->sequence},
        {" r=", c->right}, {" l=", c->left},
        {" r_nom_mv=", (c->right * ADC_NOMINAL_MV + 2047u) / 4095u},
        {" l_nom_mv=", (c->left * ADC_NOMINAL_MV + 2047u) / 4095u},
        {" adc_ok=", c->valid}, {" adc_err=", c->errors}
    };
    return write_fields(line, SENSOR_CAPACITY, fields, sizeof fields / sizeof fields[0]);
}
#endif
