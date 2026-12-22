#ifndef WATCHDOG_H
#define WATCHDOG_H

#include "diagnostic.h"

bool watchdog_start(volatile diagnostic *stats);
void watchdog_check_progress(volatile diagnostic *stats, uint32_t now_us);
void watchdog_poll(volatile diagnostic *stats);

#endif
