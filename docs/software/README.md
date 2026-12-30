# 软件开发文档

这里集中维护 STM32F411 固件、i.MX6ULL Linux 工具和两端通信的计划与验证记录。查看已完成功能和待办事项，请先读[开发进展总览](../README.md)。

| 要查的内容 | 文档 |
|---|---|
| 按 driver、middleware、app 查每项功能的开发状态和实板待验项 | **[STM32F411 程序开发进度表](f411_progress.md)** |
| STM32 的开发顺序、引脚分配、采样时序、保护逻辑和验收条件 | [04A · STM32F411 固件开发计划](plan_step6.md) |
| 如何生成工程、编译五种禁能镜像、运行主机测试和解读串口输出 | [04A · 固件构建与验证记录](f411_build.md) |
| 04A 离线构建、10 个预设、ELF 检查和证据归档 | [04A · 离线构建与测试清单](f411_offline_checklist.md) |
| Linux 板卡准备、工具链、记录与回放、联网验收 | [04B · i.MX6ULL 开发计划](plan_mx6ull.md) |
| i.MX6ULL 主机离线构建、协议和记录测试 | [04B · 离线构建与测试记录](imx6ull_offline_checklist.md) |
| 串口会话、参数校验、断链停机、日志吞吐量与联调顺序 | [04C · 通信与双端联调计划](plan_link.md) |
| SoC–MCU 帧格式、命令载荷、状态机和超时草案 | [SoC–MCU 串口通信协议草案](uart_protocol.md) |

## 相关入口

- [软件工程总览](../../software/README.md) · [STM32F411](../../software/stm32f411/README.md) · [i.MX6ULL](../../software/imx6ull/README.md) · [共享控制内核](../../software/control/README.md)
- [Rev B 接线表](../hardware/wiring_diagram.md) · [装配与无动力验收](../hardware/plan_step3.md)
- [控制算法与仿真计划](../sim/plan_control.md) · [跨阶段验收矩阵](../common/acceptance.md)
