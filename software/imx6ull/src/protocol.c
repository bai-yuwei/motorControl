#include "protocol.h"

#include <string.h>

static uint16_t read_u16_le(const uint8_t *data)
{
    return (uint16_t)data[0] | (uint16_t)((uint16_t)data[1] << 8U);
}

static uint32_t read_u32_le(const uint8_t *data)
{
    return (uint32_t)data[0] | ((uint32_t)data[1] << 8U) |
           ((uint32_t)data[2] << 16U) | ((uint32_t)data[3] << 24U);
}

static void write_u16_le(uint8_t *data, uint16_t value)
{
    data[0] = (uint8_t)(value & 0xFFU);
    data[1] = (uint8_t)(value >> 8U);
}

static void write_u32_le(uint8_t *data, uint32_t value)
{
    data[0] = (uint8_t)(value & 0xFFU);
    data[1] = (uint8_t)((value >> 8U) & 0xFFU);
    data[2] = (uint8_t)((value >> 16U) & 0xFFU);
    data[3] = (uint8_t)(value >> 24U);
}

uint16_t imx6ull_crc16(const uint8_t *data, size_t length)
{
    uint16_t crc = 0xFFFFU;
    size_t index;

    if (data == NULL) {
        return 0U;
    }
    for (index = 0U; index < length; ++index) {
        uint8_t bit;
        crc ^= (uint16_t)data[index] << 8U;
        for (bit = 0U; bit < 8U; ++bit) {
            if ((crc & 0x8000U) != 0U) {
                crc = (uint16_t)((crc << 1U) ^ 0x1021U);
            } else {
                crc = (uint16_t)(crc << 1U);
            }
        }
    }
    return crc;
}

int imx6ull_encode_frame(const imx6ull_frame *frame, uint8_t *out, size_t out_capacity,
                         size_t *out_length)
{
    size_t total_size;
    uint16_t crc;

    if ((frame == NULL) || (out == NULL) || (out_length == NULL) ||
        (frame->length > IMX6ULL_PROTOCOL_MAX_PAYLOAD) ||
        (frame->version != IMX6ULL_PROTOCOL_VERSION)) {
        return -1;
    }
    total_size = IMX6ULL_PROTOCOL_HEADER_SIZE + (size_t)frame->length + 2U;
    if (out_capacity < total_size) {
        return -2;
    }
    out[0] = IMX6ULL_PROTOCOL_SYNC0;
    out[1] = IMX6ULL_PROTOCOL_SYNC1;
    out[2] = frame->version;
    out[3] = frame->type;
    write_u16_le(&out[4], frame->length);
    write_u32_le(&out[6], frame->session);
    write_u32_le(&out[10], frame->sequence);
    if (frame->length > 0U) {
        memcpy(&out[14], frame->payload, frame->length);
    }
    crc = imx6ull_crc16(&out[2], 12U + (size_t)frame->length);
    write_u16_le(&out[14U + (size_t)frame->length], crc);
    *out_length = total_size;
    return 0;
}

imx6ull_decode_result imx6ull_decode_frame(const uint8_t *data, size_t length,
                                           imx6ull_frame *out)
{
    size_t expected_size;
    uint16_t expected_crc;
    uint16_t actual_crc;

    if ((data == NULL) || (out == NULL) || (length < IMX6ULL_PROTOCOL_HEADER_SIZE + 2U)) {
        return IMX6ULL_DECODE_BAD_LENGTH;
    }
    if ((data[0] != IMX6ULL_PROTOCOL_SYNC0) || (data[1] != IMX6ULL_PROTOCOL_SYNC1)) {
        return IMX6ULL_DECODE_BAD_SYNC;
    }
    if (data[2] != IMX6ULL_PROTOCOL_VERSION) {
        return IMX6ULL_DECODE_BAD_VERSION;
    }
    if (read_u16_le(&data[4]) > IMX6ULL_PROTOCOL_MAX_PAYLOAD) {
        return IMX6ULL_DECODE_BAD_LENGTH;
    }
    expected_size = IMX6ULL_PROTOCOL_HEADER_SIZE + (size_t)read_u16_le(&data[4]) + 2U;
    if ((length != expected_size) || (length > IMX6ULL_PROTOCOL_MAX_FRAME)) {
        return IMX6ULL_DECODE_BAD_LENGTH;
    }
    expected_crc = read_u16_le(&data[length - 2U]);
    actual_crc = imx6ull_crc16(&data[2], length - 4U);
    if (expected_crc != actual_crc) {
        return IMX6ULL_DECODE_BAD_CRC;
    }
    out->version = data[2];
    out->type = data[3];
    out->length = read_u16_le(&data[4]);
    out->session = read_u32_le(&data[6]);
    out->sequence = read_u32_le(&data[10]);
    if (out->length > 0U) {
        memcpy(out->payload, &data[14], out->length);
    }
    return IMX6ULL_DECODE_FRAME;
}

