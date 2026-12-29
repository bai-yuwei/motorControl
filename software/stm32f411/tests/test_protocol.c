#include "diag_protocol.h"
#include "unity.h"
#include <string.h>

void setUp(void) {}
void tearDown(void) {}

static size_t make_frame(uint8_t *out, uint8_t type, uint16_t length,
                         uint32_t session, uint32_t sequence, const uint8_t *payload)
{
    out[0] = 0xa5u;
    out[1] = 0x5au;
    out[2] = DIAG_PROTOCOL_VERSION;
    out[3] = type;
    out[4] = (uint8_t)length;
    out[5] = (uint8_t)(length >> 8);
    for (unsigned i = 0; i < 4u; ++i) {
        out[6u + i] = (uint8_t)(session >> (8u * i));
        out[10u + i] = (uint8_t)(sequence >> (8u * i));
    }
    if (length) {
        memcpy(out + 14, payload, length);
    }
    const uint16_t crc = diag_protocol_crc16(out + 2, 12u + length);
    out[14u + length] = (uint8_t)crc;
    out[15u + length] = (uint8_t)(crc >> 8);
    return 16u + length;
}

static void test_crc_and_roundtrip(void)
{
    static const uint8_t payload[] = {0x01, 0x02, 0xa5, 0x5a, 0xff};
    uint8_t bytes[DIAG_PROTOCOL_MAX_FRAME];
    const size_t length = make_frame(bytes, 1u, sizeof payload, 0x78563412u,
                                     0xdecafbad, payload);
    diag_protocol parser;
    diag_protocol_frame frame = {0};
    diag_protocol_init(&parser);
    for (size_t i = 0; i < length - 1u; ++i) {
        TEST_ASSERT_EQUAL_INT(DIAG_PROTOCOL_NONE,
                              diag_protocol_feed(&parser, bytes[i], &frame));
    }
    TEST_ASSERT_EQUAL_INT(DIAG_PROTOCOL_FRAME,
                          diag_protocol_feed(&parser, bytes[length - 1u], &frame));
    TEST_ASSERT_EQUAL_UINT8(1u, frame.version);
    TEST_ASSERT_EQUAL_UINT8(1u, frame.type);
    TEST_ASSERT_EQUAL_UINT16(sizeof payload, frame.length);
    TEST_ASSERT_EQUAL_HEX32(0x78563412u, frame.session);
    TEST_ASSERT_EQUAL_HEX32(0xdecafbad, frame.sequence);
    TEST_ASSERT_EQUAL_UINT8_ARRAY(payload, frame.payload, sizeof payload);
    TEST_ASSERT_EQUAL_UINT32(1u, parser.frames);

    /* 连续帧必须从全新的头字段开始，不能叠加上一个会话号和序号。 */
    const size_t second_length = make_frame(bytes, 4u, 0u, 0x01020304u,
                                            0x05060708u, NULL);
    for (size_t i = 0; i < second_length; ++i) {
        if (diag_protocol_feed(&parser, bytes[i], &frame) == DIAG_PROTOCOL_FRAME) {
            TEST_ASSERT_EQUAL_UINT8(4u, frame.type);
            TEST_ASSERT_EQUAL_HEX32(0x01020304u, frame.session);
            TEST_ASSERT_EQUAL_HEX32(0x05060708u, frame.sequence);
        }
    }
    TEST_ASSERT_EQUAL_UINT32(2u, parser.frames);
}

static void test_rejects_bad_length_crc_version_and_recovers(void)
{
    uint8_t bytes[DIAG_PROTOCOL_MAX_FRAME];
    uint8_t payload[] = {7u};
    diag_protocol parser;
    diag_protocol_frame frame;
    diag_protocol_init(&parser);
    bytes[0] = 0xa5u;
    bytes[1] = 0x5au;
    bytes[2] = 1u;
    bytes[3] = 2u;
    bytes[4] = 1u;
    bytes[5] = 1u;
    for (size_t i = 6u; i < 14u; ++i) {
        bytes[i] = 0u;
    }
    diag_protocol_result result = DIAG_PROTOCOL_NONE;
    for (size_t i = 0; i <= 5u; ++i) {
        result = diag_protocol_feed(&parser, bytes[i], &frame);
    }
    TEST_ASSERT_EQUAL_INT(DIAG_PROTOCOL_BAD_FRAME, result);
    diag_protocol_init(&parser);
    size_t length = make_frame(bytes, 2u, 1u, 1u, 1u, payload);
    bytes[length - 1u] ^= 0x01u;
    for (size_t i = 0; i < length; ++i) {
        diag_protocol_feed(&parser, bytes[i], &frame);
    }
    TEST_ASSERT_EQUAL_UINT32(1u, parser.bad_frames);
    length = make_frame(bytes, 2u, 1u, 3u, 4u, payload);
    bytes[2] = 2u;
    for (size_t i = 0; i < length; ++i) {
        diag_protocol_feed(&parser, bytes[i], &frame);
    }
    TEST_ASSERT_EQUAL_UINT32(2u, parser.bad_frames);
    length = make_frame(bytes, 2u, 1u, 3u, 4u, payload);
    for (size_t i = 0; i < length; ++i) {
        if (diag_protocol_feed(&parser, bytes[i], &frame) == DIAG_PROTOCOL_FRAME) {
            TEST_ASSERT_EQUAL_HEX32(3u, frame.session);
        }
    }
    TEST_ASSERT_EQUAL_UINT32(1u, parser.frames);
}

static void test_response_layout_and_capacity(void)
{
    const diag_protocol_frame request = {.version = 1u, .type = 3u, .session = 0x11223344u,
                                         .sequence = 0xaabbccddu};
    const uint8_t payload[] = {0x10u, 0x20u};
    uint8_t response[DIAG_PROTOCOL_MAX_FRAME];
    const size_t length = diag_protocol_build_response(&request, 0u, 0u, payload,
                                                       sizeof payload, response,
                                                       sizeof response);
    TEST_ASSERT_EQUAL_UINT32(20u, length);
    TEST_ASSERT_EQUAL_HEX8(0xa5u, response[0]);
    TEST_ASSERT_EQUAL_HEX8(0x83u, response[3]);
    TEST_ASSERT_EQUAL_HEX16(4u, (uint16_t)(response[4] | (response[5] << 8)));
    TEST_ASSERT_EQUAL_HEX32(0x11223344u, (uint32_t)response[6] | ((uint32_t)response[7] << 8) |
                            ((uint32_t)response[8] << 16) | ((uint32_t)response[9] << 24));
    TEST_ASSERT_EQUAL_HEX8(0u, response[14]);
    TEST_ASSERT_EQUAL_HEX8(0u, response[15]);
    TEST_ASSERT_EQUAL_HEX8_ARRAY(payload, response + 16, sizeof payload);
    TEST_ASSERT_EQUAL_UINT32(0u, diag_protocol_build_response(&request, 0u, 0u, NULL,
                                                               DIAG_PROTOCOL_MAX_PAYLOAD,
                                                               response, sizeof response));
    TEST_ASSERT_EQUAL_UINT32(0u, diag_protocol_build_response(&request, 0u, 0u, NULL,
                                                               1u, response, sizeof response));
}

int main(void)
{
    UNITY_BEGIN();
    RUN_TEST(test_crc_and_roundtrip);
    RUN_TEST(test_rejects_bad_length_crc_version_and_recovers);
    RUN_TEST(test_response_layout_and_capacity);
    return UNITY_END();
}
