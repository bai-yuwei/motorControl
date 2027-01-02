# D22 Rev B · 装配接线与检查

以[接口装配说明](../../hardware/base_board/design_spec.md)和[逐焊盘网表](../../hardware/base_board/netlist.csv)为准。按方焊盘定位 1 脚，线束对插视角要查镜像。旧 D18 直插表停用。所有改线均先断电。

## 1. 上电与功率路径

1. 先做[到板检查](board_bringup.md)，普通适配器不得直连首测。限流、独立断能和安全限值确认并获准后，按[首次上电顺序](../../hardware/base_board/mp1584_power_stage.md)移除核心板、外设和驱动，断开 USB、JP17–19。J1 中心正 12 V，J2 为开关回路，使用额定至少 12 V DC、5 A 的开关和线束，禁止接地。限流测 TP1、TP2 对 TP3，完成 A3 空载、负载、波形及温升验收后再断电装板。
2. J6/J7 安装 F411。USB 调试断开 JP19，独立供电先拔 USB 再接 JP19。核查外设掉电反灌和 3.3 V 负载。J8 顺序为 3V3、DIO、CLK、GND，J9 为 3V3、GND、DIO、CLK。ST-Link 从 J9 接入，参考脚不能接另一电源输出。
3. J3 接驱动 B+/B−，J4 接桥 M+/M−。J5 电机在 04A.8 前保持断开，M− 禁接地。J10 按脚号 1–8 为 5V、GND、R_IS、L_IS、R_EN、L_EN、RPWM、LPWM。JP17/18 闭合才把使能接至 3.3 V，MCU 无法拉低使能。检查驱动强上拉和逻辑兼容性。
4. J10.7/8 接 PA8/PA9。示波器查上电、复位、换向和关断。J10.3/4 经 RC 到 PA5/PA1，RC 不保护过压。先隔离 MCU 验证最大幅值，超范围须先整改。禁止用双低代替独立断能。

## 2. 观测与通信

| 接口 | 按脚号顺序 | 核实内容 |
|---|---|---|
| J13 霍尔 | 3V3、GND、A、B | PA6/PA7，先确认编码器支持 3.3 V、上拉和幅值 |
| J14 AS5600 | 3V3、GND、SCL、SDA | PB8/PB9，核实上拉、磁场、方向、跨零及地址 0x36 |
| J11 E5 | 5V、3V3、GND、DT、SCK | PB1/PB0，5 kg 导轮梁 |
| J12 E6 | 5V、3V3、GND、DT、SCK | PB13/PB12，TAL221 1 kg，禁用 SPI2 冲突复用 |
| J15 串口 | 3V3 参考、GND、TX、RX | 对端默认使用正点原子 MINI 的 `ATK MODULE`/UART3。PA2/J15.3 到对端 RX，PA3/J15.4 接对端 TX，共地。J15.1 仅作 3V3 电平参考，不作供电。先按 [04B.1](../software/plan_mx6ull.md) 核对针序、电平、跳线和控制台占用。电平不符加转换器，禁止直连 RS-232 或 RS485 |

J16 和 R13 默认不装，PA4 不作力观测。双 HX711 及标定见下文。

### 两块独立 HX711，v0.18

| 信号 | E5 电机侧 | E6 夹纸台 |
|---|---|---|
| DT / DOUT | PB1 | PB13 |
| PD_SCK | PB0 | PB12 |
| VCC 模拟电源 | 5 V | 5 V |
| VDD 数字电源 | 3.3 V | 3.3 V |
| GND | 共地 | 共地 |
| E+、E−、A+、A− | 5 kg 梁，按厂家桥线图 | TAL221 红、黑、绿、白 |

按 [SparkFun SEN-13879 双电源 HX711 资料](datasheets/sparkfun_hx711_sen13879/README.md)和 [官方 Hookup Guide](https://learn.sparkfun.com/tutorials/load-cell-amplifier-hx711-breakout-hookup-guide) 选型，要求 VCC、VDD 分离且支持 RATE 高档。仅 VCC 的 5 V 板不能直接照此接入。两块分别设 A 通道增益 128、80 SPS。PB12/13 专用，不同时启用 SPI2。旧 PA4 分压支路取消。按 M2 试配要求用绝缘胶座固定。

### 采样与标定

DT 下降沿分别记时间戳，时钟常低，按 [HX711 手册](https://cdn.sparkfun.com/datasheets/Sensors/ForceFlex/hx711_english.pdf) 读有符号 24 位，A128 每次共 25 个时钟。采集任务不阻塞控制中断。分别记录去皮值、斜率和标定日期。若在最终绳路上以已知张力直接标定 E5，不再二次除以 0.654。两板并非同步，日志对齐按实测时间戳。


## 3. 记录

按 [03C](plan_step3.md) 逐项记录板号、跳线状态、端子线色、通断、电压、波形文件和结论。03 不给电机通电。首次转动按 [04A.8](../software/plan_step6.md) 执行。
