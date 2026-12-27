# SparkFun Load Cell Amplifier - HX711（SEN-13879）

本目录保存 SparkFun 官方资料和本项目的兼容性核对。购物车截图显示的独立模块名称为 **SparkFun Load Cell Amplifier - HX711**，SKU **SEN-13879**。它与 E5 的 `HX711 + 5KG` 套件分开，作为 E6 TAL221 1 kg 传感器的第二块 HX711。

## 官方资料

- [SparkFun 产品页（本地 HTML 快照）](sparkfun_product_13879.html) · [在线页面](https://www.sparkfun.com/products/13879)
- [官方 Hookup Guide（本地 HTML 快照）](sparkfun_hookup_guide.html) · [在线页面](https://learn.sparkfun.com/tutorials/load-cell-amplifier-hx711-breakout-hookup-guide)
- [SparkFun 官方 GitHub 说明](sparkfun_repo_readme.md) · [仓库](https://github.com/sparkfun/HX711-Load-Cell-Amplifier)
- [官方原理图](SparkFun_HX711_Load_Cell.sch)
- [官方 Eagle 板文件](SparkFun_HX711_Load_Cell.brd)
- [HX711 芯片数据手册](hx711F_EN.pdf)
- [官方产品图](sparkfun_sen13879_product.jpg)

## 与项目接线的核对结论

SparkFun 产品说明明确写出模拟电源和数字电源分离。官方原理图给出 `VCC`、`VDD`、`DAT`、`CLK`、`GND` 接口，并注明：

- `VCC` 是主模拟电源，规格 2.7–5.5 V
- `VDD` 是数字逻辑电源，规格 2.7–5.5 V，应接微控制器逻辑电源，也可以与 VCC 短接
- `DAT` 和 `CLK` 是两线 GPIO 时序接口
- `RATE` 默认焊桥闭合为 10 SPS，断开焊桥切换到 80 SPS，80 SPS 噪声会增加

本项目按以下方式使用：

| 模块 | VCC | VDD | DAT | CLK | RATE |
|---|---|---|---|---|---|
| E5 | 5 V | 3.3 V | PB1 | PB0 | 断开焊桥，80 SPS |
| E6 | 5 V | 3.3 V | PB13 | PB12 | 断开焊桥，80 SPS |

因此，购物车里的 SEN-13879 **类别和供电引脚是匹配的**。到货后仍要确认实物上的 RATE 焊桥位置，并在接线前核对丝印、通断和电压。不能只凭产品名称确认焊桥已经切换到 80 SPS。

## 连接称重梁

SparkFun 官方说明使用四线惠斯通电桥。常见色标为红线激励正、黑线激励负、白线信号负、绿线信号正，黄线可作为屏蔽接地。不同称重梁可能改变色标，E5 和 E6 均以各自梁上的资料或到货实测为准。

## 资料边界

官方产品页和原理图确认了模块的电源分离、接口和 RATE 焊桥。它们不替代 E6 传感器本体的尺寸验收。E6 仍需按 [TAL221 1 kg 基线](../../../../structure/force_sensors.md)核对 47×12×6 mm、40×6 mm 孔位、四线全桥和 1 kg SKU。
