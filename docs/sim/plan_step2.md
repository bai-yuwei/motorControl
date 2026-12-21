# 02 · 对象模型交付与物理复核

原 2.1–2.7 已交付。v0.18 改变绳路、坐标和观测方式，新增复核项仍在进行。按 [05–07 开发计划](plan_control.md)区分模型回归、物理校准与闭环冻结。

| 编号 | 当前状态 | 通过条件 |
|---|---|---|
| 02.8 物理一致性 | 🔄 | 已发现空载转速与参数范围不相容。建立可追溯的估算、手册、实测和摄动清单，列出 05 实测需求 |
| 02.9 场景分离 | 🔄 | 旧阶跃标记为仿真专用反例。增加脱绳对象、装绳无接触与接触正常工况，自动检查异常触挡和过载 |
| 02.10 回归与交接 | ⬜ | 确认角度、减速、重力、测力时间戳和限位几何。运行模型测试，提交场景及差异报告供 05、06 使用 |

当前实现按 [v0.18](../../structure/control_review.md)、[参数](../../sims/params/params.json)及[对象代码](../../sims/plant/model.py)核对。02 只需明确未定项和验证方法，05 实测后才允许冻结 07。

<details>
<summary>历史资料（初版交付和 95 项测试记录，禁止用于当前执行）</summary>

# 步骤② 子任务管理：对象仿真模型（非理想环节可配置）

> 本文件是路线图步骤②的子 README，管理其全部子任务的进度、决策与续接。
> 进度唯一事实源：本文件状态表；设计决策唯一事实源：`docs/common/design_decisions.md`。

## 1. 目标与范围

交付**被控对象仿真模型**：直流减速电机的逐拍仿真模型，含显式、可配置的非理想环节（库仑/粘性摩擦、PWM 死区、编码器量化、控制延迟），为步骤④控制律联调提供被控对象。

退出判据：模型实现 + 参数/场景文件 + 单元测试全部落地，文档同步完成（对应架构图 P1「对象模型」节点）。

## 2. 子任务状态表（唯一进度事实源）

状态取值：⬜ 未开始 / 🔄 进行中 / ✅ 完成（交付物全部落地并同步文档后才可回写 ✅）。

| # | 子任务 | 状态 | 产出 | 依赖 |
|---|---|---|---|---|
| 2.1 | docs/ 与 sims/ 二级目录定稿（D12） | ✅ | D12 决策 + 引用同步 + 目录落地（commit `9ee83b2`） | — |
| 2.2 | 硬件选型与硬件架构设计 | ✅ | D14 决策 + `docs/hardware/hardware_design.md`（JGB37-520 1:56 + BTS7960 + 单腱鞘腱传动 + 双编码器 + 张力/接触力观测传感器 + STM32F411CEU6，预算口径 ¥200–300，实际约 153–303 元；MCU 由 F103 改为 F411，全局口径已同步） | 2.1 |
| 2.3 | 对象模型方程与参数化决策 | ✅ | D15 决策 + `docs/sim/plant_model.md`（模型方程与 plant 参数 schema；方案 B「结构对齐+摩擦简化」，标称参数取自 2.2 选型手册值，标注待步骤⑨辨识/H3 实测回填） | 2.2 |
| 2.4 | Python 对象模型实现 | ✅ | `sims/plant/` 包（params.py + model.py + elements/ 四环节模块，D15 v0.8 修订）+ `sims/host/visual_check_2_4.py` 可视化检查脚本（10 项 smoke + 10 图诊断全过，结果图落 `sims/results/`，D16） | 2.3 |
| 2.5 | 参数与场景文件落地 | ✅ | D17 决策 + `sims/params/params.json`（controller 占位 + plant 完整 36 字段，与代码默认值逐字段核对一致）+ `sims/params/scenarios/step_2_6_smoke.json` 首个场景实例 + `sims/plant/params.py::load_plant_params` 最小加载器（版本字段校验 + from_dict 未知键抛错，冒烟通过） | 2.3 |
| 2.6 | 单元测试 | ✅ | `sims/tests/` pytest 95 项全绿（conftest.py 导入路径 + _util.py 共享 run/IDEAL + 环节级 4 文件 test_pwm/test_friction/test_sensing/test_contact + test_params JSON 校验与 round-trip 锁定 + test_model 理想量级与环节开启特征），覆盖理想响应量级、各非理想环节特征行为、JSON 校验三类 | 2.4、2.5 |
| 2.7 | 文档同步与步骤收口 | ✅ | 变更清单 + 提交 + README 路线图 ✅（pytest 95 项复跑全绿；文档同步覆盖 plan_step2 状态表/续接指引、README 路线图、当时的协作规范状态备忘） | 2.6 |

> 顺序说明（用户定稿）：**先做硬件选型与硬件架构设计（2.2），再做对象模型方程决策（2.3）**——模型结构与参数量程必须基于真实硬件环境，避免拍脑袋；标称参数精度不足由步骤⑨辨识回流与摄动扫描兜底。
>
> 与路线图步骤③的关系：步骤③「硬件环境搭建」（子步骤 H1 选型 / H2 采购 / H3 组装，见架构文档 §7）是**物理落地层**；本步骤 2.2 是**设计层**——选型型号、标称参数与电气信号链先行定稿（文档落 `docs/hardware/`），作为 2.3 模型方程决策的输入，并在步骤③ H1 启动时直接复用其结论做最终确认，避免两处重复拍板。

