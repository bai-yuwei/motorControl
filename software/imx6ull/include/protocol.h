#ifndef IMX6ULL_PROTOCOL_H
#define IMX6ULL_PROTOCOL_H

#include <stddef.h>
#include <stdint.h>

#define IMX6ULL_PROTOCOL_VERSION ((uint8_t)1U)
#define IMX6ULL_PROTOCOL_SYNC0 ((uint8_t)0xA5U)
#define IMX6ULL_PROTOCOL_SYNC1 ((uint8_t)0x5AU)
#define IMX6ULL_PROTOCOL_MAX_PAYLOAD ((size_t)256U)
#define IMX6ULL_PROTOCOL_HEADER_SIZE ((size_t)14U)
#define IMX6ULL_PROTOCOL_MAX_FRAME ((size_t)272U)
#define IMX6ULL_PROTOCOL_FRAME_TIMEOUT_MS ((uint32_t)100U)

typedef struct {
    uint8_t version;
    uint8_t type;
    uint16_t length;
    uint32_t session;
    uint32_t sequence;
    uint8_t payload[IMX6ULL_PROTOCOL_MAX_PAYLOAD];
} imx6ull_frame;

typedef enum {
    IMX6ULL_DECODE_NONE = 0,
    IMX6ULL_DECODE_FRAME = 1,
    IMX6ULL_DECODE_BAD_SYNC = -1,
    IMX6ULL_DECODE_BAD_VERSION = -2,
    IMX6ULL_DECODE_BAD_LENGTH = -3,
    IMX6ULL_DECODE_BAD_CRC = -4,
    IMX6ULL_DECODE_TIMEOUT = -5
} imx6ull_decode_result;

typedef struct {
    uint8_t bytes[IMX6ULL_PROTOCOL_MAX_FRAME];
    size_t size;
    size_t expected_size;
    uint32_t last_byte_ms;
    uint32_t frames_ok;
    uint32_t crc_errors;
    uint32_t length_errors;
    uint32_t version_errors;
    uint32_t timeouts;
} imx6ull_frame_decoder;

uint16_t imx6ull_crc16(const uint8_t *data, size_t length);
int imx6ull_encode_frame(const imx6ull_frame *frame, uint8_t *out, size_t out_capacity,
                         size_t *out_length);
imx6ull_decode_result imx6ull_decode_frame(const uint8_t *data, size_t length,
                                           imx6ull_frame *out);
void imx6ull_decoder_init(imx6ull_frame_decoder *decoder);
imx6ull_decode_result imx6ull_decoder_feed(imx6ull_frame_decoder *decoder, uint8_t byte,
                                           uint32_t now_ms, imx6ull_frame *out);
int imx6ull_build_response(const imx6ull_frame *request, uint8_t status, uint8_t error,
                           const uint8_t *body, size_t body_length, imx6ull_frame *response);

#endif
