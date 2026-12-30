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
endif()
