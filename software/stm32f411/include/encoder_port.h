#ifndef ENCODER_PORT_H
#define ENCODER_PORT_H

#include "encoder.h"

bool encoder_start(void);
void encoder_tick(uint32_t now_us);
void encoder_poll(void);
encoder_snapshot encoder_latest(void);

#endif
