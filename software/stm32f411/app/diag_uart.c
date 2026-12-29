#include "diag_uart.h"
#include "diag_protocol.h"
#include "main.h"
#ifdef F411_ENCODERS
#include "encoder_port.h"
#endif
#include "output_safety.h"

#define DIAG_CMD_HANDSHAKE 1u
#define DIAG_CMD_STATUS 2u
#define DIAG_CMD_STOP 3u
#define DIAG_CMD_FAULT 4u
#define DIAG_ERROR_BAD_REQUEST 1u
#define DIAG_ERROR_SESSION 2u
#define DIAG_ERROR_SEQUENCE 3u
#define DIAG_ERROR_UNSUPPORTED 4u

static diag_protocol protocol;
static uint8_t response[DIAG_PROTOCOL_MAX_FRAME];
static size_t response_used, response_sent;
static bool session_valid;
static uint32_t session_id, last_sequence;

/* 复位禁能协议状态，重启后旧会话和待发响应均失效。 */
void diag_uart_reset(void)
{
    diag_protocol_init(&protocol);
    response_used = response_sent = 0;
    session_valid = false;
    session_id = last_sequence = 0;
}

static void put_u32(uint8_t *out, uint32_t value)
{
    for (unsigned i = 0; i < 4u; ++i) {
        out[i] = (uint8_t)(value >> (8u * i));
    }
}

static bool newer_sequence(uint32_t sequence)
{
    return (int32_t)(sequence - last_sequence) > 0;
}

/* 处理 D29 首版的四类禁能命令，禁止运动、改参和清故障。 */
static void handle_protocol_frame(const diag_protocol_frame *request,
                                  const volatile diagnostic *stats)
{
    /* 响应未发完时保留发送缓冲，调用方应让主机重试该序号。 */
    if (response_sent < response_used) {
        return;
    }
    /* 响应字段来自中断共享统计，先复制一致快照再拼帧。 */
    diagnostic snapshot;
    __disable_irq();
    snapshot = *stats;
    __enable_irq();
    stats = &snapshot;
    uint8_t payload[12] = {0};
    uint16_t payload_length = 0;
    uint8_t status = 1u;
    uint8_t error = DIAG_ERROR_BAD_REQUEST;
    bool accept = false;
    if (request->type == DIAG_CMD_HANDSHAKE) {
        if (request->length == 0u && request->session != 0u) {
            session_valid = true;
            session_id = request->session;
            last_sequence = request->sequence;
            payload[0] = DIAG_PROTOCOL_VERSION;
            payload_length = 1u;
            accept = true;
        }
    } else if (!session_valid || request->session != session_id) {
        error = DIAG_ERROR_SESSION;
    } else if (request->type == DIAG_CMD_STOP && request->length == 0u &&
               request->sequence == last_sequence) {
        /* STOP 可重试，重复执行仍只保持双低。 */
        force_outputs_low();
        accept = true;
    } else if (!newer_sequence(request->sequence)) {
        error = DIAG_ERROR_SEQUENCE;
    } else {
        last_sequence = request->sequence;
        switch (request->type) {
        case DIAG_CMD_STATUS:
            if (request->length == 0u) {
                payload[0] = (uint8_t)stats->state;
                payload[1] = (uint8_t)stats->first_fault;
                put_u32(payload + 2, stats->ticks);
                put_u32(payload + 6, stats->fault_us);
                payload_length = 10u;
                accept = true;
            }
            break;
        case DIAG_CMD_STOP:
            if (request->length == 0u) {
                force_outputs_low();
                accept = true;
            }
            break;
        case DIAG_CMD_FAULT:
            if (request->length == 0u) {
                payload[0] = (uint8_t)stats->state;
                payload[1] = (uint8_t)stats->first_fault;
                put_u32(payload + 2, stats->fault_us);
                payload_length = 6u;
                accept = true;
            }
            break;
        default:
            error = DIAG_ERROR_UNSUPPORTED;
            break;
        }
    }
    if (accept) {
        status = 0u;
        error = 0u;
    }
    response_used = diag_protocol_build_response(request, status, error, payload,
                                                 payload_length, response,
                                                 sizeof response);
    response_sent = 0;
}

/* 按毫秒周期发送诊断和协议响应，每轮至多一字节，并解析禁能命令。 */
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
    /* 单槽响应未发送完时丢弃后续输入，避免覆盖响应或静默执行新命令。 */
    if (response_sent < response_used) {
        if (sr & (USART_SR_RXNE | err)) {
            (void)USART2->DR;
            io->discarded += (sr & USART_SR_RXNE) != 0u;
            io->errors += (sr & err) != 0u;
        }
        if (sr & USART_SR_TXE) {
            USART2->DR = response[response_sent++];
        }
        return;
    }
    if (sr & (USART_SR_RXNE | err)) {
        const uint8_t byte = (uint8_t)USART2->DR;
        io->discarded += (sr & USART_SR_RXNE) != 0u;
        io->errors += (sr & err) != 0u;
        if (sr & USART_SR_RXNE) {
            diag_protocol_frame frame;
            if (diag_protocol_feed(&protocol, byte, &frame) == DIAG_PROTOCOL_FRAME) {
                handle_protocol_frame(&frame, stats);
            }
        }
    }
    /* 完整命令可能在本轮接收后刚好构造响应，响应首字节必须优先于诊断文本。 */
    if (response_sent < response_used) {
        if (sr & USART_SR_TXE) {
            USART2->DR = response[response_sent++];
        }
        return;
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
