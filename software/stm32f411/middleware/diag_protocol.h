#ifndef DIAG_PROTOCOL_H
#define DIAG_PROTOCOL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define DIAG_PROTOCOL_VERSION 1u
#define DIAG_PROTOCOL_MAX_PAYLOAD 256u
#define DIAG_PROTOCOL_MAX_FRAME (2u + 1u + 1u + 2u + 4u + 4u + DIAG_PROTOCOL_MAX_PAYLOAD + 2u)

typedef enum {
    DIAG_PROTOCOL_NONE = 0,
    DIAG_PROTOCOL_FRAME,
    DIAG_PROTOCOL_BAD_FRAME
} diag_protocol_result;

typedef struct {
    uint8_t version;
    uint8_t type;
    uint16_t length;
    uint32_t session;
    uint32_t sequence;
    uint8_t payload[DIAG_PROTOCOL_MAX_PAYLOAD];
} diag_protocol_frame;

typedef struct {
    uint8_t state;
    uint8_t version;
    uint8_t type;
    uint16_t length;
    uint16_t payload_pos;
    uint32_t session;
    uint32_t sequence;
    uint16_t crc;
    uint16_t expected_crc;
    uint32_t frames;
    uint32_t bad_frames;
    uint32_t discarded;
    uint8_t payload[DIAG_PROTOCOL_MAX_PAYLOAD];
} diag_protocol;

/* 初始化字节流解析器，状态和错误计数清零。 */
void diag_protocol_init(diag_protocol *parser);

/* 计算覆盖版本至载荷的 CRC-16/CCITT-FALSE，初值 0xffff。 */
uint16_t diag_protocol_crc16(const uint8_t *data, size_t length);

/* 输入一个串口字节，完整且校验正确时写出一帧。 */
diag_protocol_result diag_protocol_feed(diag_protocol *parser, uint8_t byte,
                                        diag_protocol_frame *frame);

/* 构造带原会话号和序号的响应，返回帧长度，容量不足返回 0。 */
size_t diag_protocol_build_response(const diag_protocol_frame *request, uint8_t status,
                                    uint8_t error, const uint8_t *payload,
                                    uint16_t payload_length, uint8_t *out,
                                    size_t capacity);

#endif
