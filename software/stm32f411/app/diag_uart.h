#ifndef DIAG_UART_H
#define DIAG_UART_H

#include "diagnostic.h"

void diag_uart_poll(const volatile diagnostic *stats, diag_io *io);

/* 清空禁能协议会话和待发响应，只在上电早期调用。 */
void diag_uart_reset(void);

#endif
