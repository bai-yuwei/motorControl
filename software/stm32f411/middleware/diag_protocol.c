#include "diag_protocol.h"
#include <string.h>

#define SYNC_FIRST 0xa5u
#define SYNC_SECOND 0x5au
#define HEADER_LENGTH 12u
#define CRC_LENGTH 2u
#define STATE_SYNC_FIRST 0u
#define STATE_SYNC_SECOND 1u
#define STATE_HEADER 2u
#define STATE_PAYLOAD 3u
#define STATE_CRC_LOW 4u
#define STATE_CRC_HIGH 5u

static uint16_t crc_update(uint16_t crc, uint8_t byte)
{
    crc ^= (uint16_t)byte << 8;
    for (unsigned bit = 0; bit < 8u; ++bit) {
        crc = (crc & 0x8000u) ? (uint16_t)((crc << 1) ^ 0x1021u)
                              : (uint16_t)(crc << 1);
    }
    return crc;
}

/* 初始化字节流解析器，状态和错误计数清零。 */
void diag_protocol_init(diag_protocol *parser)
{
    memset(parser, 0, sizeof *parser);
    parser->state = STATE_SYNC_FIRST;
    parser->crc = 0xffffu;
}

/* 计算覆盖版本至载荷的 CRC-16/CCITT-FALSE，初值 0xffff。 */
uint16_t diag_protocol_crc16(const uint8_t *data, size_t length)
{
    uint16_t crc = 0xffffu;
    for (size_t i = 0; i < length; ++i) {
        crc = crc_update(crc, data[i]);
    }
    return crc;
}

static void reset_frame(diag_protocol *parser)
{
    parser->state = STATE_SYNC_FIRST;
    parser->version = 0;
    parser->type = 0;
    parser->length = 0;
    parser->payload_pos = 0;
    parser->session = 0;
    parser->sequence = 0;
    parser->crc = 0xffffu;
    parser->expected_crc = 0;
}

static diag_protocol_result bad_frame(diag_protocol *parser, uint8_t byte)
{
    parser->bad_frames++;
    reset_frame(parser);
    if (byte == SYNC_FIRST) {
        parser->state = STATE_SYNC_SECOND;
    }
    return DIAG_PROTOCOL_BAD_FRAME;
}

/* 输入一个串口字节，完整且校验正确时写出一帧。 */
diag_protocol_result diag_protocol_feed(diag_protocol *parser, uint8_t byte,
                                        diag_protocol_frame *frame)
{
    switch (parser->state) {
    case STATE_SYNC_FIRST:
        if (byte == SYNC_FIRST) {
            parser->state = STATE_SYNC_SECOND;
        } else {
            parser->discarded++;
        }
        return DIAG_PROTOCOL_NONE;
    case STATE_SYNC_SECOND:
        if (byte == SYNC_SECOND) {
            parser->state = STATE_HEADER;
            parser->payload_pos = 0;
            parser->crc = 0xffffu;
            parser->version = 0;
            parser->type = 0;
            parser->length = 0;
            parser->session = 0;
            parser->sequence = 0;
        } else if (byte != SYNC_FIRST) {
            parser->state = STATE_SYNC_FIRST;
            parser->discarded++;
        }
        return DIAG_PROTOCOL_NONE;
    case STATE_HEADER:
        /* header 按版本、类型、长度、会话号、序号的小端顺序接收。 */
        if (parser->payload_pos == 0u) {
            parser->version = byte;
        } else if (parser->payload_pos == 1u) {
            parser->type = byte;
        } else if (parser->payload_pos == 2u) {
            parser->length = byte;
        } else if (parser->payload_pos == 3u) {
            parser->length |= (uint16_t)byte << 8;
            if (parser->length > DIAG_PROTOCOL_MAX_PAYLOAD) {
                return bad_frame(parser, byte);
            }
        } else if (parser->payload_pos < 8u) {
            parser->session |= (uint32_t)byte << (8u * (parser->payload_pos - 4u));
        } else {
            parser->sequence |= (uint32_t)byte << (8u * (parser->payload_pos - 8u));
        }
        parser->crc = crc_update(parser->crc, byte);
        ++parser->payload_pos;
        if (parser->payload_pos == HEADER_LENGTH) {
            parser->state = parser->length ? STATE_PAYLOAD : STATE_CRC_LOW;
            parser->payload_pos = 0;
        }
        return DIAG_PROTOCOL_NONE;
    case STATE_PAYLOAD:
        parser->payload[parser->payload_pos++] = byte;
        parser->crc = crc_update(parser->crc, byte);
        if (parser->payload_pos == parser->length) {
            parser->state = STATE_CRC_LOW;
        }
        return DIAG_PROTOCOL_NONE;
    case STATE_CRC_LOW:
        parser->expected_crc = byte;
        parser->state = STATE_CRC_HIGH;
        return DIAG_PROTOCOL_NONE;
    case STATE_CRC_HIGH:
        parser->expected_crc |= (uint16_t)byte << 8;
        if (parser->expected_crc != parser->crc || parser->version != DIAG_PROTOCOL_VERSION) {
            return bad_frame(parser, byte);
        }
        frame->version = parser->version;
        frame->type = parser->type;
        frame->length = parser->length;
        frame->session = parser->session;
        frame->sequence = parser->sequence;
        memcpy(frame->payload, parser->payload, parser->length);
        ++parser->frames;
        reset_frame(parser);
        return DIAG_PROTOCOL_FRAME;
    default:
        return bad_frame(parser, byte);
    }
}

/* 构造带原会话号和序号的响应，返回帧长度，容量不足返回 0。 */
size_t diag_protocol_build_response(const diag_protocol_frame *request, uint8_t status,
                                    uint8_t error, const uint8_t *payload,
                                    uint16_t payload_length, uint8_t *out,
                                    size_t capacity)
{
    const uint16_t length = (uint16_t)(2u + payload_length);
    const size_t total = 2u + HEADER_LENGTH + length + CRC_LENGTH;
    if (!request || !out || (payload_length && !payload) ||
        payload_length > DIAG_PROTOCOL_MAX_PAYLOAD - 2u ||
        capacity < total) {
        return 0;
    }
    out[0] = SYNC_FIRST;
    out[1] = SYNC_SECOND;
    out[2] = DIAG_PROTOCOL_VERSION;
    out[3] = (uint8_t)(request->type | 0x80u);
    out[4] = (uint8_t)length;
    out[5] = (uint8_t)(length >> 8);
    for (unsigned i = 0; i < 4u; ++i) {
        out[6u + i] = (uint8_t)(request->session >> (8u * i));
        out[10u + i] = (uint8_t)(request->sequence >> (8u * i));
    }
    out[14] = status;
    out[15] = error;
    if (payload_length && payload) {
        memcpy(out + 16, payload, payload_length);
    }
    const uint16_t crc = diag_protocol_crc16(out + 2, HEADER_LENGTH + length);
    out[16u + payload_length] = (uint8_t)crc;
    out[17u + payload_length] = (uint8_t)(crc >> 8);
    return total;
}
