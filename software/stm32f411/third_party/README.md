# F411 工程依赖

本目录只保留当前 Arm GNU GCC 固件和主机测试需要的库文件。版本和下载校验值见[准备脚本](../tools/prepare_f411.py)。日常构建直接使用这些文件。

| 目录 | 上游与版本 | 许可 |
|---|---|---|
| [CMSIS/Include](CMSIS/Include/) | [STM32CubeF4 v1.28.3](https://github.com/STMicroelectronics/STM32CubeF4/tree/v1.28.3/Drivers/CMSIS/Include) 的 Cortex-M4 核心头文件 | [Apache-2.0](CMSIS/Device/ST/STM32F4xx/LICENSE.md) |
| [CMSIS/Device/ST/STM32F4xx](CMSIS/Device/ST/STM32F4xx/) | [cmsis_device_f4 3c77349](https://github.com/STMicroelectronics/cmsis_device_f4/tree/3c77349ce04c8af401454cc51f85ea9a50e34fc1) | [Apache-2.0](CMSIS/Device/ST/STM32F4xx/LICENSE.md) |
| [STM32F4xx_HAL_Driver](STM32F4xx_HAL_Driver/) | [stm32f4xx-hal-driver b6f0ed3](https://github.com/STMicroelectronics/stm32f4xx-hal-driver/tree/b6f0ed3829f3829eb358a2e7417d80bba1a42db7)，含独立看门狗 | [BSD-3-Clause](STM32F4xx_HAL_Driver/LICENSE.md) |
| [unity](unity/) | [ThrowTheSwitch Unity v2.6.1](https://github.com/ThrowTheSwitch/Unity/tree/v2.6.1)，仅主机测试使用 | [MIT](unity/LICENSE.txt) |

更新库时先核对上游版本和许可。运行 `python -B tools/prepare_f411.py --fetch` 可在本地 `.cubemx/STM32Cube/Repository/STM32Cube_FW_F4_V1.28.3/Drivers/` 展开锁定版本的 ST 文件，按相对路径核对或补充本目录的源码。单独执行 `--fetch --host-only` 会从锁定版本恢复 Unity 文件。更新后运行[完整构建与测试](../../../docs/software/f411_build.md)。
