#include "protocol.h"
#include "record.h"
#include "session.h"
#include "transport.h"
#include "log_package.h"

#include <assert.h>
#include <string.h>

typedef struct {
    uint8_t bytes[IMX6ULL_TRANSPORT_TX_CAPACITY];
    size_t length;
    size_t max_write;
    uint8_t block_once;
} write_sink;

typedef struct {
    unsigned int calls;
    unsigned int fail_after;
} failing_log_sink;

static int failing_log_write(void *context, const void *data, size_t length)
{
    failing_log_sink *sink = (failing_log_sink *)context;
    (void)data;
    (void)length;
    if (sink->calls >= sink->fail_after) {
        return -1;
    }
    sink->calls++;
    return 0;
}

static size_t write_to_sink(void *context, const uint8_t *data, size_t length)
{
    write_sink *sink = (write_sink *)context;
    size_t amount = length;

    if (sink->block_once != 0U) {
        if (sink->block_once == 2U) {
            sink->block_once = 0U;
            return length + 1U;
        }
        sink->block_once = 0U;
        return 0U;
    }
    if (amount > sink->max_write) {
        amount = sink->max_write;
    }
    memcpy(&sink->bytes[sink->length], data, amount);
    sink->length += amount;
    return amount;
}

static void test_protocol_vector(void)
{
    static const uint8_t expected[] = {
        0xA5U, 0x5AU, 0x01U, 0x01U, 0x00U, 0x00U,
        0x78U, 0x56U, 0x34U, 0x12U, 0x00U, 0x00U, 0x00U, 0x00U,
        0x55U, 0xD3U
    };
    imx6ull_frame input = { IMX6ULL_PROTOCOL_VERSION, 0x01U, 0U, 0x12345678U, 0U, { 0U } };
    imx6ull_frame output;
    uint8_t encoded[IMX6ULL_PROTOCOL_MAX_FRAME];
    size_t encoded_length = 0U;

    assert(imx6ull_encode_frame(&input, encoded, sizeof(encoded), &encoded_length) == 0);
    assert(encoded_length == sizeof(expected));
    assert(memcmp(encoded, expected, sizeof(expected)) == 0);
    assert(imx6ull_decode_frame(encoded, encoded_length, &output) == IMX6ULL_DECODE_FRAME);
    assert(output.session == input.session);
    assert(output.sequence == input.sequence);

    input.length = 12U;
    input.sequence = 1U;
    input.payload[0] = 1U;
    input.payload[1] = 1U;
    input.payload[2] = 1U;
    input.payload[6] = 0xFAU;
    input.payload[7] = 0U;
    input.payload[8] = 0x78U;
    input.payload[9] = 0x56U;
    input.payload[10] = 0x34U;
    input.payload[11] = 0x12U;
    assert(imx6ull_encode_frame(&input, encoded, sizeof(encoded), &encoded_length) == 0);
    assert(encoded_length == 28U);
    assert(encoded[26] == 0x33U);
    assert(encoded[27] == 0xFFU);
}

