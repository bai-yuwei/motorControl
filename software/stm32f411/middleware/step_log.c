#include "step_log.h"

#include <stddef.h>

/* 初始化调用者提供的缓存，旧记录从此不可见。 */
void step_log_init(step_log *log)
{
    if (log) {
        log->count = 0;
        log->next = 0;
        log->dropped = 0;
        log->overflowed = false;
    }
}

/* 复制一拍记录，满时覆盖最早一拍。空指针返回 false。 */
bool step_log_append(step_log *log, const step_log_record *record)
{
    if (!log || !record) {
        return false;
    }
    log->records[log->next] = *record;
    log->next = (uint16_t)((log->next + 1u) % STEP_LOG_CAPACITY);
    if (log->count < STEP_LOG_CAPACITY) {
        log->count++;
    } else {
        log->overflowed = true;
        if (log->dropped != UINT32_MAX) {
            log->dropped++;
        }
    }
    return true;
}

/* 返回缓存内可读拍数。 */
uint16_t step_log_count(const step_log *log)
{
    return log ? log->count : 0u;
}

/* 按从旧到新的索引返回借用指针，越界返回 NULL，调用方须串行化读写。 */
const step_log_record *step_log_at(const step_log *log, uint16_t index)
{
    if (!log || index >= log->count) {
        return NULL;
    }
    uint16_t first = log->count == STEP_LOG_CAPACITY ? log->next : 0u;
    return &log->records[(first + index) % STEP_LOG_CAPACITY];
}

/* 返回自上次清空后是否发生覆盖。 */
bool step_log_overflowed(const step_log *log)
{
    return log && log->overflowed;
}

/* 返回已覆盖拍数，计数饱和后保持最大值。 */
uint32_t step_log_dropped(const step_log *log)
{
    return log ? log->dropped : 0u;
}

/* 清空拍数和覆盖统计，耗时与窗口长度无关。 */
void step_log_clear(step_log *log)
{
    step_log_init(log);
}
