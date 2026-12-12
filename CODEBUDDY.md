# dc-servo-lab — 项目规范入口（AI 协作必读）

有刷直流伺服项目：先仿真（Python 宿主 + 纯 C 控制内核），后移植（STM32F411 + i.MX6ULL）。
三个唯一事实源：路线图进度 → `README.md`；架构与目录树 → `docs/common/architecture.md`；设计决策 → `docs/common/design_decisions.md`。

## 硬性约束

1. **目录结构**：顶层功能目录 `docs/`（文档）、`sims/`（仿真）、`firmware/`（嵌入式代码）、`hardware/`（硬件设计工程，D11 v0.4）与根级 `README.md`、`.gitignore`、`requirements.txt`；docs/ 与 sims/ 的二级布局由 D12 定稿（docs: common/sim/hardware；sims: plant/host/tests/params），hardware/ 按板卡分子目录（首块 hardware/base_board/）。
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
- **步骤③「硬件环境搭建」进行中（🔄，3.1 ✅）**：子任务已重排（2026-12-12）——**3.2 = 电气层 PCB 底板设计与打样**（**D18 已定稿（2026-12-12）**：分层架构 / MP1584EN / SS54 / ≤100×100 越小越好；工具链 KiCad 8 + Freerouting（助手生成工程 + kicad-cli 出 Gerber）；工程落位 `hardware/base_board/`（D11 v0.4 新增顶层 hardware/）；设计附档 `pcb_base_board.md` + 资料快照 `datasheets/`）；**3.3 = 采购与到货验收（依赖 3.2 BOM 定稿合单下单）**（SKU 已逐件确认 + 复用件 ST-Link/电源免购，档案 `purchase_records.md` + `purchase_list.xlsx`）；3.4 装配 / 3.5 冒烟 / 3.6 收口 ⬜；子任务管理见 `docs/hardware/plan_step3.md`。
- 阶段一 Python 依赖入口：根级 `requirements.txt`（Python 3.11+，Windows 原生）。
