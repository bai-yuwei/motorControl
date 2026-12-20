#ifndef OBSERVATION_H
#define OBSERVATION_H

#include <stdint.h>
#include <stdbool.h>

typedef struct {
    int32_t raw;
    uint32_t timestamp_us;
    uint32_t sequence;
    bool valid;
} sample;

bool hall_step(uint16_t previous, uint16_t current, uint16_t limit, float *delta_rad);
bool joint_angle(uint16_t zero, int direction, uint8_t status, uint16_t raw, float *rad);
void hx711_read(sample *channel, uint32_t ready_us, uint32_t bits, unsigned pulses);
bool sample_fresh(const sample *s, uint32_t now_us, uint32_t max_age_us);
bool adc_volts(uint16_t code, float vref, float *volts);

#endif
