# STM32F411 固件目录

这里维护 04A 的 STM32F411CEU6 裸机固件，目标板为 D22 Rev B。返回[软件工程总览](../README.md)。第一次读代码建议从 [app/app.c](app/app.c) 开始。

**[按模块查看程序开发进度表](../../docs/software/f411_progress.md)** · [项目进展与待办](../../docs/README.md) · [构建记录](../../docs/software/f411_build.md)

**五种镜像均为禁能诊断。** 原有四种保持 TIM1 复位。独立的 `tim1-zero` 只运行 TIM1 内部计数，两个比较值均为零。所有镜像都保持 PA8、PA9 为推挽 GPIO 低输出。串口只发送诊断信息，接收字节一律丢弃。工程没有电机运行入口。

## 目录结构

```text
stm32f411/
├── README.md            本页
├── f411.ioc             CubeMX 基础配置，定义芯片、时钟和引脚
├── CMakeLists.txt       主机测试、固件目标和编译选项
├── CMakePresets.json    构建预设和各自的输出路径
├── cmake/
│   └── arm_gcc.cmake    Cortex-M4 交叉编译工具链
├── driver/              外设驱动、采样解码和时基
│   ├── encoder_port.c/h TIM3 与 I²C 外设接入
│   ├── encoder.c/h      霍尔计数与 AS5600 读数状态机
│   ├── sensors.c/h      双 HX711 与 ADC DMA 采集
│   ├── observation.c/h  原码解码、单位换算与样本时效
│   ├── tim1_preload.c/h TIM1 双通道预装载、更新确认与隔离检查
│   └── timebase.h       TIM2 公共节拍周期
├── middleware/          中间件
│   ├── diagnostic.c/h   节拍统计、故障锁存与诊断格式
│   └── pwm_guard.c/h    双 PWM 互锁与限幅
├── app/                 应用层
│   └── app.c/h          启动、中断调度、主循环和看门狗
├── tests/               Unity 主机测试
│   ├── test_*.c         测试用例，按功能查下表
│   └── mocks/           仅供主机测试的 HAL 和寄存器头文件
├── tools/
│   ├── prepare_f411.py  准备依赖、核对网表、生成 CubeMX 工程
│   └── verify_f411.py   检查 ELF 的向量表、内存布局和功能隔离
└── build/               本地生成，Git 忽略
    ├── mx/              依赖缓存、CubeMX 生成副本及日志
    ├── host/            主机测试程序
    └── <固件预设>/      每个预设独立存放 ELF、链接映射和中间文件
```

每个模块的 `.c` 和 `.h` 放在同一层。应用层组织驱动和中间件，诊断模块读取驱动提供的采样快照。驱动层只依赖本层、标准库和平台外设接口。采集和诊断共用 [TIM2 节拍定义](driver/timebase.h)。

基础配置和生成脚本都在版本库中。修改引脚或外设时，从 [f411.ioc](f411.ioc) 和 [prepare_f411.py](tools/prepare_f411.py) 入手，对照[底板网表](../../hardware/base_board/netlist.csv)。重新生成会替换 `build/mx/` 下的工程副本。

## 按功能查代码

| 功能 | 实现 | 对应测试 |
|---|---|---|
| 上电禁能、TIM2 中断、主循环、故障关断、看门狗 | [app.c](app/app.c) | [test_app.c](tests/test_app.c) |
| 节拍统计、首故障锁存、串口格式 | [diagnostic.c](middleware/diagnostic.c) | [test_f411.c](tests/test_f411.c) |
| 编码器差分、角度、HX711 补码、ADC 电压换算 | [observation.c](driver/observation.c) | [test_f411.c](tests/test_f411.c) |
| 霍尔计数、测速窗口、AS5600 异步读数 | [encoder.c](driver/encoder.c)、[encoder_port.c](driver/encoder_port.c) | [test_encoder.c](tests/test_encoder.c)、[test_encoder_port.c](tests/test_encoder_port.c) |
| 双 HX711 读帧与 ADC 双通道 DMA | [sensors.c](driver/sensors.c) | [test_sensors.c](tests/test_sensors.c) |
| 双 PWM 换向、限幅、停止撤权与故障锁存 | [pwm_guard.c](middleware/pwm_guard.c) | [test_pwm_guard.c](tests/test_pwm_guard.c) |
| TIM1 双零诊断、模拟寄存器换向与故障复位 | [tim1_preload.c](driver/tim1_preload.c)、[app.c](app/app.c) | [test_tim1.c](tests/test_tim1.c) |

[main.h](tests/mocks/main.h) 和 [app_hal.h](tests/mocks/app_hal.h) 只在主机测试中模拟外设。目标机使用 CubeMX 生成的头文件。互锁模块单独交叉编译。所有镜像均不链接互锁入口或非零比较值提交函数。

## 选择构建预设

| Debug / Release | 功能范围 | ELF 文件 |
|---|---|---|
| `debug` / `release` | 基础禁能、时基、只读串口 | `f411_diag.elf` |
| `encoders` / `encoders-release` | 霍尔编码器和 AS5600 | `f411_encoders.elf` |
| `sensors` / `sensors-release` | 双 HX711 和双通道 ADC | `f411_sensors.elf` |
| `watchdog` / `watchdog-release` | 软件启动独立看门狗 IWDG | `f411_watchdog.elf` |
| `tim1-zero` / `tim1-zero-release` | 基础配置加 TIM1 双零诊断，独立于采集和看门狗 | `f411_tim1_zero.elf` |

只跑主机测试时，在本目录使用 PowerShell 执行以下命令。需要 Python 3.11+、GCC、CMake 和 Ninja。首次准备会下载并校验 Unity，已有缓存时可跳过第一步。

```powershell
python -X utf8 -B tools/prepare_f411.py --fetch --host-only
if ($LASTEXITCODE) { throw '测试依赖准备失败' }
cmake --preset host
if ($LASTEXITCODE) { throw '配置失败' }
cmake --build --preset host
if ($LASTEXITCODE) { throw '构建失败' }
ctest --preset host --output-on-failure
```

主机测试无需连接开发板。固件生成、各预设的构建命令、串口字段与上板前置条件见[构建记录](../../docs/software/f411_build.md)。
