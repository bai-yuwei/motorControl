#ifndef IMX6ULL_RECORD_H
#define IMX6ULL_RECORD_H

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

#define IMX6ULL_RECORD_QUEUE_CAPACITY ((size_t)128U)

typedef struct {
    uint32_t mcu_tick;
    uint32_t mcu_time_us;
    float reference;
    float feedback;
    float kernel_output;
    float applied_output;
    uint8_t state;
    uint16_t fault;
    uint32_t sample_age_us;
    int32_t jitter_us;
    uint32_t execution_us;
} imx6ull_record_sample;

typedef struct {
    imx6ull_record_sample samples[IMX6ULL_RECORD_QUEUE_CAPACITY];
    size_t head;
    size_t tail;
    size_t count;
    uint32_t pushed;
    uint32_t popped;
    uint32_t dropped_full;
    uint32_t rejected_order;
    uint32_t last_tick;
    uint8_t has_last_tick;
} imx6ull_record_queue;

void imx6ull_record_queue_init(imx6ull_record_queue *queue);
int imx6ull_record_queue_push(imx6ull_record_queue *queue, const imx6ull_record_sample *sample);
int imx6ull_record_queue_pop(imx6ull_record_queue *queue, imx6ull_record_sample *sample);
int imx6ull_record_queue_write_csv(imx6ull_record_queue *queue, FILE *stream);

#endif
