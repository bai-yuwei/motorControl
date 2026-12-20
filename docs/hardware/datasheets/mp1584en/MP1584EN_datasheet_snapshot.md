# MP1584EN 数据手册归档摘要

来源：Monolithic Power Systems 官方 MP1584 Rev. 1.0 数据手册。

官方页面：[MP1584EN datasheet](https://www.monolithicpower.com/en/documentview/productdocument/index/version/2/document_type/Datasheet/lang/en/sku/MP1584EN-LF-Z/document_id/204/)

## 关键参数

- 型号 MP1584EN，SOIC8E，带裸露散热焊盘。
- 输入工作范围 4.5–28 V，输出设定范围 0.8–25 V。
- 开关频率由 FREQ 电阻设定，最高约 1.5 MHz。
- 反馈基准 0.8 V 典型值。
- 上管导通电阻 150 mΩ 典型值，电流限制 4.7 A 典型值。
- 工作结温 −20–125 °C。
- SOIC8E 热阻约 θJA 50 °C/W，θJC 10 °C/W，测试条件为四层板。

## 引脚

| 引脚 | 名称 | 连接 |
|---:|---|---|
| 1 | SW | 开关节点，连接电感和肖特基二极管 |
| 2 | EN | 绝对最大 6 V，禁止直连 12 V。R5 100 kΩ 和 R6 24.9 kΩ 分压使能 |
| 3 | COMP | 串联补偿网络到 GND |
| 4 | FB | 输出分压中点 |
| 5 | GND | 地和裸露焊盘，接完整地平面 |
| 6 | FREQ | 频率设定电阻到 GND |
| 7 | VIN | `+12V_BUS`，旁路电容必须贴近 |
| 8 | BST | 自举电容接 SW |

## 本项目 12 V 转 5 V 设计值

依据 MPS MP1584 Rev. 1.0 第 15 页图 4 及 [Rev B 电源说明](../../../../hardware/base_board/mp1584_power_stage.md)。原厂已将此料标为 NRND。

- R1 210 kΩ、R2 40.2 kΩ，按 0.8 V 基准估算约 4.98 V。
- R4 100 kΩ，典型约 900 kHz。L1 15 µH，D2 为 B340A，D1 用 SS54 防反接。
- 输入 10 µF/50 V 与 100 nF，输出 22 µF/16 V 与 100 nF。
- COMP 通过 C6 150 pF 和 R3 100 kΩ 串联到地，C7 预留不装。

## 布局硬约束

1. `VIN–输入电容–GND`、`SW–D2–GND` 和 `SW–L1–输出电容` 三个高 di/dt 回路必须最短。
2. SW 铜箔只覆盖功率回路所需面积，远离 FB、COMP、I2C 和 ADC 走线。
3. FB 分压从输出电容正端 Kelvin 引出，远离电感和 SW。
4. 裸露焊盘接双面地平面，导热孔避开锡膏窗。
5. 板载 12 V 输入先经过 SS54 防反接，再进入 MP1584EN VIN。

本摘要用于工程设计输入。打样前仍需按官方原始 PDF 的具体应用电路和器件额定值复核，不能把“3 A”理解为任何散热条件下的连续输出能力。