## 3. 决策登记区

| 决策 | 状态 | 位置 | 说明 |
|---|---|---|---|
| D12 二级目录布局（docs/ 与 sims/） | 已定稿 | `docs/common/design_decisions.md` D12 | docs: common/sim/hardware；sims: plant/host/tests/params |
| 硬件选型与硬件架构设计（D14） | 已定稿 | `docs/common/design_decisions.md` D14 + `docs/hardware/hardware_design.md` | JGB37-520（1:56，霍尔编码器）+ BTS7960 + 单腱鞘腱传动（回程弹簧）+ 关节侧 AS5600 双编码器 + 张力传感器（HX711）与指尖 FSR 观测传感器 + STM32F411CEU6（Black Pill，M4F 硬件 FPU，推翻原 F103 口径）+ 已持有正点原子 6ULL 板；预算 ¥200–300 口径，实际约 153–303 元 |
| 对象模型方程形式与参数化（原后置清单第 1 行） | 已定稿 | `docs/common/design_decisions.md` D15 + `docs/sim/plant_model.md` | 方案 B「结构对齐 + 摩擦简化」：含电流方程 + 双惯量弹性（单向腱）+ 鞘摩擦简化模型（方向相关库仑+Stribeck+静摩擦）+ 重力矩（垂直平面）+ 不确定环境刚度 + 双量化 + 延迟；齿隙并入反向空程。被拒备选：方案 A 全要素（LuGre+独立齿隙）、方案 C 最小一致 |
| 非理想环节清单与参数化细节 | 已定稿 | 同上 | 环节清单与字段级参数 schema 见 `docs/sim/plant_model.md` §4（约 18 参数，来源标注：手册值/⑨辨识/H3 实测/摄动）；LuGre 升级与齿隙拆分登记入 design_decisions 后置清单（触发条件：步骤⑨辨识） |
| D15 v0.8 实现前置修订（2.4） | 已定稿 | `docs/common/design_decisions.md` D15 修订记录 | 重力矩 cos→sin 并补负号（自由下垂零位口径 + 恢复力矩）、状态变量 6→5（鞘摩擦无状态）、积分器口径（电流隐式欧拉 + 机械半隐式欧拉）、鞘摩擦符号修正（阻力口径 + Stribeck 补 sgn）、schema 增补 theta_s0/theta_eq/theta_contact、sims/plant 三级包结构（params.py + model.py + elements/） |
| 场景描述仿真回放最小集 schema（D17，含参数/场景文件组织与加载口径） | 已定稿 | `docs/common/design_decisions.md` D17 | 参数主文件 `sims/params/params.json` + 独立场景文件 `sims/params/scenarios/*.json`；五类激励全支持（step/ramp/sine/chirp + 扰动脉冲）；overrides 场景级覆盖；完整 schema 任务⑤ |

新出现的后置决策随时登记入本表，并同步 `docs/common/design_decisions.md` 后置决策清单。

## 4. 续接指引（写给后续新会话）

> **步骤②已于 2.7 收口完成**：全部 7 个子任务 ✅，README 路线图步骤②已回写 ✅（commit 待本收口提交落定）。后续会话应从**路线图步骤③「硬件环境搭建」**启动：子 README `docs/hardware/plan_step3.md` 已建立并定稿规划（3.1 选型确认 / 3.2 采购 / 3.3–3.4 组装与冒烟 / 3.5 参数回填与收口），从 3.1 启动，直接复用 2.2 选型结论（D14 + `docs/hardware/hardware_design.md`）做最终确认。

1. **先读**：本文件 → `docs/common/design_decisions.md`（重点 D1–D6、D11–D17）→ `docs/sim/plant_model.md`（模型方程与 plant 参数 schema，2.4/2.5 的直接依据）→ `docs/hardware/hardware_design.md`（2.2 选型结论）。
2. **认领任务**：从状态表选最小可执行且依赖已满足的子子任务（当前状态：2.1–2.7 全部完成，步骤②收口，无待办子任务；下一步走路线图步骤③）。
3. **规划先行**：重大技术决策、顶层目录、对外接口或协议变更按[项目约定](../../AGENTS.md)记录并确认。
4. **完成后回写**：更新本文件状态表；同步 `docs/common/design_decisions.md` 与 `docs/common/architecture.md`（如有变化）；验收通过并同步证据后，按[进度规则](../../.codex/rules/decision-memory/RULE.md)更新路线图。
5. **纪律**：完成才勾选 ✅；文档和代码注释一律使用简体中文；模型用 Python 实现（逐拍循环，模型内部 double，见 D4）——2.4 实现时的既定口径；2.3 的标称参数取自 D14 选型手册值（`docs/hardware/hardware_design.md` §四），标注待步骤⑨辨识修正。
6. **模型复用口径**：步骤④控制律联调时，被控对象直接使用 `sims/plant/` 包（逐拍推进、五状态、四环节可配置），参数经 `sims/plant/params.py::load_plant_params` 从 `sims/params/params.json` 加载，场景按 D17 场景文件口径写入 `sims/params/scenarios/`。

</details>
