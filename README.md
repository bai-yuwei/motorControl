# dc-servo-lab · 单关节伺服实验平台

用带编码器的减速电机、腱绳和可更换负载，研究低速跟踪、换向、抗扰动及柔顺接触。PC 和 STM32F411 共用一份 C99 控制内核。i.MX6ULL 运行 Linux，负责试验编排、参数、采集、对拍和网络服务。最终交付实测对比报告、可复现代码与演示视频。

**当前基线**为 [D22 Rev B 电气板](hardware/base_board/design_spec.md)和 [v0.18 单关节机构](structure/control_review.md)。已有 Python 对象模型、PCB 数字检查记录、[F411 禁能诊断工程](docs/software/f411_build.md)、V1/V2 共享 C99 控制内核离线实现和 i.MX6ULL 主机侧工具。待样板实测、机械试配及电机参数复核，i.MX6ULL 回环只读网络服务已完成开机部署验证，真实 UART 联调尚未进行。**目前仅放行离线工作，禁止将演示占空比下发到电机。**

[开发进展与待办](docs/README.md) · [软件工程目录](software/README.md) · [固件构建与验证](docs/software/f411_build.md)

## 路线图

本表跟踪总进度。🔄 表示已有部分交付或正在复核，⬜ 表示尚无实现或试验记录，✅ 要求通过验收并同步证据。已有计划不计实现完成。按前置条件推进，可并行启动的任务无需等待同编号其他分支收尾。

