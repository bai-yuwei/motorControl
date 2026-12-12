# base_board 电气层底板设计笔记（D18 / 步骤③ 3.2）

> 状态：设计执行中（B 阶段设计数据包）。本文件是 KiCad 工程（`base_board.kicad_sch` / `base_board.kicad_pcb`）的**唯一网表与 BOM 事实源**，原理图与 PCB 均据此生成。
> 依据：`docs/hardware/pcb_base_board.md`（D18 附档，§2 电源树 / §3 引脚映射 / §4 BOM 骨架）、`docs/hardware/datasheets/`（器件资料快照）。
> 工具链：KiCad 8（助手生成文本工程 + `kicad-cli` 校验）+ Freerouting 自动布线。工程落位 `hardware/base_board/`（D11 v0.4）。
> 语言：简体中文（代码标识符/引脚名/型号保留英文）。

## 0. 全局约定

- **板框**：≤100×100 mm，2 层，起排目标 100×80；板厚 1.6 mm、1 oz 铜（嘉立创默认）。
- **网络命名**：电源 `+12V_BUS` / `+5V` / `+3V3`；地 `GND`；信号用功能名（如 `RPWM`、`ENC_A`）。
- **连接器丝印**：每个对外接口板边印功能名 + 引脚序，避免装配反接。
- **隔离柱**：4 角 M3 孔，孔位随最终板框定稿，叠装在亚克力 M2 底板上方 10–15 mm。

## 1. 电源子系统网表

```
J1 DC-005（板载，5.5×2.5 中心正极）
  ├ pin(中心) → +12V_RAW
  └ pin(外壳) → GND
SW1 KCD1 船形开关（单刀）
  ├ +12V_RAW → SW1.1
  └ SW1.2 → +12V_SW
D1 SS54 肖特基（串联防反接）
  ├ 阳极 → +12V_SW
  └ 阴极 → +12V_BUS          ; 压降 ~0.4 V
+12V_BUS 分配：
  ├ → J_PWR1 螺钉端子 B+（BTS7960 功率输入）
  ├ → J_PWR1 B−（接 GND，见下）
  ├ → U1 MP1584EN VIN
  └ → C_IN（输入滤波电解 100 µF/25V + 0.1 µF 陶瓷）
GND 分配：DC-005 外壳、BTS7960 B−、MP1584 GND、各连接器 GND 脚、F411 GND 共地（单点星形于电源区）。

U1 MP1584EN（SOP-8 降压，12V→5V）：
  VIN → +12V_BUS；GND → GND；EN → +12V_BUS（常使能，或经 100k 上电延时）；
  SW → L1（22 µH 功率电感）→ +5V；FB → R_FB1/R_FB2 分压自 +5V；
  输出电容 C_OUT 22 µF×2 + 0.1 µF。
  注：MP1584EN 具体引脚号与外围（电感值/分压电阻/补偿）以官方 datasheet 为准；
      datasheets/ 暂无 MP1584EN 快照 —— 建符号前需补抓（见 §8 风险）。默认输出调至 5.0 V。
+5V 分配：
  ├ → HX711 模块 VCC（J_HX 排母 5V 脚）
  ├ → BTS7960 逻辑 VCC（J_BTS 排母 VCC 脚）
  └ → J_F411 排母 5V 脚（F411 板载 LDO ME6231 转 3.3V，供板外 3V3 负载）
+3V3（取自 F411 排母 3V3 脚，仅小电流负载）：
  ├ → AS5600 VCC、编码器 A/B 上拉、R_EN/L_EN 使能、FSR 分压上拉、SWD 排针 3V3
  └ 注：3V3 由 F411 板载 LDO 供，勿外挂大电流负载（LDO ME6231 上限约 150 mA）。
```

## 2. F411 连接器（J_F411，2×20 排母）网表

> 排针孔位物理顺序以 `datasheets/weact_f411/STM32F4x1_PinoutDiagram_RichardBalint.png` 为准；KiCad 封装用官方 WeAct F411 BlackPill footprint（2×20 @2.54）。下表按 **STM32 引脚名** 定义网络，与孔位序号在原理图封装里一一对应。

