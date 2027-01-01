#include "log_package.h"

#include <string.h>

static uint32_t crc32_update(uint32_t crc, const uint8_t *data, size_t length)
{
    size_t index;
    uint8_t bit;

    for (index = 0U; index < length; ++index) {
        crc ^= data[index];
        for (bit = 0U; bit < 8U; ++bit) {
            if ((crc & 1U) != 0U) {
                crc = (crc >> 1U) ^ 0xEDB88320UL;
            } else {
                crc >>= 1U;
            }
        }
    }
    return crc;
}

static void copy_text(char *destination, const char *source)
{
    if (source == NULL) {
        destination[0] = '\0';
    } else {
        strncpy(destination, source, IMX6ULL_LOG_TEXT_CAPACITY - 1U);
        destination[IMX6ULL_LOG_TEXT_CAPACITY - 1U] = '\0';
    }
}

static int write_csv_header(FILE *stream)
{
    return (fprintf(stream,
                    "mcu_tick,mcu_time_us,reference,feedback,kernel_output,applied_output,"
                    "state,fault,sample_age_us,jitter_us,execution_us\n") < 0) ? -1 : 0;
}

static int write_sample(FILE *raw_stream, imx6ull_log_write_hook raw_write_hook,
                        void *raw_write_context, FILE *csv_stream,
                        const imx6ull_record_sample *sample, uint32_t *raw_crc32)
{
    if (raw_write_hook != NULL) {
        if (raw_write_hook(raw_write_context, sample, sizeof(*sample)) != 0) {
            return -1;
        }
    } else if ((raw_stream != NULL) &&
               (fwrite(sample, sizeof(*sample), 1U, raw_stream) != 1U)) {
            return -1;
    }
    if (csv_stream != NULL &&
        (fprintf(csv_stream, "%u,%u,%.9g,%.9g,%.9g,%.9g,%u,%u,%u,%d,%u\n",
                 sample->mcu_tick, sample->mcu_time_us, (double)sample->reference,
                 (double)sample->feedback, (double)sample->kernel_output,
                 (double)sample->applied_output, sample->state, sample->fault,
                 sample->sample_age_us, sample->jitter_us, sample->execution_us) < 0)) {
        return -1;
    }
    if (raw_crc32 != NULL) {
        *raw_crc32 = crc32_update(*raw_crc32, (const uint8_t *)sample, sizeof(*sample));
    }
    return 0;
}

void imx6ull_log_package_set_raw_write_hook(imx6ull_log_package *package,
                                            imx6ull_log_write_hook hook, void *context)
{
    if (package != NULL) {
        package->raw_write_hook = hook;
        package->raw_write_context = context;
    }
}

void imx6ull_log_package_init(imx6ull_log_package *package)
{
    if (package != NULL) {
        memset(package, 0, sizeof(*package));
        imx6ull_record_queue_init(&package->queue);
        package->state = IMX6ULL_LOG_IDLE;
        package->raw_crc32 = 0xFFFFFFFFUL;
    }
}

int imx6ull_log_package_begin(imx6ull_log_package *package,
                              const imx6ull_log_metadata *metadata, FILE *raw_stream,
                              FILE *csv_stream, FILE *metadata_stream)
{
    if ((package == NULL) || (metadata == NULL) || (package->state == IMX6ULL_LOG_ACTIVE) ||
        ((raw_stream == NULL) && (csv_stream == NULL))) {
        return -1;
    }
    imx6ull_log_package_init(package);
    package->metadata = *metadata;
    package->raw_stream = raw_stream;
    package->csv_stream = csv_stream;
    package->metadata_stream = metadata_stream;
    package->state = IMX6ULL_LOG_ACTIVE;
    if ((csv_stream != NULL) && (write_csv_header(csv_stream) != 0)) {
        package->write_failed = 1U;
        return -2;
    }
    return 0;
}

int imx6ull_log_package_append(imx6ull_log_package *package,
                               const imx6ull_record_sample *sample)
{
    uint32_t delta;

    if ((package == NULL) || (sample == NULL) || (package->state != IMX6ULL_LOG_ACTIVE)) {
        return -1;
    }
    if (package->write_failed || package->queue.dropped_full) {
        return -4;
    }
    if (package->has_next_tick == 0U) {
        package->next_tick = sample->mcu_tick + 1U;
        package->has_next_tick = 1U;
    } else {
        delta = sample->mcu_tick - package->next_tick;
        if (delta == 0U) {
            package->next_tick++;
        } else if (delta < 0x80000000UL) {
            package->missing_samples += delta;
            package->next_tick = sample->mcu_tick + 1U;
        } else {
            if (sample->mcu_tick == package->next_tick - 1U) {
                package->duplicate_samples++;
                return -2;
            }
            package->out_of_order_samples++;
            return -3;
        }
    }
    if (imx6ull_record_queue_push(&package->queue, sample) != 0) {
        /* 队满时队列已记录丢样，仍允许写出此前成功入队的前缀。 */
        if (!package->queue.dropped_full) {
            package->write_failed = 1U;
        }
        return -4;
    }
    package->received_samples++;
    return 0;
}

