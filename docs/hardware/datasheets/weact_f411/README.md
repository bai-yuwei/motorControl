# WeAct STM32F411CEU6 BlackPill V3.1 资料（E3）

> 来源：[Gitee 官方仓库](https://gitee.com/WeActStudio/WeActStudio.MiniSTM32F4x1)（master，2026-12-12 抓取快照）
> 购买：WeAct Studio 官方淘宝店，V3.1 沉金版（注意：无 Logo/版本号为盗版）

## 文件清单

| 文件 | 内容 |
|---|---|
| [F411 引脚图](stm32f4x1_pinout.png) | **引脚图（PCB 设计主依据）**——2×20 排针全引脚映射（Richard Balint 绘制，官方 README 引用） |
| [version_logo.png](version_logo.png) | 版本标识图（Logo + 版本号位置，真伪鉴别） |
| [board_shape_v30.png](board_shape_v30.png) | 板外形尺寸图（V3.0 起尺寸与引脚定义与 V3.1 一致） |
| [board_3d.jpg](board_3d.jpg) | 板 3D 视图 |
| [hardware_readme_snapshot.md](hardware_readme_snapshot.md) | Hardware/README.md 快照（版本历史：V3.1 更换 LDO 为 ME6231A33M3G，背面短路焊盘，USB C 支持 5V 输出） |
| [repo_readme_snapshot.md](repo_readme_snapshot.md) | 仓库根 README 快照（芯片参数、ISP/HID Bootloader 用法） |

## PCB 设计关键输入（D18）

- 排针：2×20 @2.54 mm；KEY=PA0（输入上拉）、LED=PC13（推挽输出）
- 板载 LDO：ME6231A33M3G（V3.1），5V→3.3V
- 尺寸：约 52.4×20.8 mm，板厚 1.6 mm（V2.0 起）
- 设计核对项：引脚物理位置以 PinoutDiagram 为准，布局时逐脚核对

## 快照保留说明

- `hardware_readme_snapshot.md` / `repo_readme_snapshot.md` 保留抓取当日原文和上游相对路径。离线查图请使用上表，未收录的附件见官方仓库。