| STM32 引脚 | 网络名 | 方向 | 连接/说明 |
|---|---|---|---|
| PA8 | `RPWM` | 出 | → J_BTS RPWM（TIM1_CH1） |
| PA9 | `LPWM` | 出 | → J_BTS LPWM（TIM1_CH2） |
| PA6 | `ENC_A` | 入 | 电机霍尔编码器 A（TIM3_CH1），R_ENC 10 kΩ 上拉→+3V3 |
| PA7 | `ENC_B` | 入 | 电机霍尔编码器 B（TIM3_CH2），R_ENC 10 kΩ 上拉→+3V3 |
| PB8 | `I2C_SCL` | 双向 | AS5600 SCL（I2C1），R_I2C 4.7 kΩ 上拉→+3V3 |
| PB9 | `I2C_SDA` | 双向 | AS5600 SDA（I2C1），R_I2C 4.7 kΩ 上拉→+3V3 |
| PB0 | `HX_SCK` | 出 | HX711 SCK |
| PB1 | `HX_DT` | 入 | HX711 DOUT |
| PA5 | `R_IS_ADC` | 入 | **BTS7960 R_IS 电流检测（见 §7 冲突处理，原 PA0 改 PA5）**，经 RC 低通 |
| PA1 | `L_IS_ADC` | 入 | BTS7960 L_IS 电流检测，经 RC 低通 |
| PA4 | `FSR_ADC` | 入 | FSR 分压中点（ADC），FSR 上拉→+3V3 + R_FSR 10 kΩ 下拉→GND |
| PA2 | `UART_TX_TO_6ULL` | 出 | → J_DBG 排针（USART2_TX，对 6ULL RX） |
| PA3 | `UART_RX_FROM_6ULL` | 入 | ← J_DBG 排针（USART2_RX，对 6ULL TX） |
| PA13 | `SWDIO` | 双向 | → J_SWD 排针 |
| PA14 | `SWCLK` | 出 | → J_SWD 排针 |
| 3V3 | `+3V3` | 电源 | F411 输出 3.3V，供板外小电流负载 |
| 5V | `+5V` | 电源 | 板载降压输入 F411 5V |
| GND | `GND` | 地 | 共地 |
| RST | `NRST` | — | 引至 SWD 排针可选（默认悬空，F411 板载已处理） |

> 未列出的 F411 引脚（VBAT、BOOT0、PC13/14/15、PB3/4/5/6/7、PA10/11/12/15、PB10–PB15 等）**本板不接**，排母对应孔留空（仅 F411 插接用，不外引）。

## 3. BTS7960 连接器（J_BTS，2×4 排母）网表

> 控制排针 8Pin，序按 `datasheets/bts7960/README.md`：上排 VCC/R_IS/R_EN/RPWM，下排 GND/L_IS/L_EN/LPWM。

| 模块引脚 | 网络名 | 连接 |
|---|---|---|
| VCC | `+5V` | 逻辑电源 |
| GND | `GND` | 共地 |
| RPWM | `RPWM` | ← PA8 |
| LPWM | `LPWM` | ← PA9 |
| R_EN | `EN_R` | ← +3V3（经跳线 JP_EN，可断做安全锁） |
| L_EN | `EN_L` | ← +3V3（同 JP_EN） |
| R_IS | `R_IS_RAW` | → RC 低通 → PA5（见 §7） |
| L_IS | `L_IS_RAW` | → RC 低通 → PA1 |

功率螺钉端子（大电流，独立于控制排母）：
- `J_PWR1`（2P，5.0 mm）：B+ ← `+12V_BUS`，B− → `GND`
- `J_MOTOR`（2P，5.0 mm）：M+ / M− → 电机电源端子（≥3 mm 走线 + 过孔阵列）

## 4. 传感器连接器网表

| 连接器 | 引脚 | 网络 | 说明 |
|---|---|---|---|
| J_ENC（1×4 排母/座） | 1 VCC | `+5V` | 电机霍尔编码器供电（3.3–5V 兼容，取 5V） |
| | 2 GND | `GND` | |
| | 3 A | `ENC_A` | ← PA6（板上 10k 上拉） |
| | 4 B | `ENC_B` | ← PA7（板上 10k 上拉） |
| J_AS（1×4） | 1 VCC | `+3V3` | AS5600 供电 3.3V |
| | 2 GND | `GND` | |
| | 3 SCL | `I2C_SCL` | ← PB8（4.7k 上拉） |
| | 4 SDA | `I2C_SDA` | ← PB9（4.7k 上拉） |
| J_HX（1×4） | 1 VCC | `+5V` | HX711 供电 5V |
| | 2 GND | `GND` | |
| | 3 DT | `HX_DT` | ← PB1 |
| | 4 SCK | `HX_SCK` | ← PB0 |
| J_LOADCELL（2×2 螺钉端子） | E+ | `LC_E+` | 悬臂梁激励+（红）→ HX711 模块传感器侧 |
| | E− | `LC_E−` | 激励−（黑） |
| | S+ | `LC_S+` | 信号+（绿） |
| | S− | `LC_S−` | 信号−（白） |
| J_FSR（1×2 端子） | 1 | `FSR_TOP` | FSR 上端接 +3V3（经 R_FSR_TOP）；下端→`FSR_ADC` |
| | 2 | `FSR_ADC` | → PA4；板上 R_FSR 10 kΩ 下拉到 GND |
| J_DBG（1×4 排针，6ULL） | 1 | `+5V` | 6ULL 侧参考（电平匹配 H4 核实） |
| | 2 | `GND` | |
| | 3 | `UART_TX_TO_6ULL` | F411 TX → 6ULL RX |
| | 4 | `UART_RX_FROM_6ULL` | F411 RX ← 6ULL TX |
| J_SWD（1×4 排针，ST-Link） | 1 | `+3V3` | |
| | 2 | `SWDIO` | PA13 |
| | 3 | `SWCLK` | PA14 |
| | 4 | `GND` | |

