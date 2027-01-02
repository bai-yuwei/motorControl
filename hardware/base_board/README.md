# D22 · STM32F411 扩展底板 Rev B

2026-12-20 · **工程样板设计完成，待实物配合与上电验证**。KiCad 10.0.9 已完成 ERC、两块板的 DRC 和主板原理图一致性检查。主板两层，外形 100 × 80 mm，厚 1.6 mm。

![底板顶视图](base_board_3d.png)

## 从这里开始

- [KiCad 工程](base_board.kicad_pro) · [原理图](base_board.kicad_sch) · [原理图 PDF](base_board.pdf) · [布线主板](base_board.kicad_pcb)
- [交互式焊接对照图](assembly_guide.html) · [焊接对照图生成脚本](generate_assembly_guide.py)
- [交互式到板验证台](../../docs/hardware/board_bringup.html) · [验收页板图同步脚本](sync_bringup.py)
- [接口、跳线与装配](design_spec.md) · [降压电源和上电顺序](mp1584_power_stage.md) · [逐焊盘接线表](netlist.csv)
- [立创选型与查询快照](fabrication/lcsc_20261220.csv) · [BOM](fabrication/base_board_bom.csv) · [实装坐标](fabrication/base_board_pos.csv) · [制板文件说明](fabrication/RELEASE_STATUS.md)
- [主板检查记录](base_board_design_status.md) · [独立网络验证板](base_board_lane_status.md)

**先看[到板验证流程](../../docs/hardware/board_bringup.md)和[打印测点图](../../docs/hardware/board_bringup.pdf)。只有 12 V / 5 A 适配器时停在断电检查。** 限流和独立断能验证通过、限值确认并获准后，首次上电先拔掉 JP17、JP18、JP19，断开核心板、负载及所有外设。J2 外接额定直流开关。测量 TP1、TP2 相对 TP3 的电压。核心板使用 USB 供电时必须断开 JP19。J9 和 J15 的 1 脚仅作电平参考。

## 重建与验证

在仓库根目录运行。前两条分别检查已有设计和验收页内嵌板图。验收页按 KiCad、BOM 和网表同步，复核版本后可用 `sync_bringup.py --write` 仅更新 HTML 内的数据区。第三条会重写生成的原理图、主板和验证板。手工改图后请先保存副本并同步源文件。第四条重建工程样板数据包，最后一条重新验证已有包。

```powershell
python -B hardware/base_board/validate_design.py
python -B hardware/base_board/sync_bringup.py
python -B hardware/base_board/generate_base_board.py
python -B hardware/base_board/fabrication/build_release.py
python -B hardware/base_board/fabrication/check_release.py
```

重建需要 KiCad 10、官方符号/封装/3D 库、PATH 中的 kicad-cli 和带 pcbnew 的 KiCad Python。默认使用 D:/KiCad/share/kicad 和 CLI 同目录 python.exe，其他安装位置可设 KICAD_SHARE、KICAD_PYTHON。普通 Python 只用标准库。

- board_parts.py 定义位号、引脚、电气参数、料号与位置。netlist.csv 独立冻结 169 个编号焊盘，变更须复核后同步。
- generate_schematic.py 生成本地符号库和现代原理图。generate_physical_board.py 实例化原厂库或项目封装。局部电源布线在 power_routes.py，其他已审核的折线和过孔保存在 signal_routes.json，丝印在 silk.py。移动元件时须同步走线。
- 立创快照记录查询时的最小起订量、库存状态及接口实际返回的价格档位。价格只适用于对应数量档，不能据此计算单板采购总价。C7 未定值，外接模块、开关、线束、跳线帽及紧固件另备。
- base_board_lane.kicad_pcb 只验证网络和探针，不能用于装配主板。

---
> *本内容由 AI 依据立创商城服务返回数据整理，仅供参考。商品价格、库存、货期与配单结果以立创商城页面实时信息为准；涉及替代料的结论须经工程师验证后使用。*
