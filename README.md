# dc-servo-lab

> **单关节试制 v0.18**　[当前装配、仿真与验收基线](structure/control_review.md)。E5 采用 5 kg 梁和导轮，E6 采用夹纸台下 TAL221 1 kg，双 HX711 独立采样。旧版 FSR、10 kg、夹具与固定力臂参数仅供追溯。 运行 `python -m sims.host.rig_check --csv press.csv` 复现实验。

**把一枚带编码器减速电机改造成高性能伺服轴 —— 先仿真，再把同一套 C 控制内核部署到 STM32F411 + i.MX6ULL。**

本项目聚焦一个深水区问题：*伺服控制算法从仿真到真实硬件的可信迁移* —— 系统辨识、前馈补偿、扰动观测器（DOB）、频域验证，并套用汽车行业 V 流程开发中严格的 MIL → SIL → PIL 工作流。

## 为什么做这个

灵巧手厂商都在自研手指关节执行器（电机 + 驱动器 + 编码器 + 总线）。这一层的核心痛点 —— 小力矩精确控制、柔性交互、摩擦补偿与低速爬行、sim-to-real 差距 —— 正是本项目要在最便宜的硬件上练手的内容。目标岗位：灵巧手 / 关节执行器 / 伺服软件工程师。

## 技术路线

- **阶段一 —— 仿真（MIL/SIL）**：搭建含显式非理想环节的被控对象模型（具体环节与参数化在对象模型决策中定稿），用纯 C 面向该模型开发控制律（具体控制律路线暂不约束，待对象模型与硬件定型后专门规划），调参并冻结性能基线。
- **阶段二 —— 迁移（PIL/HIL）**：把*同一套*控制内核移植到 STM32F411（实时层），以 i.MX6ULL 作为仪器化/调参主机。任何硬件闭环之前，先通过逐步一致性测试（仿真 vs. 目标机，相同输入序列）作为验收门槛。硬件选型、采购、组装三步见架构文档 §7（选型设计已在任务② 2.2 定稿，见 `docs/hardware/hardware_design.md`）。
- **迭代闭环**：实测辨识数据回流到对象模型；重新整定的参数回流到目标机。

最终交付物：一份基于实测的控制方案对比报告（对比维度随方案定型确定）、可复现的代码库，以及演示视频。

## 架构

```mermaid
graph LR
    subgraph P1 ["阶段一：仿真"]
        M["对象模型<br/>非理想环节可配置"] <--> C["控制内核<br/>单一来源纯 C"]
        S["工况场景"] --> C
        C --> E["评估与调参"]
        E --> F["冻结基线"]
    end
    subgraph P2 ["阶段二：迁移"]
        F --> CMP["一致性门槛"]
        CMP --> H["F411 实时回路"]
        H --> I["辨识与标定"]
        I -.->|"模型反馈"| M
        H --> D["深度控制验证"]
        D --> R["控制方案对比报告"]
    end
```

关键约定（见 [docs/common/design_decisions.md](docs/common/design_decisions.md)）：

- 控制内核：C99，固定步长（速度环 1 kHz / 位置环 250 Hz），POD 接口，归一化占空比输出 `u ∈ [-1, +1]`，无 I/O，无动态内存。
- 唯一权威参数文件（JSON，纳入版本管理），仿真与固件共用。
- 同一份工况场景描述，既驱动仿真回放，也驱动目标机执行。
- 闭环绝不依赖任何通信链路。

## 路线图

状态图例：✅ 完成（交付物全部落地并同步文档）/ 🔄 进行中（子任务已启动，未全部完成）/ ⬜ 未开始。步骤详情见对应子 README（如步骤② → `docs/sim/plan_step2.md`）。

