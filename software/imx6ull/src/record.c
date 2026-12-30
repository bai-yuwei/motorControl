#include "record.h"

#include <string.h>

void imx6ull_record_queue_init(imx6ull_record_queue *queue)
{
    if (queue != NULL) {
        memset(queue, 0, sizeof(*queue));
    }
}

int imx6ull_record_queue_push(imx6ull_record_queue *queue, const imx6ull_record_sample *sample)
{
    if ((queue == NULL) || (sample == NULL)) {
        return -1;
    }
    if (queue->has_last_tick) {
        uint32_t delta = sample->mcu_tick - queue->last_tick;
        if ((delta == 0U) || (delta > 0x80000000UL)) {
            queue->rejected_order++;
            return -2;
        }
    }
    if (queue->count >= IMX6ULL_RECORD_QUEUE_CAPACITY) {
        queue->dropped_full++;
        return -3;
    }
    queue->samples[queue->tail] = *sample;
    queue->tail = (queue->tail + 1U) % IMX6ULL_RECORD_QUEUE_CAPACITY;
    queue->count++;
    queue->pushed++;
    queue->last_tick = sample->mcu_tick;
    queue->has_last_tick = 1U;
    return 0;
}

int imx6ull_record_queue_pop(imx6ull_record_queue *queue, imx6ull_record_sample *sample)
{
    if ((queue == NULL) || (sample == NULL)) {
        return -1;
    }
    if (queue->count == 0U) {
        return 1;
    }
    *sample = queue->samples[queue->head];
    queue->head = (queue->head + 1U) % IMX6ULL_RECORD_QUEUE_CAPACITY;
    queue->count--;
    queue->popped++;
    return 0;
}

int imx6ull_record_queue_write_csv(imx6ull_record_queue *queue, FILE *stream)
{
    imx6ull_record_sample sample;
    int result;

    if ((queue == NULL) || (stream == NULL)) {
        return -1;
    }
    if (fprintf(stream,
                "mcu_tick,mcu_time_us,reference,feedback,kernel_output,applied_output,"
                "state,fault,sample_age_us,jitter_us,execution_us\n") < 0) {
        return -2;
    }
    while (queue->count > 0U) {
        result = imx6ull_record_queue_pop(queue, &sample);
        if (result != 0) {
            return -3;
        }
        if (fprintf(stream, "%u,%u,%.9g,%.9g,%.9g,%.9g,%u,%u,%u,%d,%u\n",
                    sample.mcu_tick, sample.mcu_time_us, (double)sample.reference,
                    (double)sample.feedback, (double)sample.kernel_output,
                    (double)sample.applied_output, sample.state, sample.fault,
                    sample.sample_age_us, sample.jitter_us, sample.execution_us) < 0) {
            return -2;
        }
    }
    return 0;
}
