# 软件工程目录

| 目录 | 职责 | 当前内容 |
|---|---|---|
| [stm32f411/](stm32f411/README.md) | [04A 裸机固件进度表](../docs/software/f411_progress.md) | 五种禁能诊断镜像、主机测试、工程生成和 ELF 检查工具 |
| [imx6ull/](imx6ull/README.md) | 04B Linux 试验主机 | C99 主机骨架、协议解析、会话和有界记录已完成离线验证，板端待核 |
| [control/](control/README.md) | 06 共享 C99 控制内核 | V1/V2、分批回放和主机单测已实现，目标机对拍待 04A.9 |

## 如何找文件

- 从 [main.c](stm32f411/cubemx/base/Src/main.c) 看启动顺序与主循环，从 [app.c](stm32f411/app/app.c) 看任务调度。各配置入口和功能模块见 [F411 工程说明](stm32f411/README.md#从-main-读起)。
- 主机测试在 [tests/](stm32f411/tests/)，模拟外设头文件在 [tests/mocks/](stm32f411/tests/mocks/)。启动、链接和外设初始化文件在 [cubemx/](stm32f411/cubemx/)，HAL、CMSIS 和 Unity 在 [third_party/](stm32f411/third_party/)。本地 `build/` 仅存构建输出与测试结果。
- 通信两端分别归入 F411 和 i.MX6ULL 工程，协议约定见 [04C](../docs/software/plan_link.md)。共享控制算法只维护一份，仿真模型、宿主和参数仍在 [sims/](../sims/)。
- 软件计划和验证记录统一查阅[软件文档](../docs/software/README.md)。当前进度与后续任务见[开发进展](../docs/README.md)。