static void test_incremental_errors(void)
{
    imx6ull_frame input = { IMX6ULL_PROTOCOL_VERSION, 0x01U, 3U, 1U, 2U, { 1U, 2U, 3U } };
    imx6ull_frame output;
    imx6ull_frame_decoder decoder;
    uint8_t encoded[IMX6ULL_PROTOCOL_MAX_FRAME];
    size_t length = 0U;
    size_t index;
    imx6ull_decode_result result = IMX6ULL_DECODE_NONE;

    assert(imx6ull_encode_frame(&input, encoded, sizeof(encoded), &length) == 0);
    imx6ull_decoder_init(&decoder);
    for (index = 0U; index < length; ++index) {
        result = imx6ull_decoder_feed(&decoder, encoded[index], (uint32_t)index, &output);
    }
    assert(result == IMX6ULL_DECODE_FRAME);
    encoded[length - 1U] ^= 0x01U;
    imx6ull_decoder_init(&decoder);
    for (index = 0U; index < length; ++index) {
        result = imx6ull_decoder_feed(&decoder, encoded[index], (uint32_t)index, &output);
    }
    assert(result == IMX6ULL_DECODE_BAD_CRC);
    assert(decoder.crc_errors == 1U);
    imx6ull_decoder_init(&decoder);
    assert(imx6ull_decoder_feed(&decoder, 0xA5U, 0U, &output) == IMX6ULL_DECODE_NONE);
    assert(imx6ull_decoder_feed(&decoder, 0x5AU, 101U, &output) == IMX6ULL_DECODE_TIMEOUT);
    assert(decoder.timeouts == 1U);

    {
        uint8_t bad_length[6] = { 0xA5U, 0x5AU, 0x01U, 0x01U, 0x01U, 0x01U };
        imx6ull_decoder_init(&decoder);
        for (index = 0U; index < sizeof(bad_length); ++index) {
            result = imx6ull_decoder_feed(&decoder, bad_length[index], (uint32_t)index, &output);
        }
        assert(result == IMX6ULL_DECODE_BAD_LENGTH);
        assert(decoder.length_errors == 1U);
    }

    {
        imx6ull_frame second = input;
        uint8_t first_bytes[IMX6ULL_PROTOCOL_MAX_FRAME];
        uint8_t second_bytes[IMX6ULL_PROTOCOL_MAX_FRAME];
        size_t first_length = 0U;
        size_t second_length = 0U;
        unsigned int frame_count = 0U;

        second.sequence = 3U;
        assert(imx6ull_encode_frame(&input, first_bytes, sizeof(first_bytes), &first_length) == 0);
        assert(imx6ull_encode_frame(&second, second_bytes, sizeof(second_bytes), &second_length) == 0);
        imx6ull_decoder_init(&decoder);
        for (index = 0U; index < first_length + second_length; ++index) {
            uint8_t byte = (index < first_length) ? first_bytes[index] : second_bytes[index - first_length];
            result = imx6ull_decoder_feed(&decoder, byte, (uint32_t)index, &output);
            if (result == IMX6ULL_DECODE_FRAME) {
                frame_count++;
            }
        }
        assert(frame_count == 2U);
    }
}

static void test_response_and_session(void)
{
    imx6ull_frame hello = { IMX6ULL_PROTOCOL_VERSION, 0x01U, 0U, 9U, 10U, { 0U } };
    imx6ull_frame command = { IMX6ULL_PROTOCOL_VERSION, 0x02U, 0U, 9U, 11U, { 0U } };
    imx6ull_frame response;
    imx6ull_frame output;
    imx6ull_session session;

    imx6ull_session_init(&session);
    assert(imx6ull_session_accept_hello(&session, &hello) == 0);
    assert(session.state == IMX6ULL_SESSION_STANDBY);
    assert(imx6ull_session_accept_request(&session, &command) == IMX6ULL_SEQUENCE_ACCEPT);
    assert(imx6ull_session_accept_request(&session, &command) == IMX6ULL_SEQUENCE_REPLAY);
    command.sequence = 13U;
    assert(imx6ull_session_accept_request(&session, &command) == IMX6ULL_SEQUENCE_GAP);
    command.session = 8U;
    command.sequence = 12U;
    assert(imx6ull_session_accept_request(&session, &command) == IMX6ULL_SEQUENCE_BAD_SESSION);
    command.session = 9U;
    command.sequence = 12U;
    command.type = 0x03U;
    assert(imx6ull_session_accept_request(&session, &command) == IMX6ULL_SEQUENCE_ACCEPT);
    assert(imx6ull_build_response(&hello, 0U, 0U, NULL, 0U, &response) == 0);
    assert(response.type == 0x81U);
    assert(response.length == 2U);
    assert(response.session == hello.session);

    hello.sequence = 0xFFFFFFFFU;
    hello.session = 10U;
    assert(imx6ull_session_accept_hello(&session, &hello) == 0);
    command.session = 10U;
    command.sequence = 0U;
    command.type = 0x7FU;
    assert(imx6ull_session_accept_request(&session, &command) == IMX6ULL_SEQUENCE_ACCEPT);
    assert(imx6ull_build_response(&command, 1U, 4U, NULL, 0U, &response) == 0);
    assert(response.type == 0xFFU);
    assert(response.payload[0] == 1U);
    assert(response.payload[1] == 4U);

    assert(imx6ull_session_authorize_at(&session, 100U, 250U) == 0);
    assert(session.state == IMX6ULL_SESSION_AUTHORIZED);
    assert(imx6ull_session_heartbeat_at(&session, 300U) == 0);
    imx6ull_session_tick(&session, 549U);
    assert(session.state == IMX6ULL_SESSION_AUTHORIZED);
    imx6ull_session_tick(&session, 550U);
    assert(session.state == IMX6ULL_SESSION_STANDBY);
    assert(session.has_authority == 0U);

    assert(imx6ull_session_cache_response(&session, &command, &response) == 0);
    assert(imx6ull_session_replay_response(&session, &command, &output) == 1);
    assert(output.type == response.type);
    command.sequence++;
    assert(imx6ull_session_replay_response(&session, &command, &output) == 0);
    command.sequence--;

    assert(imx6ull_session_authorize_at(&session, 600U, 100U) == 0);
    imx6ull_session_stop_at(&session, 610U);
    imx6ull_session_stop_at(&session, 611U);
    assert(session.state == IMX6ULL_SESSION_STANDBY);
    imx6ull_session_disconnect_at(&session, 620U);
    assert(session.state == IMX6ULL_SESSION_DISCONNECTED);
    {
        imx6ull_session_event events[IMX6ULL_SESSION_EVENT_CAPACITY];
        size_t event_count = imx6ull_session_read_events(&session, events, sizeof(events) / sizeof(events[0]));
        assert(event_count > 0U);
        assert(events[event_count - 1U].code == IMX6ULL_SESSION_EVENT_DISCONNECT);
    }
}

