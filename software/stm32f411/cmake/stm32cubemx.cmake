# 各配置共用启动代码、系统文件和同一版本的 HAL、CMSIS。
set(hal "${vendor}/STM32F4xx_HAL_Driver")
add_library(stm32cubemx INTERFACE)
target_compile_definitions(stm32cubemx INTERFACE USE_HAL_DRIVER STM32F411xE $<$<CONFIG:Debug>:DEBUG>)
target_include_directories(stm32cubemx INTERFACE
    "${mx}/Inc" "${hal}/Inc" "${hal}/Inc/Legacy"
    "${vendor}/CMSIS/Device/ST/STM32F4xx/Include" "${vendor}/CMSIS/Include")

target_sources(f411_diag PRIVATE
    "${mx}/Src/main.c" "${mx}/Src/stm32f4xx_it.c" "${mx}/Src/stm32f4xx_hal_msp.c"
    "${common}/sysmem.c" "${common}/syscalls.c" "${common}/startup_stm32f411xe.s")

# 保持原 CubeMX 工程各配置的链接顺序，禁能诊断无需 Flash 扩展擦写。
set(modules rcc rcc_ex flash flash_ramfunc gpio dma_ex dma pwr pwr_ex cortex)
if(F411_SENSORS)
    list(PREPEND modules adc adc_ex)
elseif(F411_ENCODERS)
    list(PREPEND modules i2c i2c_ex)
else()
    list(PREPEND modules tim tim_ex)
endif()
add_library(STM32_Drivers OBJECT "${common}/system_stm32f4xx.c")
foreach(module IN LISTS modules)
    target_sources(STM32_Drivers PRIVATE "${hal}/Src/stm32f4xx_hal_${module}.c")
endforeach()
target_sources(STM32_Drivers PRIVATE "${hal}/Src/stm32f4xx_hal.c" "${hal}/Src/stm32f4xx_hal_exti.c")
if(F411_SENSORS)
    target_sources(STM32_Drivers PRIVATE "${hal}/Src/stm32f4xx_hal_i2c.c" "${hal}/Src/stm32f4xx_hal_i2c_ex.c")
endif()
if(F411_ENCODERS)
    target_sources(STM32_Drivers PRIVATE "${hal}/Src/stm32f4xx_hal_tim.c" "${hal}/Src/stm32f4xx_hal_tim_ex.c")
endif()
target_sources(STM32_Drivers PRIVATE "${hal}/Src/stm32f4xx_hal_uart.c")
target_link_libraries(STM32_Drivers PUBLIC stm32cubemx)
