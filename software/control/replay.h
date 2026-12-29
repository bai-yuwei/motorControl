#ifndef CONTROL_REPLAY_H
#define CONTROL_REPLAY_H

#include "control.h"

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef enum {
    CONTROL_REPLAY_OK = 0,
    CONTROL_REPLAY_BAD_ARGUMENT,
    CONTROL_REPLAY_OUTPUT_CAPACITY,
    CONTROL_REPLAY_BAD_TICK,
    CONTROL_REPLAY_BAD_MODE,
} control_replay_status;

typedef struct {
    uint32_t tick;
    uint8_t mode;
    control_v1_input v1;
    control_v2_input v2;
} control_replay_sample;

typedef struct {
    uint32_t tick;
    uint8_t mode;
    control_v1_output v1;
    control_v2_output v2;
} control_replay_output;

typedef struct {
    control_v1_state v1;
    control_v2_state v2;
    uint32_t next_tick;
    uint32_t processed;
    bool started;
} control_replay_state;

/* 初始化回放状态，first_tick 是首个输入拍号。 */
bool control_replay_init(control_replay_state *state,
                         const control_v1_config *v1_config,
                         const control_v2_config *v2_config, uint32_t first_tick);

/* 执行一个批次，state 在批次之间保留，因此可验证跨批连续性。 */
control_replay_status control_replay_run_batch(
    control_replay_state *state, const control_v1_config *v1_config,
    const control_v2_config *v2_config, const control_replay_sample *samples,
    size_t sample_count, control_replay_output *outputs, size_t output_capacity,
    size_t *processed);

#endif
