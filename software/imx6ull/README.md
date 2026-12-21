# i.MX6ULL Linux 试验主机

本目录归 04B，负责 Linux 端串口会话、试验编排、参数管理、采集和回放工具。目前仅有目录说明，板卡子型号、BSP、UART 电平与 Linux SDK 仍待核对。

- 板卡核查、构建与部署见 [04B 开发计划](../../docs/software/plan_mx6ull.md)。
- 禁能握手、状态、停止和故障回读见 [04C 联调计划](../../docs/software/plan_link.md)。当前 [F411 镜像](../stm32f411/README.md)仅输出文本诊断，尚不接收命令。
- 逐拍控制由 F411 负责，控制算法归 [control/](../control/README.md)。

[软件工程总览](../README.md) · [开发进展](../../docs/README.md)