> 张力梁 4 线经螺钉端子进 HX711 模块传感器侧（HX711 模块本身插在 J_HX 之外，其传感器焊盘接 `LC_*`）。实际接线：称重梁 → 板载 J_LOADCELL → 走线 → HX711 模块（模块插 J_HX 提供数字侧 DT/SCK/VCC/GND）。

## 5. 板载无源件清单

| 位号 | 值 | 封装 | 网络 | 用途 |
|---|---|---|---|---|
| R_ENC_A / R_ENC_B | 10 kΩ | 0805 | ENC_A/ENC_B → +3V3 | 编码器 AB 上拉 |
| R_I2C_SCL / R_I2C_SDA | 4.7 kΩ | 0805 | I2C → +3V3 | I2C1 上拉 |
| R_RIS / R_LIS | 1 kΩ | 0805 | R_IS_RAW→R_IS_ADC / L_IS_RAW→L_IS_ADC | 电流检测串阻 |
| C_RIS / C_LIS | 100 nF | 0805 | R_IS_ADC/L_IS_ADC → GND | RC 低通（f≈1.6 kHz） |
| R_FSR_TOP | （按 FSR 选型定，默认 10 kΩ 参考） | 0805 | +3V3→FSR_TOP | FSR 分压上臂 |
| R_FSR | 10 kΩ | 0805 | FSR_ADC → GND | FSR 分压下臂 |
| JP_EN | 2P 排针 + 跳线帽 | 2.54 | +3V3 ↔ EN_R/EN_L | 使能安全锁（断开=驱动关） |
| C_IN | 100 µF/25V + 0.1 µF | 电解+0805 | +12V_BUS → GND | 降压输入滤波 |
| C_OUT | 22 µF×2 + 0.1 µF | 电解+0805 | +5V → GND | 降压输出滤波 |
| L1 | 22 µH 功率电感 | 按 MP1584 datasheet | U1.SW → +5V | 降压储能（值以 datasheet 为准） |
| R_FB1/R_FB2 | 按 datasheet（默认输出 5V） | 0805 | +5V→FB→GND | 反馈分压 |

## 6. 布局规划（分区，≤100×100 / 目标 100×80）

```
┌───────────────────────────────────────────────┐
│ [电源区 左上]              [F411 区 右上]        │
│  J1 DC-005  SW1 KCD1       J_F411 2×20 竖放     │
│  D1 SS54    U1 MP1584      (52.4×20.8 包络)     │
│  L1 C_IN C_OUT             J_DBG J_SWD 排针→右边 │
│                                               │
│ [BTS7960 区 下方居中]        [传感器端子区 左/下边]│
│  J_BTS 2×4 排母              J_ENC J_AS J_HX     │
│  (50×50 模块悬于板上方)       J_LOADCELL J_FSR    │
│  J_PWR1 J_MOTOR 螺钉端子(粗走线靠左/下板边)       │
│                                               │
│ ○ M3 隔离柱孔 ×4（四角）                        │
└───────────────────────────────────────────────┘
```
- 12V 主回路（J1→SW1→D1→U1 / J_PWR1）与 M+/M− 走线 ≥3 mm + 过孔阵列，路径最短。
- 全部对外接口靠板边，方向朝外便于接线。
- 电流检测 RC、编码器/I2C 上拉靠近对应连接器与 F411 引脚。

## 7. PA0 / KEY 冲突处理（**已定稿 2026-12-12：改用 PA5**）

- **问题**：`pcb_base_board.md` §3 原将 R_IS 电流检测分配给 **PA0**。但 WeAct F411 BlackPill 的 PA0 兼作板载 **KEY** 按键脚（板上带上拉电阻到 3V3 + 按键到 GND，见 `datasheets/weact_f411/README.md`）。若 PA0 同时作 R_IS 的 ADC 输入，板载上拉会与电流检测的 RC 分压网络并联，污染采样、引入偏置误差。
- **定稿方案（用户 2026-12-12 拍板）**：R_IS 改用 **PA5（ADC123_IN5）**——PA5 在本设计中空闲、具备 ADC 能力、无板载复用冲突。L_IS 维持 PA1（无冲突）。
- **影响**：仅原理图一处网络改名（`R_IS_ADC` 由 PA0→PA5），`pcb_base_board.md` §3 引脚映射表已同步更新；不改器件、不改采购。
- **被拒备选**：保留 PA0 + 装配后禁用 KEY（脆弱，采样受板载上拉污染，否决）。

