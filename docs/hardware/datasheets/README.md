# 外购器件资料库

按 [D12](../../common/design_decisions.md) 归档商品页、厂家资料和项目摘录。接线以 [Rev B 接口表](../../../hardware/base_board/design_spec.md)和[接线检查单](../wiring_diagram.md)为准，孔位按[底板试配记录](../../../structure/base_plate_review.md)复核。

| 器件 | 本地资料 | 来源与使用范围 |
|---|---|---|
| E1 减速电机 | [JGB37-520](jgb37_motor/README.md) · [支架尺寸图](jgb37_motor/bracket_dimensions.png) | 威恒传动商品页，核对法兰和支架 |
| E2 驱动板 | [BTS7960 / IBT-2](bts7960/README.md) · [模块 PDF](bts7960/ibt_2_module.pdf) | 优信电子商品页与模块资料，PDF 第 3 页用于估算安装孔距 |
| E3 核心板 | [WeAct F411 V3.1](weact_f411/README.md) · [引脚图](weact_f411/stm32f4x1_pinout.png) | WeAct 官方仓库，核对版本、排针与板形 |
| E4 磁编码器 | [AS5600 模块](as5600/README.md) | 优信电子商品页与芯片手册摘录 |
| E5、E6 测力 | [HX711 与旧选型](hx711_loadcell/README.md) · [梁尺寸图](hx711_loadcell/spec_dimensions.png) | 明武量子与信泰微资料。v0.18 的 E5 采用 5 kg 梁，E6 采用 TAL221 1 kg，见[双路测力说明](../../../structure/force_sensors.md) |
| 降压电源 | [MP1584EN 芯片手册摘要](mp1584en/datasheet_snapshot.md) · [成品模块 PDF](mp1584en/buck_module.pdf) | Rev B 采用[板载降压电路](../../../hardware/base_board/mp1584_power_stage.md)，成品模块仅供参考 |

E1–E5 的早期资料采集于 2026-12-12，称重梁资料补充于 2026-12-13。快照保留当时的选型信息，采购与验收请查 [03 计划](../plan_step3.md)。
