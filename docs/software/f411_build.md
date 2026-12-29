# 04A 禁能诊断固件构建与复核

原始验证于 2026-12-21 基于 `9724294` 和当时工作区改动完成，目标为 D22 Rev B、STM32F411CEU6。默认镜像 `04A-diag-2` 保持传感器输入高阻，`04A-enc-2` 启用双编码器，`04A-sensors-2` 增加双 HX711 与双通道 ADC，`04A-watchdog-1` 在采集配置上增加独立看门狗。上述四种保持 TIM1 复位。独立镜像 `04A-tim1-zero-1` 仅启动 TIM1 内部计数，保持双零。五种镜像均保持 PA8/PA9 低输出。当前只放行离线工作。[04A 计划](plan_step6.md)和 [03C 装配](../hardware/plan_step3.md)的板级签入均未完成。**不连接 ST-Link 或电机即可执行下列全部命令。**

## 从空目录复现

在仓库根目录打开 PowerShell。将 CMake 3.22+、Ninja、宿主 GCC、Arm GNU GCC 和 Python 3.11+ 加入 PATH。工程自带启动、链接、初始化、HAL、CMSIS 和 Unity 文件。常规构建无需网络、CubeMX 或已有缓存，可从空的 `build/` 开始。仅运行主机测试时只需 CMake、Ninja 和宿主 GCC。

```powershell
Set-Location software/stm32f411
foreach ($mode in 'host','debug','release') {
    cmake --preset $mode
    if ($LASTEXITCODE) { throw '配置失败' }
    cmake --build --preset $mode
    if ($LASTEXITCODE) { throw '编译失败' }
    ctest --test-dir build/$mode --output-on-failure
    if ($LASTEXITCODE) { throw '验证失败' }
    cmake --build --preset $mode
    if ($LASTEXITCODE) { throw '增量构建失败' }
}
```

[CMake 源码清单](../../software/stm32f411/cmake/stm32cubemx.cmake)按配置选择 [cubemx](../../software/stm32f411/cubemx/) 中的初始化和中断文件。所有配置共用 [GCC 启动汇编](../../software/stm32f411/cubemx/common/startup_stm32f411xe.s) 和[链接脚本](../../software/stm32f411/cubemx/common/STM32F411xx_FLASH.ld)。按 ST 模板说明，导出链接脚本时移除 GCC 10 不支持的 `(READONLY)`。CMake 直接以 `-T` 引用该文件。Flash 起址 0x08000000，容量 512 KiB，SRAM 128 KiB，未预留引导区。实际板如有引导程序，先重新确定地址与向量表。

[应用](../../software/stm32f411/app/app.c)、[调度](../../software/stm32f411/middleware/diagnostic.c)和主机测试采用 C99。CubeMX 6.19 生成目标单独采用 C11。统一使用 `-Wall -Wextra -Werror`。诊断不构建未用的 Flash 扩展擦写模块。配置时由 Python 检查生成输入摘要、[17 个网表信号](../../hardware/base_board/netlist.csv)和对应的采集初始化。构建不触发下载、烧录或调试。

### 应用分模块复核

