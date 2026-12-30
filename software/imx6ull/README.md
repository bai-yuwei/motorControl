# i.MX6ULL Linux 试验主机

本目录归 04B，负责 Linux 端串口会话、试验编排、参数管理、采集和回放工具。已整理正点原子阿尔法 Linux 开发板 V2.4 及以后底板的本地恢复资料，板卡实物子型号、存储介质、BSP 和 UART 电平仍待 04B.1 核对。

## 随件资料

- `firmware/atk_v2_4/` 保存 eMMC 与 NAND 两套引导文件、设备树，以及共用的 `zImage` 和根文件系统。
- `firmware/atk_v2_4/SHA256SUMS.txt` 保存固件哈希。工具目录内嵌副本已与固件逐项核对。
- `tools/mfgtool_study/` 是板卡专用 MFGTool 解包目录，包含 `MfgTool2.exe`、USB 驱动、eMMC/NAND 启动脚本和烧录配置。
- `toolchain/` 和 `sysroot/` 保存随板资料中的 Linux 主机交叉编译工具链及 Linaro sysroot，使用边界见 [toolchain/README.md](toolchain/README.md)。
- Windows 原生编译优先使用 Zig 和 `cmake/toolchain_zig_arm_linux.cmake`，最小验证工程位于 `tests/zig_smoke/`。
- 当前待开发清单见 [04B i.MX6ULL 开发计划](../../docs/software/plan_mx6ull.md#当前待开发清单)。
- 这些大文件按本地随件资料管理，根级 `.gitignore` 已排除 `firmware/` 和 `tools/`，避免把二进制包误纳入源码提交。

## 使用边界

当前只完成离线资料整理和哈希核对，没有运行烧录工具，也没有连接、上电或驱动开发板。确认板卡版本、DDR 容量、启动介质和接口电平后，才可按 [04B 开发计划](../../docs/software/plan_mx6ull.md) 进行恢复和启动验证。

- 板卡核查、构建与部署见 [04B 开发计划](../../docs/software/plan_mx6ull.md)。
- 禁能握手、状态、停止和故障回读见 [04C 联调计划](../../docs/software/plan_link.md)。当前 [F411 镜像](../stm32f411/README.md)仅输出文本诊断，尚不接收命令。
- 逐拍控制由 F411 负责，控制算法归 [control/](../control/README.md)。

[软件工程总览](../README.md) · [开发进展](../../docs/README.md)
