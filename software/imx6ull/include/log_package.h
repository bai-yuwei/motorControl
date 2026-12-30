#ifndef IMX6ULL_LOG_PACKAGE_H
#define IMX6ULL_LOG_PACKAGE_H

#include "record.h"

#include <stdint.h>
#include <stdio.h>

#define IMX6ULL_LOG_TEXT_CAPACITY ((size_t)64U)

typedef int (*imx6ull_log_write_hook)(void *context, const void *data, size_t length);

typedef enum {
    IMX6ULL_LOG_IDLE = 0,
    IMX6ULL_LOG_ACTIVE = 1,
    IMX6ULL_LOG_COMPLETE = 2,
    IMX6ULL_LOG_ABORTED = 3
} imx6ull_log_state;

typedef struct {
    char run_id[IMX6ULL_LOG_TEXT_CAPACITY];
    char board_id[IMX6ULL_LOG_TEXT_CAPACITY];
    char host_version[IMX6ULL_LOG_TEXT_CAPACITY];
    char protocol_version[IMX6ULL_LOG_TEXT_CAPACITY];
    char parameter_version[IMX6ULL_LOG_TEXT_CAPACITY];
    char scenario_version[IMX6ULL_LOG_TEXT_CAPACITY];
    char calibration_version[IMX6ULL_LOG_TEXT_CAPACITY];
    char start_reason[IMX6ULL_LOG_TEXT_CAPACITY];
    char end_reason[IMX6ULL_LOG_TEXT_CAPACITY];
    uint32_t expected_samples;
} imx6ull_log_metadata;

typedef struct {
    imx6ull_record_queue queue;
    imx6ull_log_metadata metadata;
    FILE *raw_stream;
    FILE *csv_stream;
    FILE *metadata_stream;
    imx6ull_log_state state;
    uint32_t received_samples;
    uint32_t missing_samples;
    uint32_t duplicate_samples;
    uint32_t out_of_order_samples;
    uint32_t raw_crc32;
    uint32_t next_tick;
    uint8_t has_next_tick;
    uint8_t write_failed;
    imx6ull_log_write_hook raw_write_hook;
    void *raw_write_context;
} imx6ull_log_package;

void imx6ull_log_package_init(imx6ull_log_package *package);
int imx6ull_log_package_begin(imx6ull_log_package *package,
                              const imx6ull_log_metadata *metadata, FILE *raw_stream,
                              FILE *csv_stream, FILE *metadata_stream);
int imx6ull_log_package_append(imx6ull_log_package *package,
                               const imx6ull_record_sample *sample);
int imx6ull_log_package_flush(imx6ull_log_package *package);
void imx6ull_log_package_set_raw_write_hook(imx6ull_log_package *package,
                                            imx6ull_log_write_hook hook, void *context);
int imx6ull_log_package_complete(imx6ull_log_package *package, const char *end_reason);
int imx6ull_log_package_abort(imx6ull_log_package *package, const char *end_reason);
int imx6ull_log_package_write_metadata(imx6ull_log_package *package);

#endif
