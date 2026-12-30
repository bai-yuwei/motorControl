#include "protocol.h"

#include <stdio.h>
#include <string.h>

#ifndef IMX6ULL_HOST_VERSION
#define IMX6ULL_HOST_VERSION "unknown"
#endif

static void print_help(const char *program)
{
    printf("用法: %s [--version|--build-info|--help|--self-test]\n", program);
    puts("默认模式只显示帮助，不打开串口或网络。");
}

static int run_self_test(void)
{
    static const uint8_t vector[] = {
        0xA5U, 0x5AU, 0x01U, 0x01U, 0x00U, 0x00U,
        0x78U, 0x56U, 0x34U, 0x12U, 0x00U, 0x00U, 0x00U, 0x00U,
        0x55U, 0xD3U
    };
    imx6ull_frame frame;
    size_t index;
    imx6ull_frame_decoder decoder;
    imx6ull_decode_result result = IMX6ULL_DECODE_NONE;

    imx6ull_decoder_init(&decoder);
    for (index = 0U; index < sizeof(vector); ++index) {
        result = imx6ull_decoder_feed(&decoder, vector[index], (uint32_t)index, &frame);
    }
    if ((result != IMX6ULL_DECODE_FRAME) || (frame.type != 0x01U) ||
        (frame.session != 0x12345678U) || (frame.sequence != 0U)) {
        fputs("self-test failed\n", stderr);
        return 1;
    }
    puts("self-test passed");
    return 0;
}

int main(int argc, char **argv)
{
    if (argc == 1) {
        print_help(argv[0]);
        return 0;
    }
    if (strcmp(argv[1], "--version") == 0) {
        puts(IMX6ULL_HOST_VERSION);
        return 0;
    }
    if (strcmp(argv[1], "--build-info") == 0) {
        printf("imx6ull_host %s; C99 offline host; protocol v%u\n",
               IMX6ULL_HOST_VERSION, IMX6ULL_PROTOCOL_VERSION);
        return 0;
    }
    if (strcmp(argv[1], "--help") == 0) {
        print_help(argv[0]);
        return 0;
    }
    if (strcmp(argv[1], "--self-test") == 0) {
        return run_self_test();
    }
    fprintf(stderr, "未知选项: %s\n", argv[1]);
    print_help(argv[0]);
    return 2;
}
