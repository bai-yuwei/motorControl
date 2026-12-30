#include "transport.h"

#include <string.h>

static size_t ring_advance(size_t index, size_t amount, size_t capacity)
{
    return (index + amount) % capacity;
}

void imx6ull_transport_init(imx6ull_transport *transport)
{
    if (transport != NULL) {
        memset(transport, 0, sizeof(*transport));
        imx6ull_decoder_init(&transport->decoder);
    }
}

int imx6ull_transport_enqueue(imx6ull_transport *transport, const imx6ull_frame *frame)
{
    uint8_t encoded[IMX6ULL_PROTOCOL_MAX_FRAME];
    size_t encoded_length = 0U;
    size_t index;

    if ((transport == NULL) || (frame == NULL)) {
        return -1;
    }
    if (imx6ull_encode_frame(frame, encoded, sizeof(encoded), &encoded_length) != 0) {
        return -2;
    }
    if ((transport->tx_count + encoded_length > IMX6ULL_TRANSPORT_TX_CAPACITY) ||
        (transport->tx_frame_count >= IMX6ULL_TRANSPORT_MAX_QUEUED_FRAMES)) {
        transport->tx_queue_full++;
        return -3;
    }
    for (index = 0U; index < encoded_length; ++index) {
        transport->tx_buffer[transport->tx_tail] = encoded[index];
        transport->tx_tail = ring_advance(transport->tx_tail, 1U, IMX6ULL_TRANSPORT_TX_CAPACITY);
    }
    transport->tx_count += encoded_length;
    transport->tx_frame_lengths[transport->tx_frame_tail] = encoded_length;
    transport->tx_frame_tail = ring_advance(transport->tx_frame_tail, 1U,
                                            IMX6ULL_TRANSPORT_MAX_QUEUED_FRAMES);
    transport->tx_frame_count++;
    transport->tx_queued_frames++;
    return 0;
}

imx6ull_transport_flush_result imx6ull_transport_flush(
    imx6ull_transport *transport, imx6ull_transport_write_fn write_fn, void *context)
{
    size_t frame_remaining;
    size_t contiguous;
    size_t requested;
    size_t written;

    if ((transport == NULL) || (write_fn == NULL)) {
        return IMX6ULL_TRANSPORT_FLUSH_ERROR;
    }
    if (transport->tx_count == 0U) {
        return IMX6ULL_TRANSPORT_FLUSH_DONE;
    }
    while (transport->tx_count > 0U) {
        frame_remaining = transport->tx_frame_lengths[transport->tx_frame_head] -
                          transport->tx_current_offset;
        contiguous = IMX6ULL_TRANSPORT_TX_CAPACITY - transport->tx_head;
        requested = frame_remaining;
        if (requested > contiguous) {
            requested = contiguous;
        }
        written = write_fn(context, &transport->tx_buffer[transport->tx_head], requested);
        if (written > requested) {
            transport->tx_write_errors++;
            return IMX6ULL_TRANSPORT_FLUSH_ERROR;
        }
        if (written == 0U) {
            transport->tx_would_block++;
            return IMX6ULL_TRANSPORT_FLUSH_WOULD_BLOCK;
        }
        transport->tx_head = ring_advance(transport->tx_head, written,
                                          IMX6ULL_TRANSPORT_TX_CAPACITY);
        transport->tx_count -= written;
        transport->tx_current_offset += written;
        transport->tx_bytes += (uint32_t)written;
        if (written < requested) {
            transport->tx_partial_writes++;
            return IMX6ULL_TRANSPORT_FLUSH_PARTIAL;
        }
        if (transport->tx_current_offset == transport->tx_frame_lengths[transport->tx_frame_head]) {
            transport->tx_current_offset = 0U;
            transport->tx_frame_head = ring_advance(transport->tx_frame_head, 1U,
                                                    IMX6ULL_TRANSPORT_MAX_QUEUED_FRAMES);
            transport->tx_frame_count--;
            transport->tx_sent_frames++;
        }
    }
    return IMX6ULL_TRANSPORT_FLUSH_DONE;
}

imx6ull_decode_result imx6ull_transport_receive_byte(imx6ull_transport *transport, uint8_t byte,
                                                     uint32_t now_ms, imx6ull_frame *out)
{
    imx6ull_decode_result result;

    if ((transport == NULL) || (out == NULL)) {
        return IMX6ULL_DECODE_BAD_LENGTH;
    }
    transport->rx_bytes++;
    result = imx6ull_decoder_feed(&transport->decoder, byte, now_ms, out);
    if (result == IMX6ULL_DECODE_FRAME) {
        transport->rx_frames++;
    } else if (result == IMX6ULL_DECODE_BAD_SYNC) {
        transport->rx_bad_sync++;
    } else if (result == IMX6ULL_DECODE_BAD_CRC) {
        transport->rx_bad_crc++;
    } else if (result == IMX6ULL_DECODE_BAD_LENGTH) {
        transport->rx_bad_length++;
    } else if (result == IMX6ULL_DECODE_BAD_VERSION) {
        transport->rx_bad_version++;
    } else if (result == IMX6ULL_DECODE_TIMEOUT) {
        transport->rx_timeouts++;
    }
    return result;
}

size_t imx6ull_transport_receive_bytes(imx6ull_transport *transport, const uint8_t *data,
                                       size_t length, uint32_t now_ms, imx6ull_frame *last_frame)
{
    size_t index;
    size_t frame_count = 0U;
    imx6ull_frame ignored_frame;
    imx6ull_frame *output = (last_frame == NULL) ? &ignored_frame : last_frame;

    if ((transport == NULL) || ((length > 0U) && (data == NULL))) {
        return 0U;
    }
    for (index = 0U; index < length; ++index) {
        if (imx6ull_transport_receive_byte(transport, data[index], now_ms, output) ==
            IMX6ULL_DECODE_FRAME) {
            frame_count++;
        }
    }
    return frame_count;
}
