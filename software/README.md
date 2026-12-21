# 软件工程目录

| 目录 | 职责 | 当前内容 |
|---|---|---|
| [stm32f411/](stm32f411/README.md) | [04A 裸机固件进度表](../docs/software/f411_progress.md) | 五种禁能诊断镜像、主机测试、工程生成和 ELF 检查工具 |
| [imx6ull/](imx6ull/README.md) | 04B Linux 试验主机 | 板卡核对与开发入口，尚无可执行程序 |
| [control/](control/README.md) | 06 共享 C99 控制内核 | 已确认源码位置和 V1、V2 范围，算法待实现 |

## 如何找文件

- 修改固件时从 [app/app.c](stm32f411/app/app.c) 看启动和调度。外设读写在 [driver/](stm32f411/driver/)，诊断与输出互锁在 [middleware/](stm32f411/middleware/)。
- 主机测试在 [tests/](stm32f411/tests/)，模拟外设头文件在 [tests/mocks/](stm32f411/tests/mocks/)。构建产物和 CubeMX 生成副本留在各工程的本地 `build/`。
- 通信两端分别归入 F411 和 i.MX6ULL 工程，协议约定见 [04C](../docs/software/plan_link.md)。共享控制算法只维护一份，仿真模型、宿主和参数仍在 [sims/](../sims/)。
- 软件计划和验证记录统一查阅[软件文档](../docs/software/README.md)。当前进度与后续任务见[开发进展](../docs/README.md)。