static void test_record_queue(void)
{
    imx6ull_record_queue queue;
    imx6ull_record_sample sample = { 0U, 100U, 1.0F, 0.5F, 0.2F, 0.2F, 2U, 0U, 0U, 0, 20U };
    imx6ull_record_sample output;
    FILE *stream;

    imx6ull_record_queue_init(&queue);
    assert(imx6ull_record_queue_push(&queue, &sample) == 0);
    assert(imx6ull_record_queue_push(&queue, &sample) == -2);
    sample.mcu_tick = 1U;
    assert(imx6ull_record_queue_push(&queue, &sample) == 0);
    assert(imx6ull_record_queue_pop(&queue, &output) == 0);
    assert(output.mcu_tick == 0U);
    stream = tmpfile();
    assert(stream != NULL);
    assert(imx6ull_record_queue_write_csv(&queue, stream) == 0);
    fclose(stream);
    assert(queue.count == 0U);

    imx6ull_record_queue_init(&queue);
    sample.mcu_tick = 0xFFFFFFFEU;
    assert(imx6ull_record_queue_push(&queue, &sample) == 0);
    sample.mcu_tick = 1U;
    assert(imx6ull_record_queue_push(&queue, &sample) == 0);
}

static void test_transport_layer(void)
{
    imx6ull_transport transport;
    imx6ull_frame first = { IMX6ULL_PROTOCOL_VERSION, 0x02U, 2U, 7U, 1U, { 0x11U, 0x22U } };
    imx6ull_frame second = { IMX6ULL_PROTOCOL_VERSION, 0x03U, 1U, 7U, 2U, { 0x33U } };
    imx6ull_frame output;
    uint8_t expected_first[IMX6ULL_PROTOCOL_MAX_FRAME];
    uint8_t expected_second[IMX6ULL_PROTOCOL_MAX_FRAME];
    size_t expected_first_length = 0U;
    size_t expected_second_length = 0U;
    write_sink sink = { { 0U }, 0U, 3U, 1U };
    imx6ull_transport_flush_result flush_result;
    uint8_t bad_frame[IMX6ULL_PROTOCOL_MAX_FRAME];
    size_t bad_length = 0U;
    size_t index;

    assert(imx6ull_encode_frame(&first, expected_first, sizeof(expected_first),
                                &expected_first_length) == 0);
    assert(imx6ull_encode_frame(&second, expected_second, sizeof(expected_second),
                                &expected_second_length) == 0);
    imx6ull_transport_init(&transport);
    assert(imx6ull_transport_enqueue(&transport, &first) == 0);
    assert(imx6ull_transport_enqueue(&transport, &second) == 0);
    flush_result = imx6ull_transport_flush(&transport, write_to_sink, &sink);
    assert(flush_result == IMX6ULL_TRANSPORT_FLUSH_WOULD_BLOCK);
    while (transport.tx_count > 0U) {
        flush_result = imx6ull_transport_flush(&transport, write_to_sink, &sink);
        assert(flush_result == IMX6ULL_TRANSPORT_FLUSH_PARTIAL ||
               flush_result == IMX6ULL_TRANSPORT_FLUSH_DONE);
    }
    assert(transport.tx_sent_frames == 2U);
    assert(transport.tx_partial_writes > 0U);
    assert(sink.length == expected_first_length + expected_second_length);
    assert(memcmp(sink.bytes, expected_first, expected_first_length) == 0);
    assert(memcmp(&sink.bytes[expected_first_length], expected_second, expected_second_length) == 0);

    imx6ull_transport_init(&transport);
    sink.length = 0U;
    sink.block_once = 0U;
    sink.max_write = sizeof(sink.bytes);
    assert(imx6ull_transport_enqueue(&transport, &first) == 0);
    assert(imx6ull_transport_flush(&transport, write_to_sink, &sink) ==
           IMX6ULL_TRANSPORT_FLUSH_DONE);
    assert(imx6ull_transport_receive_bytes(&transport, sink.bytes, sink.length, 10U, &output) == 1U);
    assert(output.type == first.type);
    assert(output.sequence == first.sequence);
    assert(imx6ull_transport_enqueue(&transport, &second) == 0);
    assert(imx6ull_transport_flush(&transport, write_to_sink, &sink) ==
           IMX6ULL_TRANSPORT_FLUSH_DONE);
    bad_length = sink.length - expected_second_length;
    memcpy(bad_frame, &sink.bytes[bad_length], expected_second_length);
    bad_frame[expected_second_length - 1U] ^= 0x01U;
    for (index = 0U; index < expected_second_length; ++index) {
        (void)imx6ull_transport_receive_byte(&transport, bad_frame[index], 20U,
                                             &output);
    }
    assert(transport.rx_bad_crc == 1U);

    imx6ull_transport_init(&transport);
    sink.length = 0U;
    sink.block_once = 2U;
    sink.max_write = sizeof(sink.bytes);
    assert(imx6ull_transport_enqueue(&transport, &first) == 0);
    assert(imx6ull_transport_flush(&transport, write_to_sink, &sink) ==
           IMX6ULL_TRANSPORT_FLUSH_ERROR);
    assert(transport.tx_write_errors == 1U);

    imx6ull_transport_init(&transport);
    for (index = 0U; index < IMX6ULL_TRANSPORT_MAX_QUEUED_FRAMES; ++index) {
        assert(imx6ull_transport_enqueue(&transport, &first) == 0);
    }
    assert(imx6ull_transport_enqueue(&transport, &first) == -3);
    assert(transport.tx_queue_full == 1U);
}

