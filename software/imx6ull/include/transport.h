#ifndef IMX6ULL_TRANSPORT_H
#define IMX6ULL_TRANSPORT_H

#include "protocol.h"

#include <stddef.h>
#include <stdint.h>

#define IMX6ULL_TRANSPORT_MAX_QUEUED_FRAMES ((size_t)64U)
#define IMX6ULL_TRANSPORT_TX_CAPACITY \
    (IMX6ULL_TRANSPORT_MAX_QUEUED_FRAMES * IMX6ULL_PROTOCOL_MAX_FRAME)

typedef size_t (*imx6ull_transport_write_fn)(void *context, const uint8_t *data,
                                             size_t length);

typedef enum {
    IMX6ULL_TRANSPORT_FLUSH_DONE = 0,
    IMX6ULL_TRANSPORT_FLUSH_PARTIAL = 1,
    IMX6ULL_TRANSPORT_FLUSH_WOULD_BLOCK = 2,
    IMX6ULL_TRANSPORT_FLUSH_ERROR = -1
} imx6ull_transport_flush_result;

typedef struct {
    imx6ull_frame_decoder decoder;
    uint8_t tx_buffer[IMX6ULL_TRANSPORT_TX_CAPACITY];
    size_t tx_head;
    size_t tx_tail;
    size_t tx_count;
    size_t tx_frame_lengths[IMX6ULL_TRANSPORT_MAX_QUEUED_FRAMES];
    size_t tx_frame_head;
    size_t tx_frame_tail;
    size_t tx_frame_count;
    size_t tx_current_offset;
    uint32_t tx_queued_frames;
    uint32_t tx_sent_frames;
    uint32_t tx_bytes;
    uint32_t tx_partial_writes;
    uint32_t tx_would_block;
    uint32_t tx_queue_full;
    uint32_t tx_write_errors;
    uint32_t rx_bytes;
    uint32_t rx_frames;
    uint32_t rx_bad_sync;
    uint32_t rx_bad_crc;
    uint32_t rx_bad_length;
    uint32_t rx_bad_version;
    uint32_t rx_timeouts;
} imx6ull_transport;

void imx6ull_transport_init(imx6ull_transport *transport);
int imx6ull_transport_enqueue(imx6ull_transport *transport, const imx6ull_frame *frame);
imx6ull_transport_flush_result imx6ull_transport_flush(
    imx6ull_transport *transport, imx6ull_transport_write_fn write_fn, void *context);
imx6ull_decode_result imx6ull_transport_receive_byte(imx6ull_transport *transport, uint8_t byte,
                                                     uint32_t now_ms, imx6ull_frame *out);
size_t imx6ull_transport_receive_bytes(imx6ull_transport *transport, const uint8_t *data,
                                       size_t length, uint32_t now_ms, imx6ull_frame *last_frame);

#endif
