# 04A 禁能诊断固件构建与复核

2026-12-20，基于 `35ea5b8` 和本次工作区改动，目标为 D22 Rev B、STM32F411CEU6，诊断版本 `04A-diag-1`。当前只放行离线工作。[04A 计划](plan_step6.md)和 [03C 装配](plan_step3.md)的板级签入均未完成。**不连接 ST-Link 或电机即可执行下列全部命令。**

## 从空目录复现

在仓库根目录进入现有 hardware 层。以下使用 Windows PowerShell，`$env:CUBEMX_HOME` 指向本机 CubeMX 安装目录，内含 `STM32CubeMX.exe` 和 `jre/bin/java.exe`。把 GCC、Arm GNU、CMake、Ninja 和 Python 加入当前终端的 PATH。

```powershell
Set-Location hardware
python -X utf8 -B prepare_f411.py --fetch --cube "$env:CUBEMX_HOME"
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

- 首次 `--fetch` 从 ST 的 STM32CubeF4 v1.28.3 仓库、对应 CMSIS 和 HAL 子模块、ThrowTheSwitch Unity v2.6.1 下载所需源码，校验 SHA-256。使用 F411 需要的子集，不安装整个固件包。详见[准备脚本](../../hardware/prepare_f411.py)。仅跑主机测试可用 `python -B prepare_f411.py --fetch --host-only`，随后只执行 host 预设。
- 已有缓存时，重新生成只需 `python -B prepare_f411.py --cube "$env:CUBEMX_HOME"`。单独运行无参脚本只核对 [17 个网表信号](../../hardware/base_board/netlist.csv)。CubeMX 在隔离工作目录读取 [f411.ioc](../../hardware/f411.ioc) 副本，生成 CMake 工程后仅往空用户区接入应用和中断入口。生成器日志在 `build/mx/generate.log`。局部环境隔离仅作用于本次 Java 进程。
- 本地生成树位于 `build/mx/generated/f411`。不要在生成副本中维护业务代码。改动 .ioc 后必须重新生成。常规应用修改直接构建预设。构建不触发下载、烧录或调试。
- [应用](../../hardware/app.c)、[调度](../../hardware/diagnostic.c)和主机测试为 C99。CubeMX 6.19 的生成目标要求 C11，独立编译。统一使用 `-Wall -Wextra -Werror`。诊断不构建未用的 Flash 扩展擦写模块。按 ST 链接脚本注释为 GCC 10 生成去除 `(READONLY)` 的兼容副本。Flash 起址 0x08000000，容量 512 KiB，SRAM 128 KiB，未预留引导区。实际板如有引导程序，先重新确定地址与向量表。

## 离线证据

| 检查 | 本次结果 |
|---|---|
| 工具 | CubeMX 6.19.0-RC3、DB 6.0.190、STM32CubeF4 1.28.3、HAL 1.8.5、Arm GNU GCC 10.3.1、CMake 4.1.0、Ninja 1.13.1、MinGW GCC 8.1.0、Python 3.13.7 |
| 编译 | Debug、Release 清洁构建零错误零警告，二次 Ninja 无工作。应用采用 Cortex-M4、Thumb、FPv4-SP-D16、硬浮点 ABI。ELF 和 map 在 `build/<预设>/f411_diag.{elf,map}` |
| Debug | Flash 12,800 B，RAM 4,736 B，含预留栈 4,096 B，BSS 末端距栈底 126,336 B |
| Release | Flash 8,480 B，RAM 4,744 B，含预留栈 4,096 B，BSS 末端距栈底 126,332 B |
| [镜像检查](../../hardware/verify_f411.py) | 初始栈顶 0x20020000。核对向量表、复位、SysTick、TIM2 中断入口、应用符号及禁用的分配与 PWM 启动函数。链接空间为静态预算，运行栈高水位待测 |
| [主机测试](../../hardware/test_f411.c) | Unity 10 项通过。合成 60,000 拍、15,000 次空外环，覆盖 TIM5 回绕、迟拍、停摆、超期、首故障保持、诊断长度、双角度过零、磁场状态、双 HX711 符号与缺样、ADC 码值换算。合成时长不代表实机连续运行 |
| 原有回归 | 底板 169 焊盘检查通过，pytest 101 项通过，anyio 与 dash 各有一条插件弃用警告。按压仿真 3913 ms，终点 45.004°，每路 313 个样本，接触样本 17 个 |

另取空目录从下载依赖开始复测，重新生成后分别运行 `arm-none-eabi-objcopy -O binary` 提取可加载内容。两次构建同一配置的 SHA-256 一致。带调试路径的完整 ELF 不参与此比较。

| 配置 | 固件二进制 SHA-256 |
|---|---|
| Debug | `17F7DCE1699732EEB5BB6EB5F895D3B96504920F460F9C560F8CFE83638D2A1A` |
| Release | `0B7F74285C94F394D67DEBE6C58F800D73909FCB448BC649F4F999DFEDBD10DB` |

首次试跑曾因 CubeMX 更新插件索引超时。准备脚本现为生成进程单独指定仅含 localhost 的解析表，依赖由前面的下载步骤准备。生成日志仍有 ST 在线服务不可达和可选虚拟引脚 `VP_RIF_VS_RIF1` 不适用于 F411 的提示。已核对生成的 HSE、PLL、GPIO、TIM2、TIM5 与 USART2 设置。上表零警告仅指编译和链接。

## 无动力检查点

1. 预期上电靠板载下拉，进入 main 后第一步锁住 TIM1 复位，先将 PA8/PA9、PB0/PB12 的锁存位置低再设为输出。始终不切 PWM 复用。其他传感器脚保持模拟高阻。JP17、JP18 的使能不受软件控制。冷启动、复位和调试暂停均须在 JP17、JP18 断开、电机和功率级断开的条件下实测 J10.7、J10.8。
2. 按 25 MHz HSE、PLL 25/200/2、Scale 1、Flash 3 WS 配置，预期 HCLK 100 MHz、PCLK1 50 MHz。TIM5 计数单位 1 µs，TIM2 每 1 ms 中断。实物晶振和供电范围待核。若 HAL 时钟初始化失败，应用不会进入诊断循环，查 Error_Handler、RCC 和晶振。运行时 HSE 丢失由 CSS 触发 NMI，当前进入默认停机循环，串口不会继续上报。
3. J15 电平核实后按 115200、8N1 接收。主循环启动及约每秒输出一行，含 fw、reset（RCC_CSR 位 31–25 原位十六进制）、state、fault、fault_us、ticks、outer、jitter_us、work_us、gaps、overruns、rx_drop、rx_err 和 motion=disabled。接收数据只读出并丢弃，计数以字节和错误状态观察次数为单位。没有 04C 帧解析、授权或运动入口。
4. state 的 0、1、2 依次为自检、禁能待机、故障。fault 的 0–4 依次为无故障、初始化失败、引脚或复位状态异常、节拍中断、处理超期。首故障保持至复位。jitter_us 是相邻入口间隔相对 1,000 µs 的最大绝对偏差，work_us 只覆盖中断用户区两次取时之间的代码。gaps 统计间隔至少两拍的事件。两拍判据仅用于诊断停摆，尚未设定运动保护阈值。需用外部仪器复核实际周期、完整中断时长、丢拍和关断延时。
5. [模拟观测](../../hardware/observation.c)只编入主机测试。总线异常恢复、实际采集、量程、方向、标定、看门狗、换向互锁、断链和带载时序尚未验收。未满足 [04A.8 前置条件](../common/acceptance.md)。

## 调试配置备忘

OpenOCD xPack 0.12.0-7 已找到 `interface/stlink.cfg` 和 `target/stm32f4x.cfg`，本机可执行文件目录尚未加入 PATH。GDB 10.2.90 能离线解析 Debug 的 main 和 app_run，启动时提示索引缓存目录未确定。未连接探针。VS Code 的编译数据库选 `hardware/build/debug/compile_commands.json`。后续经实物核查并单独烧录校验后，Cortex-Debug 可按以下字段连接同一个已启动的 OpenOCD 服务，避免再次下载。

| 字段 | 值 |
|---|---|
| type / request / servertype | cortex-debug / attach / external |
| gdbTarget / gdbPath | localhost:3333 / arm-none-eabi-gdb |
| executable | `${workspaceFolder}/hardware/build/debug/f411_diag.elf` |
| device / interface | STM32F411CEUx / swd |

实际调试仍须记录板号、跳线、复位原因、main 断点、单步、引脚波形与原始串口日志。单步会改变节拍，时序验收须退出调试器后重新冷启动。
