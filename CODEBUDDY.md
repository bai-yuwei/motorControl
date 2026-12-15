# dc-servo-lab — 项目规范入口（AI 协作必读）

有刷直流伺服项目：先仿真（Python 宿主 + 纯 C 控制内核），后移植（STM32F411 + i.MX6ULL）。
三个唯一事实源：路线图进度 → `README.md`；架构与目录树 → `docs/common/architecture.md`；设计决策 → `docs/common/design_decisions.md`。

## 硬性约束

1. **目录结构**：顶层功能目录 `docs/`（文档）、`sims/`（仿真）、`hardware/`（F411 实时层代码）、`software/`（6ULL 工具层代码）、`structure/`（自研机械结构件，D20）与根级 `README.md`、`.gitignore`、`requirements.txt`；docs/ 与 sims/ 的二级布局由 D12 定稿（docs: common/sim/hardware/structure；sims: plant/host/tests/params），structure/ 布局见 D20（gen_print_parts.py + stl/ + drawings/）。电气文档与接线表归 `docs/hardware/`、结构文档归 `docs/structure/`（D21）；原 `firmware/` 已拆为顶层 `hardware/` + `software/`（D21）；自研结构件设计文件与 STL 归 `structure/`，docs/ 不放代码（D20 撤销 D12 v0.4 例外）。
   - 新增/移动任何文件必须按 `.codebuddy/rules/repo-structure/RULE.mdc` 的归位表存放，禁止放置于规范外位置。
   - **禁止随意创建目录**：任何目录的新增/重命名/移动/删除都必须同步更新全部规范（决策清单、architecture.md §6、README、归位规则，见 `.codebuddy/rules/dir-sync/RULE.mdc`），经用户确认后才能落目录。
2. **语言**：任何文档、代码注释、提交信息一律简体中文（细则见 `.codebuddy/rules/docs-language/RULE.mdc`）。
3. **决策先行**：接口/结构/协议等变更先写入 `docs/common/design_decisions.md`（含理由与被拒备选），经用户确认后再实现。
4. **完成才勾选**：README 路线图状态仅在步骤交付物全部落地并同步文档后回写 ✅。
5. **提交规范**：创建任何 git 提交前必须先调用 `git-commit` 技能，按 `[type](scope): subject` 模板生成提交信息（细则见 `.codebuddy/rules/coding-standards/RULE.mdc` §1）。

## 规则索引（.codebuddy/rules/，新建或修改后需新会话生效）

| 规则 | 加载方式 | 内容 |
|---|---|---|
| `repo-structure/RULE.mdc` | 始终生效 | 顶层结构与文件归位硬约束、新增目录登记流程 |
| `docs-language/RULE.mdc` | 始终生效 | 文档语言规范：任何文档一律简体中文 |
| `coding-standards/RULE.mdc` | 智能体请求 | C/Python 编码、注释、参数文件与提交规范 |
| `decision-memory/RULE.mdc` | 智能体请求 | 决策记录流程、记忆分工、步骤收口检查单 |
| `dir-sync/RULE.mdc` | 智能体请求 | 目录修改必须同步更新全部规范文档 |

## 当前状态备忘

- 步骤①已定稿（commit `4be9c88`）：顶层三目录 + 决策 D11。
- **步骤②已全部收口（2.1–2.7 ✅，README 路线图已回写 ✅）**：D12 二级目录布局、D14 硬件选型（JGB37-520 + BTS7960 + STM32F411CEU6）、D15 对象模型方程（v0.8 修订）、D17 参数/场景文件组织；`sims/plant/` Python 模型包 + `sims/params/params.json` 权威参数 + 场景文件 + pytest 95 项全绿；子任务管理见 `docs/sim/plan_step2.md`。
- **步骤③「硬件环境搭建」进行中（🔄，3.1 ✅）**：3.2 曾定为定制 PCB 打样并已完成 KiCad 全设计（DRC 0 错误，存档提交 547a9dd…114bf04），**2026-12-12 用户拍板撤销（D18 v0.3）——放弃画板，回归亚克力直插装配**：F411 USB 单独供电、排针正插排母+铜柱固定、SWD 走板载 USB Bootloader（确需时装机前预焊引出）、信号压着杜邦端子+小洞洞板转接、BTS7960 铜柱平躺；顶层 `hardware/` 目录已删除（D11 v0.5 回退）。子任务重排：3.2 撤销 → **3.3 采购与到货验收（恢复洞洞板/DC 转线口径，删 PCB 条目，新增硅胶线/热缩管/铜柱，合单下单）** → 3.4 装配（接线表按 D18 v0.3 第 5 条引脚映射）→ 3.5 冒烟 → 3.6 收口；档案 `purchase_records.md` + `purchase_list.xlsx`；**2026-12-13 D19 结构方案定稿（用户授权代拍板）**：开源手指 STL 弃用，M1/M9 改参数化定制打印 **5 STL/6 件**（`structure/stl/` + `gen_print_parts.py`，2026-12-13/14 v0.2–v0.8 校核修订：绳轮 D 孔切深、鞘管走线定稿（高台卡箍×2）、E5 定档 10 kg、M5 扭簧线径修正 0.5、**v0.7 按压模式重构（用户拍板 ①锄头脚一体 ②放弃戳穿实验）：M9 四件（背墙/三档台面/压板/出口柱）合并为单件 target_platform 矮台+柱头，电机明确横放轴沿 Y**、**v0.8 走线导轮化（用户指出绳悬空/急折）：柱头敞口槽嵌 623ZZ 导轮 + 摆杆系绳耳，绳全程过轮无急折**、3D 装配图 `export_assembly.py`），轴承改 KP08+φ8 光轴（修正 625ZZ/φ8 矛盾），回程改轴装扭簧；子任务管理见 `docs/hardware/plan_step3.md`。
- 阶段一 Python 依赖入口：根级 `requirements.txt`（Python 3.11+，Windows 原生）。
