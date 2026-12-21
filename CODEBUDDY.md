# dc-servo-lab — 项目规范入口（AI 协作必读）

有刷直流伺服项目：先仿真（Python 宿主 + 纯 C 控制内核），后移植（STM32F411 + i.MX6ULL）。
三个唯一事实源：路线图进度 → `README.md`；架构与目录树 → `docs/common/architecture.md`；设计决策 → `docs/common/design_decisions.md`。

## 硬性约束

1. **目录结构**：顶层功能目录 `docs/`（文档）、`sims/`（仿真）、`hardware/`（板级硬件工程）、`software/`（F411 固件与 6ULL 工具，D28）、`structure/`（自研机械结构件，D20）与根级 `README.md`、`.gitignore`、`requirements.txt`；docs/ 与 sims/ 的二级布局由 D12 定稿（docs: common/sim/hardware/software/structure；sims: plant/host/tests/params），structure/ 布局见 D20（gen_print_parts.py + stl/ + drawings/）。电气文档与接线表归 `docs/hardware/`、固件与 Linux 工具及通信联调文档归 `docs/software/`、结构文档归 `docs/structure/`（D21）；04A 固件与测试归 `software/stm32f411/`，手写模块按 `driver/`、`middleware/`、`app/` 分层，源文件与头文件同目录，04B 工具归 `software/imx6ull/`，Rev B 板图与网表保留在 `hardware/base_board/`（D28）；自研结构件设计文件与 STL 归 `structure/`，docs/ 不放代码（D20 撤销 D12 v0.4 例外）。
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

## 当前执行入口

- [01–14 路线图](README.md)与[编号对照](docs/common/architecture.md)。设计决策优先查 D24–D28。历史步骤编号、D18 直插、旧传感器和孔图仅供追溯。
- [03 装配](docs/hardware/plan_step3.md)只做无动力验收。[Rev B 接口](hardware/base_board/design_spec.md)、[v0.18 试验](structure/control_review.md)、[底板试配](structure/base_plate_review.md)共同约束装配。未核对实物不得直接下单或接线。
- 04 分为 [F411](docs/software/plan_step6.md)、[6ULL](docs/software/plan_mx6ull.md) 和[接口](docs/software/plan_link.md)。首次脱绳点动只在 04A.8，闭环须经 08。
- [05–07 基础辨识与算法](docs/sim/plan_control.md)、[验收矩阵](docs/common/acceptance.md)、[09–14 实物验证](docs/hardware/plan_trials.md)。已有 Python 模型不能证明硬件已标定。