| # | 步骤 | 状态 |
|---|---|---|
| 1 | 接口层约定 + 仓库骨架 | ✅ |
| 2 | 对象仿真模型（非理想环节可配置） | ✅ |
| 3 | 硬件环境搭建（选型、采购、组装，[D22 Rev B 底板](docs/hardware/pcb_base_board.md)已完成设计，待样板验证） | 🔄 |
| 4 | 控制律路线规划与实现（纯 C + 测试，路线待对象模型与硬件定型后专门规划） | ⬜ |
| 5 | 调参、工况测试、冻结仿真基线 | ⬜ |
| 6 | 目标机运行时层（[STM32F411 固件开发计划](docs/hardware/plan_step6.md) + 6ULL 工具链，已启动规划） | 🔄 |
| 7 | 迁移一致性门槛（仿真 vs. 目标机） | ⬜ |
| 8 | 基础真机闭环 + 时序测量 | ⬜ |
| 9 | 目标机辨识、模型标定闭环 | ⬜ |
| 10 | 硬件上控制方案深度验证、频域验证 | ⬜ |
| 11 | 控制方案对比、联网关节接口、报告 | ⬜ |

## 仓库结构

| 路径 | 用途 |
|---|---|
| `docs/common/` | 跨阶段文档：设计决策、架构 |
| `docs/sim/` | 阶段一文档：任务规划（plan_step*.md）、仿真实验报告 |
| `docs/hardware/` | 阶段二电气文档：电气设计、接线表、标定与实测报告 |
| `docs/structure/` | 阶段二结构文档：关节机构结构设计（D21） |
| `sims/plant/` | 被控对象模型（Python） |
| `sims/host/` | 仿真宿主 |
| `sims/tests/` | 仿真侧单元测试（pytest） |
| `sims/params/` | 参数与场景 JSON（D5/D6 落地位） |
| `sims/results/` | 仿真运行产物（诊断图等；git 忽略不入库，D16） |
| `hardware/` | F411 实时层代码：裸机固件、驱动、时序、安全（阶段二，D21 拆自 firmware/） |
| `software/` | 6ULL 工具层代码：上位机、数据记录、调参、对拍工具（阶段二，D21 拆自 firmware/） |
| `structure/` | 自研机械结构件（D20）：打印件生成器 + 底板出图器（v0.11）+ `stl/` 发单产物 + `drawings/` 结构图纸 |

## 环境要求

- Python 3.11+，含 NumPy / SciPy / Matplotlib（Windows 原生，无需 GPU）—— 阶段一
- 任意宿主机 C99 编译器 + CMake，用于控制内核单元测试
- STM32F411 固件采用 STM32CubeMX、VS Code、CMake + Ninja 和 Arm GNU GCC。使用 OpenOCD + ST-Link 烧录，GDB + Cortex-Debug 在线调试，STM32CubeProgrammer 备用烧录及维护。详见[开发计划 §3](docs/hardware/plan_step6.md)。
- 硬件（预算 ¥200–300，即插即用，无需机械装配；选型已于任务② 2.2 定稿）：JGB37-520 带编码器减速电机、BTS7960 驱动器、STM32F411CEU6 板、ST-Link、可选 W5500 以太网模块 —— 阶段二

## 文档

- [docs/common/architecture.md](docs/common/architecture.md) —— 两阶段架构、约定、原则（含硬件选型/采购/组装步骤框架）
- [docs/common/design_decisions.md](docs/common/design_decisions.md) —— 接口层决策清单（控制内核三个调用方的唯一事实来源）
- [docs/sim/plan_step2.md](docs/sim/plan_step2.md) —— 步骤②子任务管理（子 README：状态表、决策登记、续接指引）
- [docs/hardware/plan_step3.md](docs/hardware/plan_step3.md) —— 步骤③子任务管理（子 README：采购清单、冒烟验证项、参数回填清单）
- [docs/hardware/plan_step6.md](docs/hardware/plan_step6.md) —— STM32F411 软件设计与开发步骤，含 Rev B 引脚、实时调度、安全停机及验收清单
- [CODEBUDDY.md](CODEBUDDY.md) —— 项目规范入口：目录结构约束、编码标准与决策记录机制（详细规则在 `.codebuddy/rules/`）
