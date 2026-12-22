#include "diag_uart.h"
#include "main.h"
#ifdef F411_ENCODERS
#include "encoder_port.h"
#endif

/* 按毫秒周期发送 stats 和采集快照，每轮至多一字节。接收只更新 io 中的丢弃和错误计数。 */
void diag_uart_poll(const volatile diagnostic *stats, diag_io *io)
{
#ifdef F411_SENSORS
    static char line[DIAG_CAPACITY + ENCODER_CAPACITY + SENSOR_CAPACITY];
#elif defined(F411_ENCODERS)
    static char line[DIAG_CAPACITY + ENCODER_CAPACITY];
#else
    static char line[DIAG_CAPACITY];
#endif
    static size_t used, sent;
    static uint32_t last_ms;
    static bool first = true;
    const uint32_t sr = USART2->SR;
    const uint32_t err = USART_SR_ORE | USART_SR_NE | USART_SR_FE | USART_SR_PE;
    if (sr & (USART_SR_RXNE | err)) {
        (void)USART2->DR;
        io->discarded += (sr & USART_SR_RXNE) != 0u;
        io->errors += (sr & err) != 0u;
    }
    const uint32_t now_ms = HAL_GetTick();
    if (sent == used && (first || now_ms - last_ms >= DIAG_PERIOD_MS)) {
        first = false;
        last_ms = now_ms;
        __disable_irq();
        const diagnostic s = *stats;
#ifdef F411_ENCODERS
        encoder_snapshot enc = encoder_latest();
#endif
#ifdef F411_SENSORS
        sensor_snapshot sensors = sensors_latest();
#endif
        __enable_irq();
        used = diag_report(line, &s, io);
#ifdef F411_ENCODERS
        if (s.state != STANDBY) {
            enc.hall.valid = false;
            enc.joint.angle.valid = false;
        }
        used += encoder_report(line + used, &enc);
#endif
#ifdef F411_SENSORS
        if (s.state != STANDBY) {
            sensors.e5.value.valid = sensors.e6.value.valid = sensors.adc.valid = false;
        }
        used += sensor_report(line + used, &sensors);
#endif
        sent = 0;
    }
    if (sent < used && (sr & USART_SR_TXE)) {
        USART2->DR = (uint8_t)line[sent++];
    }
}
