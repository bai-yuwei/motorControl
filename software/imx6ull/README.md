# i.MX6ULL Linux 试验主机

本目录归 04B，负责 Linux 端串口会话、试验编排、参数管理、采集和回放工具。当前目标硬件是正点原子 I.MX6ULL MINI 开发板，采用 BTB 核心板加 MINI 底板。首版 F411 试验口选定为 MINI 底板的 `ATK MODULE` 6 针接口，对应 `UART3_TXD/RXD`。底板背面丝印为 `ATK-DL6Y2CM V2.2`。接口针序、实际电平和跳线隔离仍待 04B.1 核对。

## 硬件概览

### 核心板

| 项目 | 资料中的信息 | 当前使用判断 |
|---|---|---|
| 处理器 | NXP `MCIMX6Y2CVM08AB`，单核 Arm Cortex-A7，最高 800 MHz，资料注明实际约 792 MHz | 以核心板丝印和启动日志确认具体料号 |
| 核心板形态 | BTB 接口核心板，官方资料同时支持阿尔法底板和 MINI 底板 | 与当前 MINI 底板配套使用 |
| 内存与存储 | eMMC 版本为 8 GB eMMC 加 512 MB DDR。NAND 核心板的主频、DDR 和 NAND 容量随物料版本变化 | 当前资料同时包含 eMMC 与 NAND 两套镜像，实物版本未确认 |
| CPU 资源 | 8 路 UART、2 路 CAN、4 路 I2C、4 路 SPI、1 路 CSI 摄像头、RGB LCD、2 路 USB OTG、2 路 10/100M 以太网控制器 | 底板只引出其中一部分，不能按 CPU 最大资源直接接线 |
| 核心板尺寸 | 官方硬件参考资料给出约 `46 mm × 36 mm` | 作为资料值，未做实物测量 |

### MINI 底板

官方资料将 MINI 定位为精简底板。与完整阿尔法底板相比，MINI 裁剪了 Mini PCIe 和 SIM 卡槽、音频编解码器及扬声器/麦克风、光纤音频和 DB9、六轴传感器与环境传感器，同时增加了 JTAG 接口，并释放部分 ENET1 复用资源。

| 接口或资源 | 资料确认 | 本项目用途 |
|---|---|---|
| 10/100M Ethernet | 1 路 RJ45 | 04B 网络服务和部署，实际网口编号待系统核对 |
| USB 转串口 | CH340C 调试接口 | 采集 Linux 控制台和恢复日志，不能直接视为 F411 试验 UART |
| USB HOST | 1 路 | 资料验证和临时外设，当前试验链路不依赖 |
| CAN | 1 路，TJA1050 | 当前项目不作为首版链路，保留后续扩展 |
| RS485 | 1 路，SP3485 | 当前项目不作为首版链路，保留后续扩展 |
| RS232/RS485 选择 | 1 组选择接口 | 使用前必须按丝印和原理图核对跳线状态 |
| TF 卡 | 1 个 | 启动、日志或恢复介质，需与启动拨码和设备树一起确认 |
| 摄像头接口 | 1 个 CSI 接口 | 当前项目不使用 |
| ATK 模块接口 | 1 个，连接 UART3_TXD/RXD | F411 首版试验串口目标接口，使用前核对针序、电平和跳线 |
| JTAG | 1 个 | 调试入口，使用前核对接口方向和电平 |
| 指示与提示 | 蓝色电源灯、红色状态灯、有源蜂鸣器 | 启动和故障观察，具体 GPIO 以设备树和原理图为准 |

### 启动与存储

资料说明该系列底板使用 8 位 BOOT 拨码选择启动介质，支持 SD 卡、eMMC、NAND 和 USB 等路径。当前项目保存了 eMMC 与 NAND 两套 V2.4 固件资料，但没有根据文件名推断板上实际存储器。板上已有系统时，优先从现有系统启动并采集信息，不执行烧录。

### 串口和电平边界

MINI 底板有 USB 转串口调试接口，官方资料将其用于代码调试。F411 首版试验口定位到 `ATK MODULE` 的 UART3_TXD/RXD，USB 转串口接口不作为 F411 控制链路。RS232/RS485 选择跳线必须按丝印和原理图置于断开状态，避免收发器并接 UART3。用户已确认拔下 JP3 两只跳线帽。接口的具体针序、IO 供电域、跳线隔离和空闲电平仍需从 MINI 原理图与实物共同确认，完成前不连接 J15 或上电联调。

