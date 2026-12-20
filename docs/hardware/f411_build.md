# 04A 禁能诊断固件构建与复核

2026-12-20，基于 `7b29e3a` 和本次工作区改动，目标为 D22 Rev B、STM32F411CEU6。默认镜像 `04A-diag-1` 保持传感器高阻，独立镜像 `04A-enc-1` 启用双编码器采集。当前只放行离线工作。[04A 计划](plan_step6.md)和 [03C 装配](plan_step3.md)的板级签入均未完成。**不连接 ST-Link 或电机即可执行下列全部命令。**

## 从空目录复现

从仓库根目录进入 [software/stm32f411/](../../software/stm32f411/)。以下使用 Windows PowerShell，`$env:CUBEMX_HOME` 指向本机 CubeMX 安装目录，内含 `STM32CubeMX.exe` 和 `jre/bin/java.exe`。把 GCC、Arm GNU、CMake、Ninja 和 Python 加入当前终端的 PATH。

```powershell
Set-Location software/stm32f411
python -X utf8 -B tools/prepare_f411.py --fetch --cube "$env:CUBEMX_HOME"
if ($LASTEXITCODE) { throw '准备失败' }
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

- 首次 `--fetch` 从 ST 的 STM32CubeF4 v1.28.3 仓库、对应 CMSIS 和 HAL 子模块、ThrowTheSwitch Unity v2.6.1 下载所需源码，校验 SHA-256。使用 F411 需要的子集，不安装整个固件包。详见[准备脚本](../../software/stm32f411/tools/prepare_f411.py)。仅跑主机测试可用 `python -B tools/prepare_f411.py --fetch --host-only`，随后只执行 host 预设。
- 已有缓存时，重新生成只需 `python -B tools/prepare_f411.py --cube "$env:CUBEMX_HOME"`。单独运行无参脚本只核对 [17 个网表信号](../../hardware/base_board/netlist.csv)。CubeMX 在隔离工作目录读取 [f411.ioc](../../software/stm32f411/f411.ioc) 副本，生成 CMake 工程后仅往空用户区接入应用和中断入口。生成器日志在 `build/mx/generate.log`。局部环境隔离仅作用于本次 Java 进程。
- 本地生成树位于 `build/mx/generated/f411`。不要在生成副本中维护业务代码。改动 .ioc 后必须重新生成。常规应用修改直接构建预设。构建不触发下载、烧录或调试。
- [应用](../../software/stm32f411/src/app.c)、[调度](../../software/stm32f411/src/diagnostic.c)和主机测试为 C99。CubeMX 6.19 的生成目标要求 C11，独立编译。统一使用 `-Wall -Wextra -Werror`。诊断不构建未用的 Flash 扩展擦写模块。按 ST 链接脚本注释为 GCC 10 生成去除 `(READONLY)` 的兼容副本。Flash 起址 0x08000000，容量 512 KiB，SRAM 128 KiB，未预留引导区。实际板如有引导程序，先重新确定地址与向量表。

## 默认镜像的离线证据

| 检查 | 本次结果 |
|---|---|
| 工具 | CubeMX 6.19.0-RC3、DB 6.0.190、STM32CubeF4 1.28.3、HAL 1.8.5、Arm GNU GCC 10.3.1、CMake 4.1.0、Ninja 1.13.1、MinGW GCC 8.1.0、Python 3.13.7 |
| 编译 | Debug、Release 清洁构建零错误零警告，二次 Ninja 无工作。应用采用 Cortex-M4、Thumb、FPv4-SP-D16、硬浮点 ABI。ELF 和 map 在 `build/<预设>/f411_diag.{elf,map}` |
| Debug | Flash 12,800 B，RAM 4,736 B，含预留栈 4,096 B，BSS 末端距栈底 126,336 B |
| Release | Flash 8,480 B，RAM 4,744 B，含预留栈 4,096 B，BSS 末端距栈底 126,332 B |
| [镜像检查](../../software/stm32f411/tools/verify_f411.py) | 初始栈顶 0x20020000。核对向量表、复位、SysTick、TIM2 中断入口、应用符号及禁用的分配与 PWM 启动函数。链接空间为静态预算，运行栈高水位待测 |
| [主机测试](../../software/stm32f411/tests/test_f411.c) | 基础组 Unity 10 项通过。另有双编码器逻辑 9 项和模拟 HAL 1 项，下文单列。合成 60,000 拍、15,000 次空外环，覆盖 TIM5 回绕、迟拍、停摆、超期、首故障保持、诊断长度、双角度过零、磁场状态、双 HX711 符号与缺样、ADC 码值换算。合成时长不代表实机连续运行 |
| 原有回归 | 底板 169 焊盘检查通过，pytest 101 项通过，anyio 与 dash 各有一条插件弃用警告。按压仿真 3913 ms，终点 45.004°，每路 313 个样本，接触样本 17 个 |

另取空目录从下载依赖开始复测，重新生成后分别运行 `arm-none-eabi-objcopy -O binary` 提取可加载内容。两次构建同一配置的 SHA-256 一致。按 D28 迁到 `software/stm32f411/` 后，使用本地依赖重新生成和编译，两个配置的结果仍与下表一致。带调试路径的完整 ELF 不参与此比较。

| 配置 | 固件二进制 SHA-256 |
|---|---|
| Debug | `17F7DCE1699732EEB5BB6EB5F895D3B96504920F460F9C560F8CFE83638D2A1A` |
| Release | `0B7F74285C94F394D67DEBE6C58F800D73909FCB448BC649F4F999DFEDBD10DB` |

首次试跑曾因 CubeMX 更新插件索引超时。准备脚本现为生成进程单独指定仅含 localhost 的解析表，依赖由前面的下载步骤准备。生成日志仍有 ST 在线服务不可达和可选虚拟引脚 `VP_RIF_VS_RIF1` 不适用于 F411 的提示。已核对生成的 HSE、PLL、GPIO、TIM2、TIM5 与 USART2 设置。上表零警告仅指编译和链接。

## 默认镜像的无动力检查点

1. 预期上电靠板载下拉，进入 main 后第一步锁住 TIM1 复位，先将 PA8/PA9、PB0/PB12 的锁存位置低再设为输出。始终不切 PWM 复用。其他传感器脚保持模拟高阻。JP17、JP18 的使能不受软件控制。冷启动、复位和调试暂停均须在 JP17、JP18 断开、电机和功率级断开的条件下实测 J10.7、J10.8。
2. 按 25 MHz HSE、PLL 25/200/2、Scale 1、Flash 3 WS 配置，预期 HCLK 100 MHz、PCLK1 50 MHz。TIM5 计数单位 1 µs，TIM2 每 1 ms 中断。实物晶振和供电范围待核。若 HAL 时钟初始化失败，应用不会进入诊断循环，查 Error_Handler、RCC 和晶振。运行时 HSE 丢失由 CSS 触发 NMI，当前进入默认停机循环，串口不会继续上报。
3. J15 电平核实后按 115200、8N1 接收。主循环启动及约每秒输出一行，含 fw、reset（RCC_CSR 位 31–25 原位十六进制）、state、fault、fault_us、ticks、outer、jitter_us、work_us、gaps、overruns、rx_drop、rx_err 和 motion=disabled。接收数据只读出并丢弃，计数以字节和错误状态观察次数为单位。没有 04C 帧解析、授权或运动入口。
4. state 的 0、1、2 依次为自检、禁能待机、故障。fault 的 0–4 依次为无故障、初始化失败、引脚或复位状态异常、节拍中断、处理超期。首故障保持至复位。jitter_us 是相邻入口间隔相对 1,000 µs 的最大绝对偏差，work_us 只覆盖中断用户区两次取时之间的代码。gaps 统计间隔至少两拍的事件。两拍判据仅用于诊断停摆，尚未设定运动保护阈值。需用外部仪器复核实际周期、完整中断时长、丢拍和关断延时。
5. [观测换算](../../software/stm32f411/src/observation.c)中的编码器逻辑用于独立诊断，HX711 和 ADC 仍只做模拟测试。总线异常恢复、实际采集、量程、方向、标定、看门狗、换向互锁、断链和带载时序尚未验收。未满足 [04A.8 前置条件](../common/acceptance.md)。

## 04A.4 双编码器诊断

**此镜像会使用 PA6、PA7、PB8 和 PB9。** 首次冷启动、复位和 SWD 检查使用默认镜像。独立镜像须等 04A.3 和接口电平验收完成，核对核心板可选 Flash、J13 的编码器输出幅值、J14 上拉与共地后才可上板。继续断开电机、功率级和 JP17、JP18。两个镜像均无运动入口。

### 离线构建

在 `software/stm32f411/` 执行。首次使用加 `--fetch` 准备依赖，已有缓存时可省略。

```powershell
python -X utf8 -B tools/prepare_f411.py --fetch --encoders --cube "$env:CUBEMX_HOME"
if ($LASTEXITCODE) { throw '生成失败' }
foreach ($mode in 'host','encoders','encoders-release') {
    cmake --preset $mode
    if ($LASTEXITCODE) { throw '配置失败' }
    cmake --build --preset $mode
    if ($LASTEXITCODE) { throw '构建失败' }
    ctest --test-dir build/$mode --output-on-failure
    if ($LASTEXITCODE) { throw '验证失败' }
}
```

[准备脚本](../../software/stm32f411/tools/prepare_f411.py)从同一份 f411.ioc 派生诊断副本，只增加 TIM3、I²C1 和对应中断。生成位置为 `build/mx/generated_encoders/f411/`。串行运行两种生成命令。修改准备脚本或 .ioc 后重新生成。两种编码器预设各自生成 `build/<预设>/f411_encoders.elf` 和 `f411_diag.map`，不覆盖默认固件。

| 预设 | Flash | RAM（含 4096 B 预留栈） | 可加载二进制 SHA-256 |
|---|---:|---:|---|
| encoders | 25,852 B | 5,528 B | `DCC31646FC506EF5AFC95AA4DCD18F9B4F7D08B6293B6ED24EAD0973AC38D365` |
| encoders-release | 16,484 B | 5,528 B | `9F1431930030DFCEEF9E77FDC77F7BEECE97329638985CAE5385E9CFBE8FE869` |

四个目标配置均通过清洁构建、增量构建和 ELF 检查。默认二进制与上表默认版本一致。独立镜像额外核对 I²C1 事件和错误向量，默认镜像禁止链接编码器采集入口。均未烧录。

### 采集与读数

- [外设接入](../../software/stm32f411/src/encoder_port.c)用 TIM3 的 TI12 编码器模式采集 PA6/PA7，每 1 ms 在 TIM2 中断内取 16 位计数。第一拍建立基准。按 65536 取最短差，恰好半圈、时间异常或累计溢出时丢弃该次增量并重建窗口。当前实机配置只排除模差歧义，物理增量上限、方向和滤波仍待标定。计数不变无法区分断线与静止。
- PB8/PB9 使用 I²C1、AF4 开漏、外部上拉，预期 100 kHz。中断优先级为 2，低于 TIM2 的 1。主循环用地址 0x36 从寄存器 0x0B 连读三个字节，完整帧才更新观测。仅调用 HAL 时左移地址。主循环发布和读回快照时短暂屏蔽中断。TIM2 不轮询 I²C。
- [采集逻辑](../../software/stm32f411/src/encoder.c)试用 4 ms 读周期、2 ms 软件超时、8 ms 样本年龄上限。年龄从读请求开始计算。主循环处理完成事件时判定是否超时，实际耗时还受主循环延迟和 HAL 启动等待影响。失败先使旧值无效，再重置外设。连续三次失败后停止读取至复位，霍尔仍计数。磁场异常保留原码和状态并标无效，不累计为总线失败。以上均为诊断配置，不能用作运动保护阈值。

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

## 调试配置备忘

OpenOCD xPack 0.12.0-7 已找到 `interface/stlink.cfg` 和 `target/stm32f4x.cfg`，本机可执行文件目录尚未加入 PATH。GDB 10.2.90 能离线解析 Debug 的 main 和 app_run，启动时提示索引缓存目录未确定。未连接探针。VS Code 的编译数据库选 `software/stm32f411/build/debug/compile_commands.json`。后续经实物核查并单独烧录校验后，Cortex-Debug 可按以下字段连接同一个已启动的 OpenOCD 服务，避免再次下载。

| 字段 | 值 |
|---|---|
| type / request / servertype | cortex-debug / attach / external |
| gdbTarget / gdbPath | localhost:3333 / arm-none-eabi-gdb |
| executable | `${workspaceFolder}/software/stm32f411/build/debug/f411_diag.elf` |
| device / interface | STM32F411CEUx / swd |

实际调试仍须记录板号、跳线、复位原因、main 断点、单步、引脚波形与原始串口日志。单步会改变节拍，时序验收须退出调试器后重新冷启动。
