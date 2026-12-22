#ifndef OUTPUT_SAFETY_H
#define OUTPUT_SAFETY_H

#include <stdbool.h>

void output_safety_init(void);
bool outputs_low(void);
void force_outputs_low(void);

#ifdef F411_TIM1_ZERO
#include "diagnostic.h"

bool output_zero_start(void);
void output_zero_tick(volatile diagnostic *stats, uint32_t now_us);
#endif

#endif