## 资料核对结论

| 结论 | 状态 | 证据或限制 |
|---|---|---|
| 开发板系列为 I.MX6ULL MINI | 资料确认 | 正点原子在线硬件资源说明和 MINI 底板原理图资料 |
| MINI 底板为精简版本并带 JTAG | 资料确认 | 官方底板资源说明明确列出裁剪项和 JTAG |
| 实物是 eMMC 还是 NAND 核心板 | 待确认 | 项目同时保存两套启动文件，需看核心板丝印、启动开关和系统日志 |
| 实物底板修订号 | 照片确认 | `ATK-DL6Y2CM V2.2`，见 04B.1 背面丝印记录 |
| Linux 控制台与 F411 试验 UART 的对应关系 | 软件侧已核 | 控制台为 `ttymxc0`，UART3 为 `ttymxc2`，到 ATK 的实际通路待测 |
| 运行系统的 UART、网口和设备节点 | SSH 已核 | `serial2` 指向 `serial@021ec000`，网口为 `eth0` |

## 开发使用建议

1. 先记录底板与核心板丝印，确认 DDR、eMMC/NAND、启动拨码和网口。
2. 不烧录现有系统，先通过 USB 调试串口采集启动日志和系统信息。
3. 用系统日志核对网口、UART、TF 卡和设备树，再决定 04B 的实际设备节点。
4. 在串口电平、引脚复用和独立恢复入口确认前，不连接 F411 试验口。
5. 硬件接线、上电、烧录和串口实板联调都需要通过项目安全检查并获得明确授权。

## 随件资料

