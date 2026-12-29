#include "replay.h"

#include <stddef.h>

bool control_replay_init(control_replay_state *state,
                         const control_v1_config *v1_config,
                         const control_v2_config *v2_config, uint32_t first_tick)
{
    if (state == NULL || v1_config == NULL || v2_config == NULL ||
        !control_v1_init(&state->v1, v1_config) ||
        !control_v2_init(&state->v2, v2_config)) {
        return false;
    }
    state->next_tick = first_tick;
    state->processed = 0u;
    state->started = true;
    return true;
}

control_replay_status control_replay_run_batch(
    control_replay_state *state, const control_v1_config *v1_config,
    const control_v2_config *v2_config, const control_replay_sample *samples,
    size_t sample_count, control_replay_output *outputs, size_t output_capacity,
    size_t *processed)
{
    if (processed != NULL) {
        *processed = 0u;
    }
    if (state == NULL || !state->started || v1_config == NULL ||
        v2_config == NULL || (sample_count != 0u && samples == NULL) ||
        (sample_count != 0u && outputs == NULL)) {
        return CONTROL_REPLAY_BAD_ARGUMENT;
    }
    if (sample_count > output_capacity) {
        return CONTROL_REPLAY_OUTPUT_CAPACITY;
    }

    /* 先完整检查批次，避免中途发现坏拍号或坏模式后留下半批状态。 */
    for (size_t index = 0u; index < sample_count; ++index) {
        const control_replay_sample *sample = &samples[index];
        if (sample->tick != state->next_tick + (uint32_t)index) {
            return CONTROL_REPLAY_BAD_TICK;
        }
        if (sample->mode != 1u && sample->mode != 2u) {
            return CONTROL_REPLAY_BAD_MODE;
        }
    }

    for (size_t index = 0u; index < sample_count; ++index) {
        const control_replay_sample *sample = &samples[index];
        control_replay_output *output = &outputs[index];
        output->tick = sample->tick;
        output->mode = sample->mode;
        if (sample->mode == 1u) {
            output->v1 = control_v1_step(&state->v1, v1_config, &sample->v1);
            output->v2 = (control_v2_output){0};
        } else if (sample->mode == 2u) {
            output->v2 = control_v2_step(&state->v2, v2_config, &sample->v2,
                                         sample->tick);
            output->v1 = (control_v1_output){0};
        }
        state->next_tick++;
        state->processed++;
        if (processed != NULL) {
            (*processed)++;
        }
    }
    return CONTROL_REPLAY_OK;
}
