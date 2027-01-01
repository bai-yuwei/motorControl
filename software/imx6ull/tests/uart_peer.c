/* 只供 PC 对拍，输入与输出均为十六进制字节流，模拟寄存器不访问外设。 */
#include "main.h"
#include "diag_uart.h"
#include "protocol.h"

#include <stdio.h>
#include <string.h>

GPIO_TypeDef port_a, port_b;
RCC_TypeDef rcc;
USART_TypeDef serial;
uint32_t millis, irq_mask;

/* 满足输出安全模块的链接依赖，本工具不初始化 GPIO。 */
void HAL_GPIO_Init(GPIO_TypeDef *port, GPIO_InitTypeDef *pins)
{
    (void)port;
    (void)pins;
}

/* 模拟 TXE 直至无新字节，返回发送字节数。DR 哨兵值超出八位数据范围。 */
static size_t drain(const diagnostic *stats, diag_io *io, uint8_t *bytes, size_t capacity)
{
    size_t size = 0;
    serial.SR = USART_SR_TXE;
    while (size < capacity) {
        serial.DR = 0x100u;
        diag_uart_poll(stats, io);
        if (serial.DR == 0x100u) {
            break;
        }
        bytes[size++] = (uint8_t)serial.DR;
    }
    return size;
}

/* 每个参数为一段输入，输出一行响应和本段是否触发双低。非零表示对拍失败。 */
int main(int argc, char **argv)
{
    diagnostic stats = {.state = STANDBY, .ticks = 0x12345678u};
    diag_io io = {0};
    uint8_t bytes[DIAG_CAPACITY + IMX6ULL_PROTOCOL_MAX_FRAME];
    diag_uart_reset();
    /* 单独排空启动文本，测试期间冻结 HAL 毫秒时钟。 */
    (void)drain(&stats, &io, bytes, sizeof(bytes));
    for (int arg = 1; arg < argc; ++arg) {
        const char *hex = argv[arg];
        if (strcmp(hex, "fault") == 0) {
            diag_fail(&stats, TICK_LOST, 0x10203040u);
            continue;
        }
        port_a.BSRR = port_b.BSRR = rcc.APB2RSTR = 0;
        serial.SR = USART_SR_RXNE;
        while (*hex) {
            unsigned value;
            if (!hex[1] || sscanf(hex, "%2x", &value) != 1) {
                return 2;
            }
            serial.DR = value;
            diag_uart_poll(&stats, &io);
            hex += 2;
        }
        size_t n = drain(&stats, &io, bytes, sizeof(bytes));
        imx6ull_frame reply;
        if (n && imx6ull_decode_frame(bytes, n, &reply) != IMX6ULL_DECODE_FRAME) {
            return 3;
        }
        printf("%d ", port_a.BSRR == 0x03000000u && port_b.BSRR == 0x10010000u &&
               (rcc.APB2RSTR & RCC_APB2RSTR_TIM1RST) != 0u);
        for (size_t i = 0; i < n; ++i) {
            printf("%02x", (unsigned)bytes[i]);
        }
        putchar('\n');
    }
    return 0;
}