void imx6ull_decoder_init(imx6ull_frame_decoder *decoder)
{
    if (decoder != NULL) {
        memset(decoder, 0, sizeof(*decoder));
    }
}

static void decoder_reset(imx6ull_frame_decoder *decoder)
{
    decoder->size = 0U;
    decoder->expected_size = 0U;
}

imx6ull_decode_result imx6ull_decoder_feed(imx6ull_frame_decoder *decoder, uint8_t byte,
                                           uint32_t now_ms, imx6ull_frame *out)
{
    imx6ull_decode_result result;

    if ((decoder == NULL) || (out == NULL)) {
        return IMX6ULL_DECODE_BAD_LENGTH;
    }
    if ((decoder->size > 0U) &&
        ((uint32_t)(now_ms - decoder->last_byte_ms) > IMX6ULL_PROTOCOL_FRAME_TIMEOUT_MS)) {
        decoder_reset(decoder);
        decoder->timeouts++;
        if (byte != IMX6ULL_PROTOCOL_SYNC0) {
            return IMX6ULL_DECODE_TIMEOUT;
        }
    }
    decoder->last_byte_ms = now_ms;
    if (decoder->size == 0U) {
        if (byte == IMX6ULL_PROTOCOL_SYNC0) {
            decoder->bytes[0] = byte;
            decoder->size = 1U;
        }
        return IMX6ULL_DECODE_NONE;
    }
    if ((decoder->size == 1U) && (byte != IMX6ULL_PROTOCOL_SYNC1)) {
        decoder->size = (byte == IMX6ULL_PROTOCOL_SYNC0) ? 1U : 0U;
        if (decoder->size == 1U) {
            decoder->bytes[0] = byte;
        }
        return IMX6ULL_DECODE_BAD_SYNC;
    }
    decoder->bytes[decoder->size++] = byte;
    if (decoder->size == 6U) {
        uint16_t payload_length = read_u16_le(&decoder->bytes[4]);
        if (payload_length > IMX6ULL_PROTOCOL_MAX_PAYLOAD) {
            decoder->length_errors++;
            decoder_reset(decoder);
            return IMX6ULL_DECODE_BAD_LENGTH;
        }
        decoder->expected_size = IMX6ULL_PROTOCOL_HEADER_SIZE + (size_t)payload_length + 2U;
    }
    if ((decoder->expected_size > 0U) && (decoder->size == decoder->expected_size)) {
        result = imx6ull_decode_frame(decoder->bytes, decoder->size, out);
        decoder_reset(decoder);
        if (result == IMX6ULL_DECODE_FRAME) {
            decoder->frames_ok++;
        } else if (result == IMX6ULL_DECODE_BAD_CRC) {
            decoder->crc_errors++;
        } else if (result == IMX6ULL_DECODE_BAD_VERSION) {
            decoder->version_errors++;
        } else if (result == IMX6ULL_DECODE_BAD_LENGTH) {
            decoder->length_errors++;
        }
        return result;
    }
    return IMX6ULL_DECODE_NONE;
}

int imx6ull_build_response(const imx6ull_frame *request, uint8_t status, uint8_t error,
                           const uint8_t *body, size_t body_length, imx6ull_frame *response)
{
    if ((request == NULL) || (response == NULL) || (body_length > (IMX6ULL_PROTOCOL_MAX_PAYLOAD - 2U)) ||
        ((body_length > 0U) && (body == NULL)) || (request->type == 0U) ||
        (request->type >= 0x80U)) {
        return -1;
    }
    response->version = IMX6ULL_PROTOCOL_VERSION;
    response->type = (uint8_t)(request->type | 0x80U);
    response->length = (uint16_t)(body_length + 2U);
    response->session = request->session;
    response->sequence = request->sequence;
    response->payload[0] = status;
    response->payload[1] = error;
    if (body_length > 0U) {
        memcpy(&response->payload[2], body, body_length);
    }
    return 0;
}