/* 检查可选输出流（无单位），包括缓存写回时才报告的错误。成功返回 0。 */
static int flush_output(FILE *stream)
{
    return stream != NULL && (fflush(stream) != 0 || ferror(stream)) ? -1 : 0;
}

int imx6ull_log_package_flush(imx6ull_log_package *package)
{
    imx6ull_record_sample sample;

    if ((package == NULL) || (package->state != IMX6ULL_LOG_ACTIVE)) {
        return -1;
    }
    if (package->write_failed) {
        return -3;
    }
    while (package->queue.count > 0U) {
        if (imx6ull_record_queue_pop(&package->queue, &sample) != 0) {
            package->write_failed = 1U;
            return -2;
        }
        if (write_sample(package->raw_stream, package->raw_write_hook,
                         package->raw_write_context, package->csv_stream, &sample,
                         &package->raw_crc32) != 0) {
            package->write_failed = 1U;
            break;
        }
    }
    const int raw_result = flush_output(package->raw_stream);
    const int csv_result = flush_output(package->csv_stream);
    if (package->write_failed || raw_result || csv_result) {
        package->write_failed = 1U;
        return -3;
    }
    return 0;
}

int imx6ull_log_package_write_metadata(imx6ull_log_package *package)
{
    uint32_t finalized_crc;

    if ((package == NULL) || (package->metadata_stream == NULL)) {
        return 0;
    }
    finalized_crc = package->raw_crc32 ^ 0xFFFFFFFFUL;
    if (fprintf(package->metadata_stream,
                "{\n  \"run_id\": \"%s\",\n  \"board_id\": \"%s\",\n"
                "  \"host_version\": \"%s\",\n  \"protocol_version\": \"%s\",\n"
                "  \"parameter_version\": \"%s\",\n  \"scenario_version\": \"%s\",\n"
                "  \"calibration_version\": \"%s\",\n  \"start_reason\": \"%s\",\n"
                "  \"end_reason\": \"%s\",\n  \"state\": %u,\n"
                "  \"expected_samples\": %u,\n  \"received_samples\": %u,\n"
                "  \"missing_samples\": %u,\n  \"duplicate_samples\": %u,\n"
                "  \"out_of_order_samples\": %u,\n  \"raw_crc32\": %u\n}\n",
                package->metadata.run_id, package->metadata.board_id,
                package->metadata.host_version, package->metadata.protocol_version,
                package->metadata.parameter_version, package->metadata.scenario_version,
                package->metadata.calibration_version, package->metadata.start_reason,
                package->metadata.end_reason, package->state, package->metadata.expected_samples,
                package->received_samples, package->missing_samples, package->duplicate_samples,
                package->out_of_order_samples, finalized_crc) < 0 ||
        flush_output(package->metadata_stream) != 0) {
        package->write_failed = 1U;
        return -1;
    }
    return 0;
}

int imx6ull_log_package_complete(imx6ull_log_package *package, const char *end_reason)
{
    if ((package == NULL) || (package->state != IMX6ULL_LOG_ACTIVE)) {
        return -1;
    }
    copy_text(package->metadata.end_reason, end_reason);
    if ((imx6ull_log_package_flush(package) != 0) || package->queue.dropped_full ||
        ((package->metadata.expected_samples > 0U) &&
         (package->received_samples != package->metadata.expected_samples)) ||
        (package->missing_samples != 0U) || (package->duplicate_samples != 0U) ||
        (package->out_of_order_samples != 0U)) {
        package->state = IMX6ULL_LOG_ABORTED;
        (void)imx6ull_log_package_write_metadata(package);
        return -2;
    }
    package->state = IMX6ULL_LOG_COMPLETE;
    if (imx6ull_log_package_write_metadata(package) != 0) {
        package->state = IMX6ULL_LOG_ABORTED;
        return -1;
    }
    return 0;
}

int imx6ull_log_package_abort(imx6ull_log_package *package, const char *end_reason)
{
    int data_result;
    if ((package == NULL) || (package->state != IMX6ULL_LOG_ACTIVE)) {
        return -1;
    }
    copy_text(package->metadata.end_reason, end_reason);
    /* 只有活动态允许排空队列。数据写失败时仍尝试保存中止原因。 */
    data_result = imx6ull_log_package_flush(package);
    package->state = IMX6ULL_LOG_ABORTED;
    if (imx6ull_log_package_write_metadata(package) != 0) {
        return -1;
    }
    return (data_result != 0 || package->queue.dropped_full) ? -2 : 0;
}