static void test_log_package(void)
{
    imx6ull_log_package package;
    imx6ull_log_metadata metadata = { "run-1", "board-1", "0.1.0", "1", "p1", "s1", "c1", "start", "" , 2U };
    imx6ull_record_sample sample = { 10U, 100U, 1.0F, 0.5F, 0.2F, 0.2F, 2U, 0U, 0U, 0, 20U };
    FILE *raw_stream = tmpfile();
    FILE *csv_stream = tmpfile();
    FILE *metadata_stream = tmpfile();
    char metadata_text[512];
    size_t metadata_length;

    assert(raw_stream != NULL);
    assert(csv_stream != NULL);
    assert(metadata_stream != NULL);
    imx6ull_log_package_init(&package);
    assert(imx6ull_log_package_begin(&package, &metadata, raw_stream, csv_stream,
                                     metadata_stream) == 0);
    assert(imx6ull_log_package_append(&package, &sample) == 0);
    sample.mcu_tick = 11U;
    assert(imx6ull_log_package_append(&package, &sample) == 0);
    assert(imx6ull_log_package_flush(&package) == 0);
    assert(imx6ull_log_package_complete(&package, "complete") == 0);
    assert(package.state == IMX6ULL_LOG_COMPLETE);
    assert(package.received_samples == 2U);
    assert(package.raw_crc32 != 0xFFFFFFFFUL);
    assert(fseek(metadata_stream, 0L, SEEK_SET) == 0);
    metadata_length = fread(metadata_text, 1U, sizeof(metadata_text) - 1U, metadata_stream);
    metadata_text[metadata_length] = '\0';
    assert(strstr(metadata_text, "run-1") != NULL);
    fclose(raw_stream);
    fclose(csv_stream);
    fclose(metadata_stream);

    raw_stream = tmpfile();
    csv_stream = tmpfile();
    metadata_stream = tmpfile();
    assert(raw_stream != NULL);
    assert(csv_stream != NULL);
    assert(metadata_stream != NULL);
    metadata.expected_samples = 0U;
    imx6ull_log_package_init(&package);
    assert(imx6ull_log_package_begin(&package, &metadata, raw_stream, csv_stream,
                                     metadata_stream) == 0);
    sample.mcu_tick = 10U;
    assert(imx6ull_log_package_append(&package, &sample) == 0);
    assert(imx6ull_log_package_append(&package, &sample) == -2);
    sample.mcu_tick = 12U;
    assert(imx6ull_log_package_append(&package, &sample) == 0);
    assert(package.missing_samples == 1U);
    assert(imx6ull_log_package_complete(&package, "gap") == -2);
    assert(package.state == IMX6ULL_LOG_ABORTED);
    fclose(raw_stream);
    fclose(csv_stream);
    fclose(metadata_stream);

    raw_stream = NULL;
    csv_stream = tmpfile();
    metadata_stream = tmpfile();
    assert(csv_stream != NULL);
    assert(metadata_stream != NULL);
    failing_log_sink failing_sink = { 0U, 0U };
    imx6ull_log_package_init(&package);
    assert(imx6ull_log_package_begin(&package, &metadata, raw_stream, csv_stream,
                                     metadata_stream) == 0);
    imx6ull_log_package_set_raw_write_hook(&package, failing_log_write, &failing_sink);
    sample.mcu_tick = 20U;
    assert(imx6ull_log_package_append(&package, &sample) == 0);
    assert(imx6ull_log_package_complete(&package, "disk_full") == -2);
    assert(package.state == IMX6ULL_LOG_ABORTED);
    assert(package.write_failed == 1U);
    fclose(csv_stream);
    fclose(metadata_stream);
}