2026-12-28 在 `5aff5de` 基础上拆分应用层并接入禁能协议，重新生成三套 [main.c 入口](../../software/stm32f411/README.md#从-main-读起)。主机默认配置通过当时记录的 36 组 CTest。该段保留为历史记录。新增的 [uart_busy](../../software/stm32f411/tests/test_app.c) 验证发送忙时仍可推进主循环并刷新看门狗，恢复发送后首帧包含接收丢弃和错误计数。[protocol_commands](../../software/stm32f411/tests/test_app.c) 通过模拟 USART2 验证握手、状态、停止、故障读取、重复停止和未知命令响应。

五种禁能固件的 Debug 和 Release 均清洁构建并通过 ELF 检查。用 `arm-none-eabi-objdump -d --disassemble=main` 核对十个入口，均先调用 `app_early()` 再初始化 HAL，外设就绪后只调用一次 `app_start()`，循环回跳至 `app_poll()`。仅看门狗配置链接看门狗模块。未烧录或上板，实际中断耗时及关断延迟仍待实测。

### 2026-12-28 故障复归离线复核

新增 [`diag_recovery_request()`](../../software/stm32f411/middleware/diagnostic.c) 作为故障状态机的复归核心。函数只接受显式人工确认、双路输出已回低且静态自检通过的请求，接受后把状态置为 `SELF_TEST`，调用者仍须再次执行 `diag_start()` 才能回到 `STANDBY`。故障码、首次故障时间和原有统计不会被清除，拒绝条件也不会改变故障状态。D29 首版通信仍不提供清故障命令。协议解析、USART2 轮询接收及四类禁能命令分发已接入应用层，主机模拟覆盖其响应。

主机执行 `cmake --build --preset host --clean-first` 后，`ctest --preset host --output-on-failure` 通过 36/36 组测试。`test_f411` 由 10 项增至 11 项，新增用例覆盖输出非低、自检失败、成功复归、重复请求和首故障保持。新增 `test_protocol` 的 3 项测试覆盖正常帧、长度或 CRC 或版本错误恢复以及响应容量边界。协议解析器已接入 USART2 命令分发，主机模拟覆盖握手、状态、停止和故障读取。随后已重新构建五种镜像的 Debug、Release 版本，十个 `verify_elf` 均通过。真实 UART 电平、6ULL 联调、烧录和上板仍未进行。

本次镜像以此表为准。可加载内容用 `arm-none-eabi-objcopy -O binary` 提取，RAM 计入对齐和 4096 B 预留栈。下文各阶段表格保留拆分前的验证记录。

| 预设 | 镜像（B） | RAM（B） | 可加载二进制 SHA-256 |
|---|---:|---:|---|
| debug | 15728 | 17672 | `082571C46F0C2DE773B51FFE18BCCF049567649B684924898A7E83148C10D8C6` |
| release | 10440 | 17680 | `86AC5580CDD12CD8B7A44D7D68C53F5ECB537860DC7438830D33D43622F8AD9D` |
| encoders | 28752 | 18464 | `DE3A320E8C3F302BEC5996AB493B9BF8722DBD6B684D89BA2BA18C0670FB744C` |
| encoders-release | 18428 | 18464 | `F78D66BFAC73480BF5A79302EE1A543D9D09012DAD969F9AB75D86BD0B7299C7` |
| sensors | 37788 | 19208 | `9B0007A42CE13E69E7D3A3DE4E76B7E4BB26457616B6DF395AF22752705146DB` |
| sensors-release | 24664 | 19216 | `45FDCE958E9293B7C55090F805457847A04CE7F292A4268B4656F5B2A41564CA` |
| watchdog | 38468 | 19232 | `E2A491B704D67FEA905237CB6A1C3493788514C0930C750ECEC552C15CED6D84` |
| watchdog-release | 25180 | 19240 | `E5EF5A70C3A986B15EBCB31739A169841D11FEA93375FD96B34A3C300CE922CC` |
| tim1-zero | 17012 | 17688 | `A49D5559B76B5AA6DC5CE7FCC90BF1AECE30FFAC5A90FA715845DD42FDC41A7D` |
| tim1-zero-release | 11708 | 17696 | `24DF82DD75F993DF471CE9CA13D3C8BE6A3646B9805219F19FC4EC319D5F07C0` |

### 2026-12-22 源码归位复核

重新生成三套外设配置后，从空的 `build/` 构建主机测试和五种固件的 Debug、Release 版本。33 组主机测试和 10 次 ELF 检查全部通过，编译及链接零警告。二次构建均无待执行任务。用 `arm-none-eabi-objcopy -O binary` 提取的 10 份镜像，其 SHA-256 与迁移前的 ELF 提取结果及下方记录逐一一致。

核对 `compile_commands.json`、`ninja -t deps` 和链接参数，源码、头文件及链接脚本均未引用 `build/` 或 `.cubemx/` 中的文件。另将 Git 可见的工程文件和板级网表复制到无缓存临时目录，统一为 LF 换行。复测 `host`、`debug`、`encoders` 和 `watchdog-release` 通过，三个固件的可加载内容与原目录一致。修改临时副本的基础 .ioc 后，CMake 如期拒绝使用过期配置。仅验证离线构建，未烧录或上板。

### 2026-12-29 新离线流程复核

按根目录 README 和本页的最新步骤重新执行，未连接 ST-Link、开发板或电机。

- `python -B hardware/base_board/validate_design.py` 通过，D22 检查为 57 个封装、38 条已布线网络、169 个焊盘、246 段走线和 69 个过孔。
- `python -B -m pytest sims/tests -q` 通过 145 项，存在 2 条第三方 pytest 插件弃用警告。
- `python -B -m sims.host.rig_check` 完成离线回放，3913 ms、45.004°、每通道 313 个样本、17 个接触样本。
- `host` 使用 `--clean-first` 重建并通过 41/41 个 CTest，随后增量构建无待编译项。
- `debug`、`release`、`encoders`、`encoders-release`、`sensors`、`sensors-release`、`watchdog`、`watchdog-release`、`tim1-zero` 和 `tim1-zero-release` 均通过配置、构建、`verify_elf` 和增量构建。

本次仍只完成离线验证，未烧录、未接线、未上电，也未进行真实 UART 或 6ULL 联调。

## 更新 CubeMX 源码

修改 [f411.ioc](../../software/stm32f411/f411.ioc) 或[生成脚本](../../software/stm32f411/tools/prepare_f411.py)后，在 `software/stm32f411/` 按顺序更新三套配置。`$env:CUBEMX_HOME` 指向含 `STM32CubeMX.exe` 和 `jre/bin/java.exe` 的安装目录。

```powershell
python -X utf8 -B tools/prepare_f411.py --fetch --cube "$env:CUBEMX_HOME"
if ($LASTEXITCODE) { throw '基础配置生成失败' }
python -X utf8 -B tools/prepare_f411.py --encoders --cube "$env:CUBEMX_HOME"
if ($LASTEXITCODE) { throw '编码器配置生成失败' }
python -X utf8 -B tools/prepare_f411.py --sensors --cube "$env:CUBEMX_HOME"
if ($LASTEXITCODE) { throw '采集配置生成失败' }
```

- 首次 `--fetch` 下载并校验 STM32CubeF4 v1.28.3 的生成依赖，已有缓存可省略。临时工程、下载缓存和 `generate*.log` 隔离在本地 `.cubemx/`。仅对生成进程设置 Java 用户目录和本地解析表。
- 基础配置导出 `cubemx/common/` 和 `cubemx/base/`。派生配置核对共用文件后分别更新 `encoders/` 和 `sensors/`。脚本只在用户区接入应用和中断入口，保留用户区 3 中的循环右花括号。各目录的 `config.sha256` 记录基础配置和脚本的联合摘要，统一换行后计算。检查生成差异并重新构建对应镜像。
- [third_party](../../software/stm32f411/third_party/) 保存本工程所用的库文件。重新生成外设代码不会替换这些库。增减外设时同步核对所需 HAL 文件和 CMake 源码清单。

## 默认镜像的离线证据

| 检查 | 本次结果 |
|---|---|
| 工具 | CubeMX 6.19.0-RC3、DB 6.0.190、STM32CubeF4 1.28.3、HAL 1.8.5、Arm GNU GCC 10.3.1、CMake 4.1.0、Ninja 1.13.1、MinGW GCC 8.1.0、Python 3.13.7 |
| 编译 | Debug、Release 清洁构建零错误零警告，二次 Ninja 无工作。应用采用 Cortex-M4、Thumb、FPv4-SP-D16、硬浮点 ABI。ELF 和 map 在 `build/<预设>/f411_diag.{elf,map}` |
| Debug | Flash 12,932 B，RAM 4,744 B，含预留栈 4,096 B，BSS 末端距栈底 126,332 B |
| Release | Flash 8,640 B，RAM 4,744 B，含预留栈 4,096 B，BSS 末端距栈底 126,328 B |
| [镜像检查](../../software/stm32f411/tools/verify_f411.py) | 初始栈顶 0x20020000。核对向量表、复位、SysTick、TIM2 中断入口、应用符号及禁用的分配与 PWM 启动函数。链接空间为静态预算，运行栈高水位待测 |
| [主机测试](../../software/stm32f411/tests/test_f411.c) | 基础组 Unity 10 项通过。另有双编码器逻辑 9 项和模拟 HAL 1 项，下文单列。合成 60,000 拍、15,000 次空外环，覆盖 TIM5 回绕、迟拍、停摆、超期、首故障保持、诊断长度、双角度过零、磁场状态、双 HX711 符号与缺样、ADC 码值换算。合成时长不代表实机连续运行 |
| 原有回归 | 底板 169 焊盘检查通过，pytest 145 项通过，anyio 与 dash 各有一条插件弃用警告。按压仿真 3913 ms，终点 45.004°，每路 313 个样本，接触样本 17 个 |

下表及后续各表均以 `arm-none-eabi-objcopy -O binary` 提取的可加载内容计算 SHA-256，带调试路径的完整 ELF 不参与比较。

| 配置 | 固件二进制 SHA-256 |
|---|---|
| Debug | `B87498878F01EC26F9E8DEC28A28F5A3C1ACFA42620E6260A65E0920D7141554` |
| Release | `B46BF4C3B11F141BA125931A169B9C6224A214048CC0C2E4102AAF43F4CB8012` |

首次试跑曾因 CubeMX 更新插件索引超时。准备脚本现为生成进程单独指定仅含 localhost 的解析表，依赖由前面的下载步骤准备。生成日志仍有 ST 在线服务不可达和可选虚拟引脚 `VP_RIF_VS_RIF1` 不适用于 F411 的提示。已核对生成的 HSE、PLL、GPIO、TIM2、TIM5 与 USART2 设置。上表零警告仅指编译和链接。

## 默认镜像的无动力检查点

1. 预期上电靠板载下拉，进入 main 后第一步锁住 TIM1 复位，先将 PA8/PA9、PB0/PB12 的锁存位置低再设为输出。始终不切 PWM 复用。其他传感器脚保持模拟高阻。JP17、JP18 的使能不受软件控制。冷启动、复位和调试暂停均须在 JP17、JP18 断开、电机和功率级断开的条件下实测 J10.7、J10.8。
2. 按 25 MHz HSE、PLL 25/200/2、Scale 1、Flash 3 WS 配置，预期 HCLK 100 MHz、PCLK1 50 MHz。TIM5 计数单位 1 µs，TIM2 每 1 ms 中断。实物晶振和供电范围待核。若 HAL 时钟初始化失败，应用不会进入诊断循环，查 Error_Handler、RCC 和晶振。运行时 HSE 丢失由 CSS 触发 NMI，当前进入默认停机循环，串口不会继续上报。
3. J15 电平核实后按 115200、8N1 接收。主循环启动及约每秒输出一行，含 fw、reset（RCC_CSR 位 31–25 原位十六进制）、state、fault、fault_us、ticks、outer、jitter_us、work_us、gaps、overruns、rx_drop、rx_err 和 motion=disabled。接收数据只读出并丢弃，计数以字节和错误状态观察次数为单位。没有 04C 帧解析、授权或运动入口。
4. state 的 0、1、2 依次为自检、禁能待机、故障。fault 的 0–4 依次为无故障、初始化失败、引脚或复位状态异常、节拍中断、处理超期。首故障保持至复位。jitter_us 是相邻入口间隔相对 1,000 µs 的最大绝对偏差，work_us 只覆盖中断用户区两次取时之间的代码。gaps 统计间隔至少两拍的事件。两拍判据仅用于诊断停摆，尚未设定运动保护阈值。需用外部仪器复核实际周期、完整中断时长、丢拍和关断延时。
5. [观测换算](../../software/stm32f411/driver/observation.c)供下述独立诊断和主机测试使用。总线异常恢复、实际采集、量程、方向、标定、看门狗、换向互锁、断链和带载时序尚未验收。未满足 [04A.8 前置条件](../common/acceptance.md)。

## 04A.4 双编码器诊断

**此镜像会使用 PA6、PA7、PB8 和 PB9。** 首次冷启动、复位和 SWD 检查使用默认镜像。独立镜像须等 04A.3 和接口电平验收完成，核对核心板可选 Flash、J13 的编码器输出幅值、J14 上拉与共地后才可上板。继续断开电机、功率级和 JP17、JP18。两个镜像均无运动入口。

### 离线构建

在 `software/stm32f411/` 执行。

```powershell
foreach ($mode in 'host','encoders','encoders-release') {
    cmake --preset $mode
    if ($LASTEXITCODE) { throw '配置失败' }
    cmake --build --preset $mode
    if ($LASTEXITCODE) { throw '构建失败' }
    ctest --test-dir build/$mode --output-on-failure
    if ($LASTEXITCODE) { throw '验证失败' }
}
```

[准备脚本](../../software/stm32f411/tools/prepare_f411.py)从同一份 f411.ioc 派生诊断副本，只增加 TIM3、I²C1 和对应中断。对应源码在 [cubemx/encoders](../../software/stm32f411/cubemx/encoders/)。两种编码器预设各自生成 `build/<预设>/f411_encoders.elf` 和 `f411_diag.map`，不覆盖默认固件。

| 预设 | Flash | RAM（含 4096 B 预留栈） | 可加载二进制 SHA-256 |
|---|---:|---:|---|
| encoders | 25,928 B | 5,536 B | `BC9194C03C065D01901CC90FC4AE678BDBEC5E135E51E33A1768A0855062B026` |
| encoders-release | 16,628 B | 5,536 B | `2989D195531044465698329FBBBA52B40C4145CF904F83F09DBE75D635CD4A42` |

编码器镜像与 04A.5 共用串口字段格式化函数，上表已更新为本轮结果。默认二进制与上表默认版本一致。独立镜像额外核对 I²C1 事件和错误向量，默认镜像禁止链接编码器采集入口。均未烧录。

### 采集与读数

- [外设接入](../../software/stm32f411/driver/encoder_port.c)用 TIM3 的 TI12 编码器模式采集 PA6/PA7，每 1 ms 在 TIM2 中断内取 16 位计数。第一拍建立基准。按 65536 取最短差，恰好半圈、时间异常或累计溢出时丢弃该次增量并重建窗口。当前实机配置只排除模差歧义，物理增量上限、方向和滤波仍待标定。计数不变无法区分断线与静止。
- PB8/PB9 使用 I²C1、AF4 开漏、外部上拉，预期 100 kHz。中断优先级为 2，低于 TIM2 的 1。主循环用地址 0x36 从寄存器 0x0B 连读三个字节，完整帧才更新观测。仅调用 HAL 时左移地址。主循环发布和读回快照时短暂屏蔽中断。TIM2 不轮询 I²C。
- [采集逻辑](../../software/stm32f411/driver/encoder.c)试用 4 ms 读周期、2 ms 软件超时、8 ms 样本年龄上限。年龄从读请求开始计算。主循环处理完成事件时判定是否超时，实际耗时还受主循环延迟和 HAL 启动等待影响。失败先使旧值无效，再重置外设。连续三次失败后停止读取至复位，霍尔仍计数。磁场异常保留原码和状态并标无效，不累计为总线失败。以上均为诊断配置，不能用作运动保护阈值。

串口同为 115200、8N1。每 100 ms 报告一组两行快照，第一行沿用默认格式，第二行见下表。两行缓冲总计 704 B，按上限估算占用 7,040 B/s。仅供手转监视，不覆盖每拍记录。

| 字段 | 含义 |
|---|---|
| enc_us、hall、sum | TIM5 拍时刻（µs）、TIM3 原码、从首拍起累计的有效计数差。rejected 增加后不能用累计值还原完整行程 |
| d1、us1、d8、us8 | 单拍和最近最多八拍的计数差与实际时间（µs）。输出轴速度为 Δcount × 2π × 10⁶ / (2464 × Δt_us)。时间为零时无速度值 |
| hall_ok、rejected | 本拍增量有效标记与拒收累计次数 |
| as_raw、status、as_us、seq、as_ok | 12 位角度原码、磁场状态十进制值、读请求时刻（µs）、完整帧序号、可用标记。无效时不得将历史原码当作当前反馈。机械零位与方向尚未标定 |
| last_err、errors、streak | 最近总线错误、累计次数和连续次数。0 为无错误，2 为 NACK，3 为总线忙或错误，4 为超时，5 为数据异常。恢复后保留最近错误 |

### 合成证据与实测边界

[9 项逻辑测试](../../software/stm32f411/tests/test_encoder.c)与 [1 项模拟 HAL 测试](../../software/stm32f411/tests/test_encoder_port.c)覆盖时间和计数回绕、匀速、反向、停转、无效帧、磁铁异常、过期、迟到、总线占用、失败上限与双通道独立性。测试替身只用于主机，未验证真实中断时序和电气恢复。

合成匀速每 4 ms 走一个计数时，单拍差分在 0 和约 2.550 rad/s 之间跳变，满八拍窗口约 0.638 rad/s。每拍正一计数直接改为负一计数，八拍均值第 4 拍过零，停转后最多 8 拍归零。未选择闭环测速方案。后续须手转核对每圈计数、磁铁方向、机械零位和过零，并用示波器复测总线异常时的节拍和双低波形。

## 04A.5 双 HX711 与 ADC 诊断

**本镜像会驱动 PB0、PB12 的读数时钟。** 上板前须通过 04A.3、编码器接口和电平核查。保持电机、功率级、JP17、JP18 断开。分别核实 J11、J12 的模拟电源 5 V、数字电源 3.3 V 及 DT 幅值。R_IS、L_IS 的 1 kΩ 和 100 nF 只起滤波作用，先隔离 MCU 测量反馈范围，必要时加分压或限幅。未确认安全范围前不得接入 PA5、PA1。

### 构建与复核

在 `software/stm32f411/` 执行。采集配置已包含编码器，看门狗镜像复用该配置。

```powershell
foreach ($mode in 'host','sensors','sensors-release') {
    cmake --preset $mode
    if ($LASTEXITCODE) { throw '配置失败' }
    cmake --build --preset $mode --clean-first
    if ($LASTEXITCODE) { throw '构建失败' }
    ctest --test-dir build/$mode --output-on-failure
    if ($LASTEXITCODE) { throw '验证失败' }
}
```

源码位于 [cubemx/sensors](../../software/stm32f411/cubemx/sensors/)，产物为 `build/<预设>/f411_sensors.elf` 和同目录下的 `f411_diag.map`。CubeMX 6.19 在 `.cubemx/generate_sensors.log` 中提示 DMA 参数 `Id (ADC1) currently not set`。已核对生成的 main、MSP 和中断源文件。[准备脚本](../../software/stm32f411/tools/prepare_f411.py)会在生成和 CMake 配置时检查 DMA 初始化顺序、ADC 扫描配置、DMA 映射和中断调用。编译与链接零警告仅指构建阶段。

| 预设 | Flash | RAM（含 4096 B 预留栈） | 可加载二进制 SHA-256 |
|---|---:|---:|---|
| sensors | 34,684 B | 6,280 B | `8D2493904E1BE1FABAE1DCD96C6C5B21416738EEEF0ACA53EABD5BB794EA0366` |
| sensors-release | 22,736 B | 6,288 B | `C60B73D83639BA6207E34D6BAE1F0AB5CAEC0F9EF647E7CEF6683AF9E1B82EBE` |

采集和看门狗镜像额外检查 EXTI1、EXTI15_10、ADC、DMA2 Stream0 向量及四个强回调符号。默认和双编码器镜像禁止链接采集入口。

### 采样与故障处理

- [双 HX711](../../software/stm32f411/driver/sensors.c)分别在 PB1、PB13 下降沿锁存 TIM5 时间，仅屏蔽本路 EXTI。启动时 DT 已低则取首次观察时刻。主循环逐路读 24 位补码，第 25 个时钟选择下次 A128，读完清除本路数据位的挂起标志。每个时钟仅在高电平附近屏蔽中断，低电平允许抢占。DT 状态异常、高电平计时达到 50 µs 或读帧超龄均判为无效，保留旧原码和序号。超过 250 ms 无就绪事件，每次断流仅计一次超时，下次成功读数恢复。DT 无内部上拉，悬空时可能出现伪边沿，软件超时无法证明接线完好。
- TIM2 每 1 ms 通过 CH2 比较事件在节拍起点后 20 µs 触发 ADC1。PCLK2 ÷4 得 25 MHz，12 位、144 周期采样，顺序为 PA5 的 R_IS、PA1 的 L_IS，PA4 不参与。两个通道依次转换，时间戳回推到比较事件。TIM2 内部固定相位已通过测试，实际 PWM 边沿关系待断开功率级后测量。
- DMA2 Stream0 Channel0 循环写四个半字。半传输和全传输回调交替提交一对完整原码，下一拍锁存。DMA 余量、半区、序号、节拍挂起、回调时延或码值异常以及 ADC/DMA 报错均使该通道对失效，错误保持至复位。快照年龄超过 2 ms 时无效。有效位仅表示时序和格式合格，满量程码仍可能代表饱和。

### 串口读数与测试

115200、8N1，每 100 ms 一组三行，前两行沿用编码器格式。第三行如下。三行缓冲总计 1,120 B，按容量上限为 11,200 B/s，线路理论容量为 11,520 B/s。串口只提供抽样监视，不保存全部测力帧或每拍 ADC 数据。比较序号判断是否更新，无效或重复数据不能作为新样本。

| 字段 | 含义 |
|---|---|
| e5、t5、n5、dt5、ok5 | E5 有符号原码、就绪时刻（µs）、成功帧序号、连续有效帧间隔（µs）、有效位。首帧及恢复首帧间隔为 0 |
| err5、to5、hi5 | E5 拒收次数、断流次数、测得的最大时钟高电平计时（µs，含 GPIO 调用开销） |
| e6、t6、n6、dt6、ok6、err6、to6、hi6 | E6 对应的独立读数和计数 |
| adc_us、adc_n、r、l | 触发拍入口时刻（µs）、序号、R_IS 与 L_IS 的 12 位原码 |
| r_nom_mv、l_nom_mv、adc_ok、adc_err | 按标称 3300 mV × 原码 / 4095 四舍五入的电压、成对有效位和错误次数。未测参考电压，未换算安培 |

[新增 9 项主机测试](../../software/stm32f411/tests/test_sensors.c)覆盖启动拒绝、双路同时就绪、回绕、12.5 ms 和 100 ms 间隔、卡低、过长时钟、断流恢复、串口容量、ADC 成对交接和过期。分别用独立进程注入 DMA 错误、余量异常、半区错位、节拍挂起、回调迟到和码值越界。截至 04A.5 共 11 组 CTest、29 项 Unity 通过。

仍须用仪器检查时钟高电平和真实采样率，分别对 E5、E6 去皮并标定，用两路不同的已知安全电压检查扫描顺序、偏置、噪声和饱和。按[实测清单](plan_step6.md#04a5-观测通道)记录结果，带电比例留至 04A.8。当前未烧录，未完成这些实测。

## 04A.6 双 PWM 互锁离线验证

[互锁模块](../../software/stm32f411/middleware/pwm_guard.c)按 100 MHz、ARR=4999 计算预期的 RPWM、LPWM 比较计数和主输出许可。它没有外设访问，也没有接入串口。ARM 构建将它单独编译为对象文件。[ELF 检查](../../software/stm32f411/tools/verify_f411.py)拒绝五种禁能镜像链接互锁入口、非零提交函数 `tim1_preload_stage` 或 HAL 的 PWM 启动函数。

| 输入与条件 | 模型行为 |
|---|---|
| 冷启动或正常停止 | 处于待机，主输出许可为假，比较值双零。测试显式模拟上层单次授权，再次授权前不能续跑。缺失或无效限值触发故障 |
| 首次许可、非零转零或换向 | 立即撤销输出，发出新一轮双零请求。仅接受本轮序号的生效确认，确认当拍开始计算全低时间。等待期间拒绝超时回执，保持期间每拍检查确认序号和双低状态 |
| 全低时间已满 | 只采用当拍请求。正向使用 RPWM，反向使用 LPWM。幅值按归一化占空比乘 5000 向下取整，限制最大计数及上升斜率。按实际微秒间隔折算增长量，单拍最多增长 1 ms 的额度。减小幅值或停机立即执行 |
| 异常 | 节拍丢失、授权到期、断链、旧命令、无效反馈、超速、行程越界、非法占空比和双零确认异常均撤销许可、清零并锁存首故障与时间。停止和重连不能清除故障。当前没有清故障入口 |

许可时长包含等待和换向。命令年龄不得大于本轮许可已用时间，重启或重连后的会话和序号校验仍由后续 04C 负责。时钟取 32 位微秒差，需持续调度。模块只能在调用时判定超时，主循环或中断完全停摆时仍需独立看门狗与硬件断能。

在 `software/stm32f411/` 按上文准备好主机依赖后复测。

```powershell
cmake --preset host
if ($LASTEXITCODE) { throw '配置失败' }
cmake --build --preset host
if ($LASTEXITCODE) { throw '编译失败' }
ctest --preset host -R pwm_guard -V
if ($LASTEXITCODE) { throw '互锁测试失败' }
```

[24 项互锁测试](../../software/stm32f411/tests/test_pwm_guard.c)在常规主机构建与 GCC `-O2` 下均通过。模拟更新相对控制拍偏移 1–50 µs，覆盖正反两种初始方向和 1%、20%、100% 三档请求，共 300 组换向。检查比较值互斥、双零保持和反向恢复。另测计时及序号回绕、旧回执、引脚未回低、旧命令跨授权和保护条件失效。测试采用的 1500 µs 保持时间等数值仅用于合成输入，未批准用于实板。

提交 `cbcf3bc` 时共 12 组 CTest、53 项 Unity 通过。Release 互锁对象的代码段为 760 B，静态数据和 BSS 均为 0 B，实例由调用者持有。最新回归结果见 [TIM1 双零诊断](#04a6-tim1-双零诊断)。

**尚待实测**。后续须验证 TIM1 主输出关断、预装载值在更新事件后生效、两路引脚真实电平、故障至双低延时和看门狗复位。写入预装载寄存器不能单独作为生效确认。保持 JP17、JP18 断开并隔离功率级，按[04A.6 清单](plan_step6.md#04a6-双-pwm-与故障状态机)核验，首次点动仍限 04A.8。

## 04A.6 独立看门狗与故障关断

**仅 `watchdog` 和 `watchdog-release` 软件启动 IWDG。** 该镜像包含双编码器、双 HX711 和 ADC，沿用 04A.4、04A.5 的全部电气前置条件。首次 SWD、单步、冷启动和复位检查仍用默认镜像。IWDG 软件启动后只能通过复位停止，调试暂停可能触发复位。须先核实选项字节为软件启动模式，固件不修改选项字节。硬件启动模式下即使程序拒绝软件初始化，看门狗也可能已在运行。

在 `software/stm32f411/` 执行。复用采集配置，从工程内编译 [IWDG 驱动](../../software/stm32f411/third_party/STM32F4xx_HAL_Driver/Src/stm32f4xx_hal_iwdg.c)。

```powershell
foreach ($mode in 'host','watchdog','watchdog-release') {
    cmake --preset $mode
    if ($LASTEXITCODE) { throw '配置失败' }
    cmake --build --preset $mode --clean-first
    if ($LASTEXITCODE) { throw '构建失败' }
    ctest --test-dir build/$mode --output-on-failure
    if ($LASTEXITCODE) { throw '验证失败' }
}
```

产物为 `build/<预设>/f411_watchdog.elf` 和同目录的 `f411_diag.map`。

| 预设 | Flash | RAM（含 4096 B 预留栈） | 可加载二进制 SHA-256 |
|---|---:|---:|---|
| watchdog | 35,364 B | 6,304 B | `E57FD618BFB581C3A5B622832C3298907C99F52FFF42B74E82EBDB590D3E656F` |
| watchdog-release | 23,292 B | 6,312 B | `65EC46B2D8B2A4F2ACD317CAB9F6FE68E46278E6737948D71BC26FC5070C5A6F` |

[应用](../../software/stm32f411/app/app.c)在时钟、引脚、时基和采集启动检查通过后、TIM2 启动前初始化 IWDG。标称 LSI 为 32 kHz，分频 32，重装载值 99，对应约 100 ms。初始化之前的停摆不在看门狗覆盖范围内。硬件复位时间随 LSI 实际频率变化。

- 只有主循环完成一轮服务后才能刷新。TIM2 拍号、TIM5 微秒计数和 SysTick 毫秒计数均须相对上次刷新推进。刷新前在同一临界区检查禁能状态、引脚回读和节拍年龄。TIM2 有更新挂起时暂缓刷新。中断不喂狗。
- 达到 2 ms 未收到 TIM2 节拍时，主循环按原有停摆规则锁存故障。TIM2 和主循环还检查距上次刷新是否达到 10 ms。任一检查失败后即使调度恢复也不会补喂。若 CPU 完全停住，软件无法再执行关断，须靠 IWDG 复位与独立硬件断能。以上时间仅用于禁能诊断。
- 五种镜像在初始化、节拍入口、出口或主循环检测到故障时立即重新置 TIM1 复位，并清 PA8/PA9 和 PB0/PB12 的输出锁存器。采集镜像在每个 SCK 上升沿前复查许可，阻止故障中断返回后继续读出半帧。应用层的停机检查不替代真实波形测量。

串口沿用三行采集格式，`fw=04A-watchdog-1`。故障码 5 表示启动时检测到 RCC_CSR 位 29 的 IWDG 复位标志，6 表示刷新进度超时，7 表示启动模式、初始化或刷新异常。发现 IWDG 复位标志后保留原始 `reset` 值，进入只读故障状态，不再软件启动 IWDG、采集和 TIM2 节拍。首故障保存在 RAM，复位前的最后一行未必发送完毕，复位标志不能还原全部起因。

[13 个应用场景](../../software/stm32f411/tests/test_app.c)独立模拟冷启动，覆盖正常刷新与回绕、四种停摆、更新挂起、处理超期、引脚异常、复位标志、选项字节及初始化和刷新失败。[HX711 中断测试](../../software/stm32f411/tests/test_sensors.c)在第 7 个时钟后撤销许可，核对另一通道没有启动，半帧没有发布。加入 TIM1 双零诊断前，共 26 组 CTest、67 项 Unity 通过。仅看门狗配置链接 IWDG 初始化和刷新函数。

**实板待验**。保持电机和功率级断开，分别验证主循环卡死、TIM2 停摆和全局停摆。记录最后一次刷新到复位的时间、PA8/PA9 波形、冷启动串口原文及复位标志。排除调试冻结对测量的影响，按[验收矩阵](../common/acceptance.md)核对独立断能预算。

## 04A.6 TIM1 双零诊断

`04A-tim1-zero-1` 复用默认 CubeMX 工程，独立于编码器、采集和看门狗配置。只允许内部计数。PA8/PA9 始终为推挽 GPIO 低输出，禁止切换 AF1。TIM1 的 CCER 和 BDTR 保持零，通道、主输出和自动输出均关闭。没有串口授权或运动入口。

### 构建与复核

在 `software/stm32f411/` 下直接执行以下命令。

```powershell
foreach ($mode in 'host','tim1-zero','tim1-zero-release') {
    cmake --preset $mode
    if ($LASTEXITCODE) { throw '配置失败' }
    cmake --build --preset $mode --clean-first
    if ($LASTEXITCODE) { throw '构建失败' }
    ctest --test-dir build/$mode --output-on-failure
    if ($LASTEXITCODE) { throw '验证失败' }
}
```

产物为 `build/<预设>/f411_tim1_zero.elf`。仅此配置链接 TIM1 双零驱动。将默认和双零 ELF 的检查参数互换时，两次均被检查脚本拒绝。

| 预设 | Flash | RAM（含 4096 B 预留栈） | 可加载二进制 SHA-256 |
|---|---:|---:|---|
| tim1-zero | 14,168 B | 4,760 B | `8C2E7E0BCA2839070DEFA16C50AE0363185A32673D597AEB857DE76024D57FA2` |
| tim1-zero-release | 9,940 B | 4,760 B | `B563B665907A9183599E686F1D0FAEB73F28101A168D40517FAEB5341E7013E0` |

### 双零确认与故障处理

1. [应用](../../software/stm32f411/app/app.c)先保持 TIM1 复位并完成 GPIO 和时钟自检。启动 TIM5 后，[驱动](../../software/stm32f411/driver/tim1_preload.c)才释放 TIM1 复位。100 MHz、PSC=0、ARR=4999、RCR=0，向上计数，预期每 50 µs 自然更新。初始化用 UG 装入双零，清除状态标志后启动计数。
2. TIM2 每 1 ms 检查上次提交后的 UIF 与双零序号。通过后申请下一序号，置 UDIS 暂停更新，成对写 CCR1、CCR2，清旧 UIF 后恢复更新。重复请求保留原回执。UIF 只能表明期间至少发生一次更新，无法由此推算更新次数或证明实际频率。
3. 每拍入口和出口核对时钟使能、定时器配置、比较寄存器、通道和主输出门控、GPIO 模式与电平。异常立即保持 TIM1 复位并清输出锁存，锁存首故障。串口沿用默认格式，`motion=disabled`。故障 1 对应启动失败，2 包括隔离条件或寄存器异常，3 包括 TIM2 停摆或本拍缺少 TIM1 更新。恢复节拍不能解除故障。

[主机测试](../../software/stm32f411/tests/test_tim1.c)区分预装载值和模拟活动值。7 项驱动用例覆盖旧更新、序号回绕、正反向切换、确认迟到、断链、非法比较值及配置漂移。6 个独立应用场景覆盖连续 100 拍、缺少更新、主输出异常、启动模式错误、中断出口异常及 TIM2 停摆。非零比较值只在模拟寄存器中测试。

**本轮离线回归**通过 33 组 CTest，共 80 项 Unity，GCC 默认配置与 `-O2` 均通过。10 个 ARM 配置清洁构建及 ELF 检查通过，二次构建无工作。原有 8 份二进制 SHA-256 与各表一致。

**目录调整复核**　将模拟 HAL 头文件移入 [tests/mocks/](../../software/stm32f411/tests/mocks/) 后，核对构建生成的 `compile_commands.json`，仅 `test_app`、`test_encoder_port`、`test_sensors` 和 `test_tim1` 引用该目录。主机默认及 `-O2` 配置均通过 33 组测试。10 个 ARM 配置重新构建并通过 ELF 检查，全部可加载二进制哈希与对应表格一致。

**实板待验**。此镜像不能在 J10 产生 PWM 波形。待实物核查和单独授权后，断开电机、功率级及 JP17、JP18，先核查启动和故障时两路持续低电平以及内部计数。实际非零波形、换向和关断延时仍须另行验证。

## 调试配置备忘

OpenOCD xPack 0.12.0-7 已找到 `interface/stlink.cfg` 和 `target/stm32f4x.cfg`，本机可执行文件目录尚未加入 PATH。GDB 10.2.90 能离线解析 Debug 的 main、app_start 和 app_poll，启动时提示索引缓存目录未确定。未连接探针。VS Code 的编译数据库选 `software/stm32f411/build/debug/compile_commands.json`。后续经实物核查并单独烧录校验后，Cortex-Debug 可按以下字段连接同一个已启动的 OpenOCD 服务，避免再次下载。

| 字段 | 值 |
|---|---|
| type / request / servertype | cortex-debug / attach / external |
| gdbTarget / gdbPath | localhost:3333 / arm-none-eabi-gdb |
| executable | `${workspaceFolder}/software/stm32f411/build/debug/f411_diag.elf` |
| device / interface | STM32F411CEUx / swd |

实际调试仍须记录板号、跳线、复位原因、main 断点、单步、引脚波形与原始串口日志。单步会改变节拍，时序验收须退出调试器后重新冷启动。

### 2026-12-29 USART2 响应优先级修复

离线复核发现，USART2 在同一轮完成一帧命令接收并构造响应时，原轮询顺序可能继续发送周期诊断文本，覆盖响应帧的首字节。`diag_uart_poll()` 现在在接收路径构造响应后立即优先发送响应，并暂停该轮诊断文本发送。主机模拟在每个完整命令的同轮检查 `0xA5` 同步字，覆盖握手、状态、停止和不支持命令。

- `cmake --preset host`、构建和 `ctest --test-dir build/host --output-on-failure` 通过 41/41 组测试。
- `debug`、`release`、`encoders`、`encoders-release`、`sensors`、`sensors-release`、`watchdog`、`watchdog-release`、`tim1-zero` 和 `tim1-zero-release` 均重新构建并通过 `verify_elf`。
- 未连接 ST-Link、开发板或电机，真实 UART 电平和链路异常仍待 04C 联调。

### 2026-12-29 ADC 固定相位、配置校验与逐拍缓存

按新的离线测试步骤重新执行，未连接 ST-Link、开发板或电机。

- `cmake --preset host`、构建和 `ctest --preset host --output-on-failure` 通过 41/41 组测试。覆盖 ADC 首拍比较早于更新中断、固定相位漂移、触发沿、DMA 成对交接、逐拍缓存顺序、覆盖计数、故障冻结和读出时的中断状态恢复。
- `python -B -m pytest sims/tests -q` 通过 145 项，存在 2 条第三方 pytest 插件弃用警告。新增参数顶层字段、plant 类型/有限值/量程、D17 激励、扰动、覆盖项和重复 JSON 键错误路径。
- `python -B hardware/base_board/validate_design.py` 通过，`python -B -m sims.host.rig_check` 通过离线回放。
- `debug`、`release`、`encoders`、`encoders-release`、`sensors`、`sensors-release`、`watchdog`、`watchdog-release`、`tim1-zero` 和 `tim1-zero-release` 均通过构建与 `verify_elf`。应用缓存为 256 拍，当前链接 RAM 最高约 19.2 KiB，仍低于 128 KiB。

ADC 由 `TIM2_CH2` 比较事件固定在每个控制拍起点后 20 µs，DMA 回调依据 TIM2 计数器回推采样时间戳。TIM1 在所有诊断镜像中保持复位，因此相对实际 PWM 边沿的相位仍须在断开功率级的实板测量中确认。`validate_config.py` 只接受 `simulation_only=true` 场景，校验成功不授予实机下发许可。逐拍缓存记录当拍时间、拍号、ADC 原码和年龄、抖动、耗时、状态及首故障，首次故障后冻结，参考值和控制输出字段仍等待 04A.9 应用节拍接入。

### 2026-12-29 全量离线矩阵复核

本轮未连接 ST-Link、开发板、串口或电机。使用 CMake 4.1.0、Ninja 1.13.1、Python 3.13.7、GCC 8.1.0 和 Arm GNU GCC 10.3.1 复核现有构建输入。主机目标通过 41/41 组 CTest，十个 ARM 预设均完成配置、链接和 `verify_elf`。各预设的可加载二进制摘要如下，文件位于本地 `build/<预设>/recheck.bin`，不纳入版本库。

| 预设 | 大小 | SHA-256 |
|---|---:|---|
| `debug` | 15,776 B | `63B5F3ED6B1D1154944E456CF5990A2218B3522463CD888F4BD303CCB36EB23D` |
| `release` | 10,448 B | `C4A6173CE33DD8284368E197C785D1449910EDBACE18A79DAE56B225A80B097A` |
| `encoders` | 28,804 B | `583368A5239E2D3D2D3355B6B3D7B1344913DC58AEC17319DF7EB3D29E4BA718` |
| `encoders-release` | 18,436 B | `C43B4337E00E1128035DF977BE19BC94CECF85A78722FE1C586A1BA31B3714A8` |
| `sensors` | 37,844 B | `DFE9F6FF759650A2DA3DBA38CD35DEE76151D4BF363E41190357DDA7BDCFEF5D` |
| `sensors-release` | 24,664 B | `C973CEBE443980A099609171FDD37008802A33F6388759661E90FAC878767C61` |
| `watchdog` | 38,524 B | `940B7DBE969A9A3956CBCC322AD88A0A26BE4F93F887F39675698AE97A10E8A4` |
| `watchdog-release` | 25,180 B | `B79ABCDFC090BD05605FE3DCEB7B2B6247C28A292BFD6831BC97E431EBE5845C` |
| `tim1-zero` | 17,060 B | `524EF31309D5CEF367278695DC4C9AD060DBCE3C44295BAE59ECB915CA7FAE2A` |
| `tim1-zero-release` | 11,716 B | `B7FC97697FE62D337800164271279F73FFFD7A32770B412656E84191799812A5` |

根目录离线检查同时通过 `python -B -m pytest sims/tests -q` 的 145 项、Rev B 网表检查和仿真回放。以上证据只覆盖离线软件边界，不能替代实物电平、波形、标定、断能或运动验收。运动命令、参数修改和清故障命令仍未接入任何镜像。

### 2026-12-29 单次点动授权离线复核

补齐 04A.3.6 的离线应用层安全门控。新增 [`motion_jog`](../../software/stm32f411/app/motion_jog.c) 状态机和 [`app_jog_*`](../../software/stm32f411/app/app.c) 入口，点动请求必须同时满足待机、自检通过、输出双低、有限占空比和有限时长。授权生成单次非零令牌，停止请求优先处理，达到本地时限或安全条件失效立即撤权并返回零占空比。时限比较使用无符号差值，覆盖 TIM5 回绕。该模块只提供归一化占空比和撤权结果，尚未接入 D29 运动命令、TIM1 非零比较值或任何物理输出。

- 新增 `motion_jog` Unity 测试，覆盖授权门控、重复授权、非法参数、NaN、停止优先、超时、回绕和安全撤权，共 9 个用例。
- 主机 `cmake --preset host`、清洁构建与 `ctest --preset host --output-on-failure` 通过 43/43 组测试。
- `debug`、`release`、`encoders`、`encoders-release`、`sensors`、`sensors-release`、`watchdog`、`watchdog-release`、`tim1-zero` 和 `tim1-zero-release` 均通过交叉构建、`verify_elf` 和链接内存检查。
- 全程未连接 ST-Link、开发板、串口或电机。真实 UART、波形、标定、独立断能和 04A.8 点动仍待相应硬件放行。

### 2026-12-29 共享控制内核与禁能回放离线复核

补齐 3.7 和 3.8 的离线开发项，未连接 ST-Link、开发板、串口或电机。

- 新增 `software/control/control.c/.h`，实现 V1 速度 PI、V2 位置 P 串速度 PI、实例化状态、固定外环相位、输出限幅、抗积分饱和和非有限输入清除。主机 `test_control` 覆盖初始化、饱和释放、非有限输入、4 ms 外环相位和实例隔离。
- 新增 `software/control/replay.c/.h`，支持 1/2 两种控制模式的分批回放，跨批保持控制器状态，拒绝拍号间隙、非法模式和容量不足。`test_replay` 覆盖批次连续性和错误路径。
- 新增 `software/stm32f411/tools/compare_replay.py`，对两份逐拍 CSV 输出逐列 JSON 结果。相同输入的正例返回 0，拍号不连续或误差超限返回 1。
- 主机 `cmake --preset host`、构建和 `ctest --preset host --output-on-failure` 通过 45/45 组测试。`debug`、`release`、`encoders`、`encoders-release`、`sensors`、`sensors-release`、`watchdog`、`watchdog-release`、`tim1-zero` 和 `tim1-zero-release` 均通过交叉构建与 `verify_elf`。

本项只完成同源代码、离线边界和回放报告工具。F411 应用的 TIM2 控制任务仍保持禁能，真实反馈、物理 PWM、UART/6ULL 联调、目标机逐拍对拍、实时性和 08 安全验收仍待后续放行。
