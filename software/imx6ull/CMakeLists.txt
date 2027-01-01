cmake_minimum_required(VERSION 3.20)

project(imx6ull_host VERSION 0.1.0 LANGUAGES C)

set(CMAKE_C_STANDARD 99)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

option(IMX6ULL_BUILD_TESTS "构建离线主机测试" ON)

add_library(imx6ull_core
    src/protocol.c
    src/session.c
    src/record.c
    src/transport.c
    src/log_package.c
)
target_include_directories(imx6ull_core PUBLIC include)
target_compile_definitions(imx6ull_core PUBLIC
    IMX6ULL_HOST_VERSION="${PROJECT_VERSION}"
)

if(MSVC)
    target_compile_options(imx6ull_core PRIVATE /W4 /WX)
else()
    target_compile_options(imx6ull_core PRIVATE -Wall -Wextra -Werror -pedantic)
endif()

add_executable(imx6ull_host src/main.c)
target_link_libraries(imx6ull_host PRIVATE imx6ull_core)
if(MSVC)
    target_compile_options(imx6ull_host PRIVATE /W4 /WX)
else()
    target_compile_options(imx6ull_host PRIVATE -Wall -Wextra -Werror -pedantic)
endif()

if(IMX6ULL_BUILD_TESTS)
    enable_testing()
    add_executable(imx6ull_core_tests tests/test_core.c)
    target_link_libraries(imx6ull_core_tests PRIVATE imx6ull_core)
    if(MSVC)
        target_compile_options(imx6ull_core_tests PRIVATE /W4 /WX)
    else()
        target_compile_options(imx6ull_core_tests PRIVATE -Wall -Wextra -Werror -pedantic)
    endif()
    add_test(NAME imx6ull_core_tests COMMAND imx6ull_core_tests)
    if(NOT CMAKE_CROSSCOMPILING)
        # 仅在 PC 上链接模拟 HAL 和 F411 的禁能命令分发源码。
        set(f411 "${CMAKE_CURRENT_SOURCE_DIR}/../stm32f411")
        add_executable(uart_peer tests/uart_peer.c
            "${f411}/middleware/diag_protocol.c" "${f411}/middleware/diagnostic.c"
            "${f411}/app/diag_uart.c" "${f411}/app/output_safety.c")
        target_compile_definitions(uart_peer PRIVATE TEST_APP)
        target_include_directories(uart_peer PRIVATE "${f411}/tests/mocks"
            "${f411}/app" "${f411}/middleware" "${f411}/driver")
        target_link_libraries(uart_peer PRIVATE imx6ull_core)
        if(MSVC)
            target_compile_options(uart_peer PRIVATE /W4 /WX)
        else()
            target_compile_options(uart_peer PRIVATE -Wall -Wextra -Werror -pedantic)
        endif()
        find_package(Python3 3.11 REQUIRED COMPONENTS Interpreter)
        add_test(NAME uart_cross_check COMMAND "${Python3_EXECUTABLE}" -B
            "${CMAKE_CURRENT_SOURCE_DIR}/tests/uart_cross_check.py" $<TARGET_FILE:uart_peer>)
        add_test(NAME log_roundtrip COMMAND "${Python3_EXECUTABLE}" -B
            "${CMAKE_CURRENT_SOURCE_DIR}/tests/log_roundtrip.py" $<TARGET_FILE:imx6ull_core_tests>)
    endif()
endif()
