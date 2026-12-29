# STM32F411 固件目录

这里维护 04A 的 STM32F411CEU6 裸机固件，目标板为 D22 Rev B。返回[软件工程总览](../README.md)。

**[按模块查看程序开发进度表](../../docs/software/f411_progress.md)** · [项目进展与待办](../../docs/README.md) · [构建记录](../../docs/software/f411_build.md)

**五种镜像均为禁能诊断。** 原有四种保持 TIM1 复位。独立的 `tim1-zero` 只运行 TIM1 内部计数，两个比较值均为零。所有镜像都保持 PA8、PA9 为推挽 GPIO 低输出。串口发送诊断信息，并接入 D29 首版的握手、状态、停止和故障读取响应。运动、改参和清故障命令均未开放。故障复归核心只允许人工确认、双低和重新自检通过，且不会通过串口触发。工程没有电机运行入口。

## 从 main 读起

每个镜像只编译一个 `main()`。默认版和 TIM1 双零版用 [base/main.c](cubemx/base/Src/main.c)，编码器版用 [encoders/main.c](cubemx/encoders/Src/main.c)，采集版和看门狗版用 [sensors/main.c](cubemx/sensors/Src/main.c)。三套入口都按以下顺序调用 [app.c](app/app.c)。

1. `app_early()` 在 HAL 初始化前拉低输出，记录复位原因。
2. CubeMX 初始化 HAL、时钟和本配置的外设。
3. `app_start()` 执行一次自检，按配置启动各模块，最后开启 TIM2 节拍。
4. `while (1)` 每轮调用一次 `app_poll()`，处理停摆检查、外设轮询、串口诊断和可选的看门狗刷新。

TIM2 每 1 ms 独立触发一次[中断](cubemx/base/Src/stm32f4xx_it.c)，在 HAL 处理前后分别调用 `app_tick_begin()` 和 `app_tick_end()`。新增功能时，把实现放到对应层的独立 `.c/.h`，在 [CMakeLists.txt](CMakeLists.txt) 登记源码，由应用层安排调用时机。

## 目录结构

```text
stm32f411/
├── README.md            本页
├── f411.ioc             CubeMX 基础配置，定义芯片、时钟和引脚
├── CMakeLists.txt       主机测试、固件目标和编译选项
├── CMakePresets.json    构建预设和各自的输出路径
├── cmake/
│   ├── arm_gcc.cmake    Cortex-M4 交叉编译工具链
│   └── stm32cubemx.cmake 各配置使用的启动、系统和 HAL 源文件
├── cubemx/              随工程维护的 CubeMX 源码
│   ├── common/          启动汇编、链接脚本、系统初始化和 C 库支持
│   ├── base/            基础版和 TIM1 双零版的初始化、中断和头文件
│   ├── encoders/        编码器版的初始化、中断、头文件和派生配置
│   └── sensors/         采集版和看门狗版的初始化、中断、头文件和派生配置
├── third_party/         CMSIS、STM32F4xx HAL 和 Unity 的源码及许可
├── driver/              外设驱动、采样解码和时基
│   ├── encoder_port.c/h TIM3 与 I²C 外设接入
│   ├── encoder.c/h      霍尔计数与 AS5600 读数状态机
│   ├── sensors.c/h      双 HX711 与 ADC DMA 采集
│   ├── observation.c/h  原码解码、单位换算与样本时效
│   ├── tim1_preload.c/h TIM1 双通道预装载、更新确认与隔离检查
│   └── timebase.h       TIM2 公共节拍周期
├── middleware/          中间件
│   ├── diagnostic.c/h   节拍统计、故障锁存、受限复归与诊断格式
│   ├── diag_protocol.c/h D29 字节流解析、CRC 校验与响应构帧
│   ├── step_log.c/h     固定容量逐拍诊断缓存
│   └── pwm_guard.c/h    双 PWM 互锁与限幅
├── app/                 应用层
│   ├── app.c/h          启动自检、中断调度与主循环任务
│   ├── motion_jog.c/h   单次点动授权、限时撤权与应用层停止入口
│   ├── app_log.h        逐拍缓存的安全读取接口
│   ├── output_safety.c/h 上电禁能、引脚回读、TIM1 双零与故障关断
│   ├── diag_uart.c/h    USART2 快照发送与接收丢弃
│   └── watchdog.c/h     独立看门狗启动、进度检查与刷新
├── tests/               Unity 主机测试
│   ├── test_*.c         测试用例，按功能查下表
│   └── mocks/           仅供主机测试的 HAL 和寄存器头文件
├── tools/
│   ├── prepare_f411.py  准备依赖、核对网表、生成 CubeMX 工程
│   ├── validate_config.py 校验参数与仿真场景契约
│   └── verify_f411.py   检查 ELF 的向量表、内存布局和功能隔离
├── .cubemx/             仅重新生成时使用的本地缓存和日志，Git 忽略
└── build/               构建输出和测试结果，Git 忽略
    ├── host/            主机测试程序
    └── <固件预设>/      每个预设独立存放 ELF、链接映射和中间文件
```

每个模块的 `.c` 和 `.h` 放在同一层。应用层组织驱动和中间件，诊断模块读取驱动提供的采样快照。驱动层只依赖本层、标准库和平台外设接口。采集和诊断共用 [TIM2 节拍定义](driver/timebase.h)。

三套配置共用[启动汇编](cubemx/common/startup_stm32f411xe.s)和[链接脚本](cubemx/common/STM32F411xx_FLASH.ld)。各自的中断处理在 `main.c` 同目录下的 `stm32f4xx_it.c`。