- `firmware/atk_v2_4/` 保存 eMMC 与 NAND 两套引导文件、设备树，以及共用的 `zImage` 和根文件系统。
- `firmware/atk_v2_4/SHA256SUMS.txt` 保存固件哈希。工具目录内嵌副本已与固件逐项核对。
- `tools/mfgtool_study/` 是板卡专用 MFGTool 解包目录，包含 `MfgTool2.exe`、USB 驱动、eMMC/NAND 启动脚本和烧录配置。
- `toolchain/` 和 `sysroot/` 保存随板资料中的 Linux 主机交叉编译工具链及 Linaro sysroot，使用边界见 [toolchain/README.md](toolchain/README.md)。
- Windows 原生编译优先使用 Zig 和 `cmake/toolchain_zig_arm_linux.cmake`，最小验证工程位于 `tests/zig_smoke/`。
- 当前待开发清单见 [04B i.MX6ULL 开发计划](../../docs/software/plan_mx6ull.md#当前待开发清单)。
- 这些大文件按本地随件资料管理，根级 `.gitignore` 已排除 `firmware/` 和 `tools/`，避免把二进制包误纳入源码提交。

## 外部资料

- [正点原子 I.MX6U 核心板规格书](https://wiki.alientek.com/docs/Boards/Linux/IMX6U/I.MX6U%20%E6%A0%B8%E5%BF%83%E6%9D%BF%E8%A7%84%E6%A0%BC%E4%B9%A6/)
- [正点原子 I.MX6ULL 核心板硬件参数](https://wiki.alientek.com/docs/Boards/Linux/IMX6U/I.MX6U%20%E6%A0%B8%E5%BF%83%E6%9D%BF%E8%A7%84%E6%A0%BC%E4%B9%A6/hardware/2.1_para/)
- [正点原子 I.MX6U 硬件参考手册中的资源说明](https://wiki.alientek.com/docs/Boards/Linux/IMX6U/I.MX6U%20%E7%A1%AC%E4%BB%B6%E5%8F%82%E8%80%83%E6%89%8B%E5%86%8C/resource_note/)
- [正点原子资料下载中心](https://www.openedv.com/docs/boards/arm-linux/zdyz-i.mx6ull.html)

## 使用边界

当前已完成主机侧 C99 骨架、协议帧解析、会话撤权基础、有界记录队列和可注入 UART 会话客户端的离线构建与测试，证据见 [04B 离线构建与测试记录](../../docs/software/imx6ull_offline_checklist.md)。已在授权范围内通过 SSH 部署并验证回环只读网络服务、开机启动和回退脚本。服务绑定 `127.0.0.1:19090`，不会打开 UART。没有运行烧录工具，也没有接线、上电或发送串口数据。确认板卡版本、DDR 容量、启动介质和接口电平后，才可按 [04B 开发计划](../../docs/software/plan_mx6ull.md) 进行真实 UART 联调。

参数与场景可先在主机侧校验：

```powershell
python software/imx6ull/tools/validate_inputs.py `
  sims/params/params.json sims/params/scenarios/step_2_6_smoke.json
```

- 板卡核查、构建与部署见 [04B 开发计划](../../docs/software/plan_mx6ull.md)。
- 禁能握手、状态、停止和故障回读见 [04C 联调计划](../../docs/software/plan_link.md)。[F411 命令分发](../stm32f411/app/diag_uart.c)支持 D29 四类命令，版本查询仍返回不支持。
- 逐拍控制由 F411 负责，控制算法归 [control/](../control/README.md)。

### 离线诊断入口

`tools/uart_session.py` 提供 POSIX 非阻塞串口端点，`tools/uart_diagnostic.py` 提供 Python 3.11+ 主机侧诊断命令行。板端使用 `tools/uart_diagnostic_legacy.py`，兼容 Python 3.5.1，部署包只携带这份兼容脚本。

在仓库根目录运行 PC 对拍。默认只使用模拟寄存器，不连接开发板。

```powershell
cmake -S software/imx6ull -B build/imx6ull/uart_pc -G Ninja -DIMX6ULL_BUILD_TESTS=ON
cmake --build build/imx6ull/uart_pc --parallel
ctest --test-dir build/imx6ull/uart_pc --output-on-failure
```

单独运行下列命令可在已授权的 `atk-imx6u` 上重放 PC 对拍帧。脚本通过 SSH 标准输入运行工作区版本，自动创建和关闭 PTY，不安装文件、不访问物理串口。诊断 CLI 退出码 0 表示成功，1 表示对端未确认成功（保留响应 JSON），2 表示参数或传输失败。

```powershell
python -B software/imx6ull/tests/uart_cross_check.py build/imx6ull/uart_pc/uart_peer.exe --ssh-pty
```

真实设备使用前仍需完成 [04B 开发计划](../../docs/software/plan_mx6ull.md) 中的针序、电平、协议和安全检查，并获得当前操作的明确授权。

### 只读监测与部署校验

在 Windows 仓库根目录执行。以下两条 SSH 命令只读取板端状态，不安装软件。资源采样每秒一次，CPU 按进程相邻采样的用户态和内核态拍数计算，PID 或启动拍号变化时终止。整包恢复后应输出 `manifest OK`，旧清单差异及快照位置见 [04B 板端记录](../../docs/software/plan_mx6ull.md#04b3-整包部署与回退2027-01-02)。

```powershell
Get-Content -Raw -Encoding utf8 software/imx6ull/tools/board_monitor.py | ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes atk-imx6u 'python3 -B - --count 61 --interval 1'
Get-Content -Raw -Encoding utf8 software/imx6ull/tools/verify_install.py | ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes atk-imx6u 'python3 -B - /opt/dc-servo-lab'
```

构建与打包只写本地。沿用当前板端模板对应的仿真参数文件，不启用试验。

```powershell
$toolchain = (Resolve-Path software/imx6ull/cmake/toolchain_zig_arm_linux.cmake).Path
cmake -S software/imx6ull -B build/imx6ull/monitor_arm -G Ninja "-DCMAKE_TOOLCHAIN_FILE=$toolchain" -DIMX6ULL_BUILD_TESTS=OFF
cmake --build build/imx6ull/monitor_arm --parallel
python -B software/imx6ull/tools/deployment.py --program build/imx6ull/monitor_arm/imx6ull_host --config sims/params/params.json --version 0.1.0 --abi arm-linux-gnueabihf-hard-float-glibc223 --output build/imx6ull/monitor_arm/dc_servo_readonly.zip
```

新版安装脚本会先验证清单和新程序，再备份旧文件。回退脚本使用新版安装时生成的 `.rollback.sha256`，不适用于未生成该文件的旧备份。恢复后请核对回退前保留的目录及存储余量。新 init 脚本将只读服务事件写入 `/var/log/dc-servo-readonly.events.log`，每份 1 MiB、最多 3 份备份。该策略只覆盖事件日志，原标准输出与错误日志仍单独保留。板端 `/var/log` 为临时文件系统，重启前需另行归档证据。

[软件工程总览](../README.md) · [开发进展](../../docs/README.md)