/* 初次写成功、第二次失败，模拟磁盘耗尽。中止必须返回失败且保留中止记录。 */
static void test_abort_write_failure(void)
{
    imx6ull_log_package package;
    imx6ull_log_metadata metadata = {0};
    imx6ull_record_sample sample = {0};
    failing_log_sink sink = {0U, 1U};
    FILE *csv = tmpfile();
    FILE *meta = tmpfile();
    char line[512];
    assert(csv && meta);
    imx6ull_log_package_init(&package);
    assert(imx6ull_log_package_begin(&package, &metadata, NULL, csv, meta) == 0);
    imx6ull_log_package_set_raw_write_hook(&package, failing_log_write, &sink);
    for (sample.mcu_tick = 0U; sample.mcu_tick < 3U; ++sample.mcu_tick) {
        assert(imx6ull_log_package_append(&package, &sample) == 0);
    }
    assert(imx6ull_log_package_abort(&package, "link_lost") != 0);
    assert(package.state == IMX6ULL_LOG_ABORTED && package.write_failed);
    assert(imx6ull_log_package_append(&package, &sample) != 0);
    rewind(csv);
    assert(fgets(line, sizeof(line), csv) && strstr(line, "mcu_tick"));
    assert(fgets(line, sizeof(line), csv) && strncmp(line, "0,", 2U) == 0);
    assert(fgets(line, sizeof(line), csv) == NULL);
    rewind(meta);
    line[fread(line, 1U, sizeof(line) - 1U, meta)] = '\0';
    assert(strstr(line, "link_lost") && strstr(line, "\"state\": 3"));
    fclose(csv);
    fclose(meta);
}

/* 模拟写盘中断后介质恢复，本轮只应保留最初连续写入的前缀。 */
static void test_write_failure_latches_until_abort(void)
{
    imx6ull_log_package package;
    imx6ull_log_metadata metadata = {0};
    imx6ull_record_sample sample = {0};
    failing_log_sink sink = {0U, 1U};
    FILE *csv = tmpfile();
    assert(csv);
    imx6ull_log_package_init(&package);
    assert(imx6ull_log_package_begin(&package, &metadata, NULL, csv, NULL) == 0);
    imx6ull_log_package_set_raw_write_hook(&package, failing_log_write, &sink);
    for (sample.mcu_tick = 0U; sample.mcu_tick < 3U; ++sample.mcu_tick) {
        assert(imx6ull_log_package_append(&package, &sample) == 0);
    }
    assert(imx6ull_log_package_flush(&package) != 0);
    sink.fail_after = 10U;
    assert(imx6ull_log_package_append(&package, &sample) != 0);
    assert(imx6ull_log_package_abort(&package, "disk_full") != 0);
    assert(package.state == IMX6ULL_LOG_ABORTED && sink.calls == 1U);
    fclose(csv);
}