## 8. BOM（板级器件，并入 3.3 采购合单）

> C 编号列**不臆造**：下单前在立创商城按"型号+封装"检索确认（立创商城/嘉立创下单页可直接搜型号）。价格为估算，以实付为准。

| 类别 | 型号/规格 | 封装 | 数量 | 立创商城检索词 | 约价 |
|---|---|---|---|---|---|
| 电源座 | DC-005 5.5×2.5 卧贴/直插 | 板载 | 1 | DC-005 2.5 电源座 | 1–2 |
| 开关 | KCD1 船形开关（带灯可选） | 面板开孔 | 1 | KCD1 船型开关 | 1–2 |
| 防反接 | SS54（5A/40V 肖特基） | SMA(DO-214AC) | 1 | SS54 肖特基 | 0.3 |
| 降压 | MP1584EN | SOP-8 | 1 | MP1584EN | 1–2 |
| 电感 | 22 µH 功率电感（按 datasheet） | 插件/贴片 | 1 | 22uH 功率电感 | 0.5 |
| 二极管 | SS34（续流，若 datasheet 要求） | SMA | 1 | SS34 | 0.2 |
| 电解 | 100 µF/25V、22 µF/25V | 直插 | 各 2 | 铝电解 | 1 |
| 陶瓷 | 0.1 µF 50V | 0805 | ~10 | 0805 104 | 1 |
| 电阻 | 10 k、4.7 k、1 k、反馈分压 | 0805 | 各若干 | 0805 电阻包 | 2 |
| 排母 | 2×20（F411） | 2.54 | 1 | 2.54 排母 2×20 | 1 |
| 排母 | 2×4（BTS7960） | 2.54 | 1 | 2.54 排母 2×4 | 0.5 |
| 排母 | 1×4（HX/AS/ENC） | 2.54 | 3 | 2.54 排针/母 1×4 | 1.5 |
| 排针 | 1×4（DBG/SWD） | 2.54 | 2 | 2.54 排针 1×4 | 1 |
| 跳线 | JP_EN 2P + 帽 | 2.54 | 1 | 跳线帽 2P | 0.5 |
| 端子 | KF301-5.0 螺钉端子 2P | 5.0 mm | 4 | KF301 5.0 端子 | 4 |
| 隔离柱 | M3 铜柱/尼龙柱 10–15 mm | — | 4 套 | M3 隔离柱 | 3 |
| PCB | 100×80（≤100×100）2 层 ×5 | — | 5 | 嘉立创打样 | 5–15 |

**板级合计**：约 25–45 元（含打样），符合 D18「PCB 打样 + 板级器件 30–50 元」口径。

## 9. 设计规则（KiCad net class，写入 .kicad_pro）

| Net class | 成员网络 | 最小线宽 |  clearance | 备注 |
|---|---|---|---|---|
| POWER_12V | +12V_BUS, +12V_SW, B+/B− | 3 mm | 0.3 mm | 1 oz，加大电流过孔阵列 |
| MOTOR | M+, M− | 3 mm | 0.3 mm | 短粗，靠近端子 |
| POWER_5V | +5V | 1.0 mm | 0.25 mm | |
| POWER_3V3 | +3V3 | 0.5 mm | 0.25 mm | 小电流 |
| SIGNAL | 全部信号/ADC/I2C/UART | 0.254 mm | 0.2 mm | 默认 |
| GND | GND | 铺铜 | — | 顶层+底层地平面，短回流 |

## 10. 嘉立创下单参数

- 层数 2、板厚 1.6 mm、铜厚 1 oz、阻焊颜色任意（默认绿）、尺寸按定稿（≤100×100）、数量 5 片、工艺默认。

## 11. 待办 / 风险

1. **PA0→PA5 冲突**（§7）——待用户拍板，影响网表与原理图。
2. **MP1584EN datasheet 缺失**——`datasheets/` 无该芯片快照，建符号/外围前需抓官方 datasheet 补入 `datasheets/mp1584/`（走 D12 datasheets 既有登记，不新增目录）。
3. **BTS7960 排针物理序**——已按 datasheets/bts7960 README 文字，实物到货核对（下排 8–5 反序易错）。
4. **DC 接头 5.5×2.5 vs 2.1**——板载 DC-005 定 2.5，家中适配器到货试插（purchase_records §E8）。
5. **6ULL 串口电平**——F411 为 3.3V，6ULL UART 电平 H4 装配核实，必要时加电平转换（本板暂直连预留）。