| 阶段 | 任务与执行入口 | 放行依据 | 状态 |
|---|---|---|---|
| 01 | [架构](docs/common/architecture.md)、[需求与验收矩阵](docs/common/acceptance.md) | 职责、试验边界和验收方法明确，具体限值逐项登记 | 🔄 |
| 02 | [对象模型与物理复核](docs/sim/plan_step2.md) | 旧 2.1–2.7 已交付，补齐转速、触挡和场景核查 | 🔄 |
| 03A | [Rev B 样板](docs/hardware/plan_step3.md) | 针序、供电、温升、纹波和反灌检查 | 🔄 |
| 03B | [机械试配](structure/base_plate_review.md) | 纸样、孔位、绳路、止挡及测力件试配 | 🔄 |
| 03C | [采购、装配与无动力验收](docs/hardware/plan_step3.md) | 实物登记、独立断能、禁能联检 | 🔄 |
| 04A | [STM32F411 固件](docs/software/plan_step6.md) | [五种禁能镜像、TIM1 双零诊断、换向互锁、D29 禁能命令与受限故障复归](docs/software/f411_build.md)和[看门狗故障注入](docs/software/f411_build.md#04a6-独立看门狗与故障关断)通过离线测试，待核板、SWD、波形、节拍、标定与停机验证 | 🔄 |
| 04B | [i.MX6ULL Linux 开发](docs/software/plan_mx6ull.md) | 可部署、可记录、可回放、故障可恢复 | 🔄 |
| 04C | [通信与双端联调](docs/software/plan_link.md) | 协议、参数、异常、吞吐量和断链验证 | ⬜ |
| 05 | [第一轮基础辨识](docs/sim/plan_control.md) | 脱绳测量与断电几何校核，修正对象模型及不确定范围 | ⬜ |
| 06 | [同源 C99 内核](docs/sim/plan_control.md) | V1/V2 源码、主机单测、分批回放已完成，测速、反馈标定和正式参数待定 | 🔄 |
| 07 | [SIL 与仿真冻结](docs/sim/plan_control.md) | 05、06 通过，全工况及摄动达标，冻结测试向量 | ⬜ |
| 08 | [PIL、实时性与安全](docs/common/acceptance.md) | 物理禁能，同源逐拍对比、满负载时序和故障注入通过 | ⬜ |
| 09 | [真机基础闭环](docs/hardware/plan_trials.md) | 脱绳速度、装绳速度、位置依次放行 | ⬜ |
| 10 | [第二轮精细辨识](docs/hardware/plan_trials.md) | 留出数据验证、模型回流与回归 | ⬜ |
| 11 | [高级控制与频域试验](docs/hardware/plan_trials.md) | 逐项对照，报告带宽、谐振与测量可信范围 | ⬜ |
| 12 | [柔顺接触与可靠性](docs/hardware/plan_trials.md) | 力标定、接触重复性、故障恢复与长时验证 | ⬜ |
| 13 | [联网关节与自动化](docs/software/plan_mx6ull.md) | PC 经 6ULL 完成权限受控的整轮试验和数据回收 | ⬜ |
| 14 | [交付与复现](docs/hardware/plan_trials.md) | 独立复跑、报告、代码、数据索引与视频 | ⬜ |

### 下一批工作

1. 对照 [D24–D27](docs/common/design_decisions.md) 复核采购与试配，确认 6ULL 具体子型号、可用 UART 及电平。原 ¥200–300 为预算目标，含 PCB、加工、线束、备用件及工具的实际费用待核。
2. 并行开展 02 物理核查、04A 离线构建、04B 开发环境、04C 模拟串口和 06 主机测试设计。先冻结接口样例，再联调真板。
3. 03 不驱动电机。**首次转动只在 04A.8**，满足 03C、传感器、安全与真机串口验收后才允许限流脱绳点动。闭环另需 08 放行。

## 离线复核

在仓库根目录使用 Python 3.11+ 及 [requirements.txt](requirements.txt)。以下命令不连接硬件。

```powershell
python -m pip install -r requirements.txt
python -B hardware/base_board/validate_design.py
python -B -m pytest sims/tests -q
python -B -m sims.host.rig_check
```

按压演示可追加 `--csv sims/results/press.csv` 导出模型结果。该脚本读取仿真真值切换占空比，不能作为实机控制器或正式对拍基线。

## 仓库与工具

| 路径 | 用途 |
|---|---|
| [AGENTS.md](AGENTS.md) 与 [.codex/rules](.codex/rules/) | Codex 项目入口，按任务查阅编码、目录和决策规则 |
| [docs/common](docs/common/) | 架构、设计决策、跨阶段验收 |
| [docs/sim](docs/sim/) 与 [sims](sims/) | 模型、宿主、单测、参数及场景。生成结果放 sims/results，忽略入库 |
| [docs/hardware](docs/hardware/) | [器件资料](docs/hardware/datasheets/README.md)、[接线](docs/hardware/wiring_diagram.md)、[装配](docs/hardware/plan_step3.md)、校准与台架试验 |
| [docs/software](docs/software/README.md) | STM32 固件、i.MX6ULL Linux 工具、通信联调与软件构建记录 |
| [hardware](hardware/) | [Rev B 主板](hardware/base_board/)的原理图、PCB、网表、检查脚本与制板包 |
| [software/stm32f411](software/stm32f411/) | [CubeMX 配置](software/stm32f411/f411.ioc)与 CMake 入口。[启动和外设源码](software/stm32f411/cubemx/)及[第三方源码](software/stm32f411/third_party/)随工程维护。[驱动](software/stm32f411/driver/)、[中间件](software/stm32f411/middleware/)和[应用](software/stm32f411/app/)各自存放源码与头文件，测试在 tests，工具在 tools，工具链在 cmake。详见[构建说明](docs/software/f411_build.md) |
| [software/imx6ull](software/imx6ull/README.md) | 04B Linux 主机工具、回环只读服务和部署脚本 |
| [software/control](software/control/README.md) | 06 共享 C99 控制内核，PC 仿真与 F411 共用，V1/V2 与离线回放已实现 |
| [docs/structure](docs/structure/) 与 [structure](structure/) | 结构沿革、当前试配说明、生成器、图纸和打印包 |

F411 使用 CubeMX、VS Code、CMake、Ninja、Arm GNU GCC、OpenOCD、ST-Link 和 GDB。主机测试用宿主 C99 编译器。Linux 工具链按 04B 核实板卡 SDK 与 ABI。结构件重建使用根目录的同一份依赖，步骤见 [v0.18 复现说明](structure/control_review.md)。