工程已包含全部构建源码，清理 `build/` 后可直接离线重建。修改引脚或外设时，编辑 [f411.ioc](f411.ioc) 和 [prepare_f411.py](tools/prepare_f411.py)，对照[底板网表](../../hardware/base_board/netlist.csv)，再按[更新 CubeMX 源码](../../docs/software/f411_build.md#更新-cubemx-源码)重新生成。脚本会覆盖对应的生成文件，业务代码放在手写模块中。

## 按功能查代码

| 功能 | 实现 | 对应测试 |
|---|---|---|
| 启动自检、TIM2 调度、主循环任务 | [app.c](app/app.c) | [test_app.c](tests/test_app.c) |
| 逐拍缓存读取、故障冻结与覆盖状态 | [app.c](app/app.c)、[app_log.h](app/app_log.h) | [test_app.c](tests/test_app.c) |
| 上电禁能、引脚回读、故障关断 | [output_safety.c](app/output_safety.c) | [test_app.c](tests/test_app.c)、[test_tim1.c](tests/test_tim1.c) |
| 串口快照、逐字节发送、接收丢弃与错误统计 | [diag_uart.c](app/diag_uart.c) | [test_app.c](tests/test_app.c) |
| 看门狗启动、超时判定与主循环喂狗 | [watchdog.c](app/watchdog.c) | [test_app.c](tests/test_app.c) |
| 单次点动授权、限时运行与安全撤权 | [motion_jog.c](app/motion_jog.c)、[app.c](app/app.c) | [test_motion_jog.c](tests/test_motion_jog.c) |
| 节拍统计、首故障锁存、受限复归与串口格式 | [diagnostic.c](middleware/diagnostic.c) | [test_f411.c](tests/test_f411.c) |
| D29 帧同步、长度与版本检查、CRC 校验和响应构帧 | [diag_protocol.c](middleware/diag_protocol.c) | [test_protocol.c](tests/test_protocol.c) |
| 逐拍诊断缓存、环形覆盖与溢出计数 | [step_log.c](middleware/step_log.c)、[app.c](app/app.c) | [test_step_log.c](tests/test_step_log.c) |
| 编码器差分、角度、HX711 补码、ADC 电压换算 | [observation.c](driver/observation.c) | [test_f411.c](tests/test_f411.c) |
| 霍尔计数、测速窗口、AS5600 异步读数 | [encoder.c](driver/encoder.c)、[encoder_port.c](driver/encoder_port.c) | [test_encoder.c](tests/test_encoder.c)、[test_encoder_port.c](tests/test_encoder_port.c) |
| 双 HX711 读帧与 ADC 双通道 DMA | [sensors.c](driver/sensors.c) | [test_sensors.c](tests/test_sensors.c) |
| ADC 固定相位采样 | [sensors.c](driver/sensors.c)、[sensors/f411.ioc](cubemx/sensors/f411.ioc) | [test_sensors.c](tests/test_sensors.c) |
| 参数与场景契约校验 | [validate_config.py](tools/validate_config.py) | `config_schema`、[test_config_validation.py](../../sims/tests/test_config_validation.py) |
| 双 PWM 换向、限幅、停止撤权与故障锁存 | [pwm_guard.c](middleware/pwm_guard.c) | [test_pwm_guard.c](tests/test_pwm_guard.c) |
| TIM1 双零诊断、模拟寄存器换向与故障复位 | [tim1_preload.c](driver/tim1_preload.c)、[output_safety.c](app/output_safety.c) | [test_tim1.c](tests/test_tim1.c) |

[main.h](tests/mocks/main.h) 和 [app_hal.h](tests/mocks/app_hal.h) 只在主机测试中模拟外设。目标机使用 CubeMX 生成的头文件。互锁模块单独交叉编译。所有镜像均不链接互锁入口或非零比较值提交函数。

## 选择构建预设

| Debug / Release | 功能范围 | ELF 文件 |
|---|---|---|
| `debug` / `release` | 基础禁能、时基、只读串口 | `f411_diag.elf` |
| `encoders` / `encoders-release` | 霍尔编码器和 AS5600 | `f411_encoders.elf` |
| `sensors` / `sensors-release` | 双 HX711 和双通道 ADC | `f411_sensors.elf` |
| `watchdog` / `watchdog-release` | 软件启动独立看门狗 IWDG | `f411_watchdog.elf` |
| `tim1-zero` / `tim1-zero-release` | 基础配置加 TIM1 双零诊断，独立于采集和看门狗 | `f411_tim1_zero.elf` |

在本目录运行主机测试需要 GCC、CMake 3.22+ 和 Ninja。构建固件还需要 Python 3.11+ 和 Arm GNU GCC。

```powershell
cmake --preset host
if ($LASTEXITCODE) { throw '配置失败' }
cmake --build --preset host
if ($LASTEXITCODE) { throw '构建失败' }
ctest --preset host --output-on-failure
```

构建并检查默认 Debug 镜像可执行以下命令。其他固件按上表替换预设名和测试目录。

```powershell
cmake --preset debug
if ($LASTEXITCODE) { throw '配置失败' }
cmake --build --preset debug
if ($LASTEXITCODE) { throw '构建失败' }
ctest --test-dir build/debug --output-on-failure
```

以上命令无需连接开发板。串口字段与上板前置条件见[构建记录](../../docs/software/f411_build.md)。
