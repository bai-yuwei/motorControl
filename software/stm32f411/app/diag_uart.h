#ifndef DIAG_UART_H
#define DIAG_UART_H

#include "diagnostic.h"

void diag_uart_poll(const volatile diagnostic *stats, diag_io *io);

#endif
