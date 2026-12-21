#ifndef TIM1_PRELOAD_H
#define TIM1_PRELOAD_H

#include <stdbool.h>
#include <stdint.h>

/* 100 MHz，边沿对齐 20 kHz。仅允许内部计数，不控制引脚复用或输出使能。 */
#define TIM1_PERIOD_COUNTS 5000u

/* 调用者串行访问，首次使用清零。right/left 为预装载计数，不代表活动值。 */
typedef struct {
    uint32_t zero_seq, zero_ack;
    uint16_t right, left;
    bool running;
} tim1_preload;

bool tim1_preload_start(tim1_preload *p, uint32_t seq);
bool tim1_preload_poll(tim1_preload *p);
bool tim1_preload_zero(tim1_preload *p, uint32_t seq);
void tim1_preload_stop(tim1_preload *p);

/* 仅供离线互锁验证。禁能镜像不链接非零提交入口。 */
bool tim1_preload_stage(tim1_preload *p, uint32_t seq, uint16_t right, uint16_t left);

#endif