/* 生产快于写盘时，拒绝超容量样本，排空先前队列但不得报告完成。 */
static void test_overflow_preserves_prefix(void)
{
    imx6ull_log_package package;
    imx6ull_log_metadata metadata = {0};
    imx6ull_record_sample sample = {0};
    FILE *raw = tmpfile();
    assert(raw);
    imx6ull_log_package_init(&package);
    assert(imx6ull_log_package_begin(&package, &metadata, raw, NULL, NULL) == 0);
    for (sample.mcu_tick = 0; sample.mcu_tick < IMX6ULL_RECORD_QUEUE_CAPACITY; ++sample.mcu_tick) {
        assert(imx6ull_log_package_append(&package, &sample) == 0);
    }
    assert(imx6ull_log_package_append(&package, &sample) == -4);
    assert(imx6ull_log_package_complete(&package, "overflow") != 0);
    assert(package.state == IMX6ULL_LOG_ABORTED && package.queue.dropped_full == 1U);
    assert(ftell(raw) == (long)(IMX6ULL_RECORD_QUEUE_CAPACITY * sizeof(sample)));
    fclose(raw);
}

/* 用只读流模拟尾记录无法写入，防止内存状态误报完成。 */
static void test_metadata_write_failure(void)
{
    imx6ull_log_package package;
    imx6ull_log_metadata metadata = {0};
    FILE *raw = tmpfile();
    FILE *meta = fopen(__FILE__, "rb");
    assert(raw && meta);
    imx6ull_log_package_init(&package);
    assert(imx6ull_log_package_begin(&package, &metadata, raw, NULL, meta) == 0);
    assert(imx6ull_log_package_complete(&package, "done") != 0);
    assert(package.state == IMX6ULL_LOG_ABORTED && package.write_failed);
    fclose(raw);
    fclose(meta);
}

/* 仅供回放测试在新建临时目录调用。生成跨 u32 回绕的模拟记录，返回非零表示失败。 */
static int export_fixture(int abort_run)
{
    imx6ull_log_package package;
    imx6ull_log_metadata metadata = {"roundtrip", "pc", "0.1.0", "1", "p1", "s1",
                                     "c1", "test", "", 130U};
    imx6ull_record_sample sample = {0};
    FILE *raw = fopen("raw.bin", "wb");
    FILE *csv = fopen("samples.csv", "wb");
    FILE *meta = fopen("metadata.json", "wb");
    int result = 1;
    imx6ull_log_package_init(&package);
    if (!raw || !csv || !meta ||
        imx6ull_log_package_begin(&package, &metadata, raw, csv, meta) != 0) {
        goto close_files;
    }
    for (uint32_t i = 0; i < (abort_run ? 67U : 130U); ++i) {
        sample.mcu_tick = UINT32_MAX - 63U + i;
        sample.mcu_time_us = i * 1000U;
        sample.reference = (float)i / 10.0F;
        sample.feedback = -(float)i / 13.0F;
        sample.state = 1U;
        sample.jitter_us = (int32_t)(i % 5U) - 2;
        if (imx6ull_log_package_append(&package, &sample) != 0 ||
            ((i + 1U) % 64U == 0U && imx6ull_log_package_flush(&package) != 0)) {
            goto close_files;
        }
    }
    result = abort_run ? imx6ull_log_package_abort(&package, "link_lost")
                       : imx6ull_log_package_complete(&package, "finished");
close_files:
    if (raw && fclose(raw)) { result = 1; }
    if (csv && fclose(csv)) { result = 1; }
    if (meta && fclose(meta)) { result = 1; }
    return result;
}

int main(int argc, char **argv)
{
    if (argc == 2 && strcmp(argv[1], "--complete-fixture") == 0) {
        return export_fixture(0);
    }
    if (argc == 2 && strcmp(argv[1], "--abort-fixture") == 0) {
        return export_fixture(1);
    }
    test_protocol_vector();
    test_incremental_errors();
    test_response_and_session();
    test_record_queue();
    test_transport_layer();
    test_log_package();
    test_abort_write_failure();
    test_write_failure_latches_until_abort();
    test_overflow_preserves_prefix();
    test_metadata_write_failure();
    return 0;
}
