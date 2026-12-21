# dc-servo-lab 项目协作

按项目设计，PC 仿真与 STM32F411 共用一份 C99 控制内核。Python 负责仿真，i.MX6ULL 负责试验编排和采集。

- [README](README.md) 记录路线图和当前放行范围，[架构](docs/common/architecture.md)定义模块和目录职责，[设计决策](docs/common/design_decisions.md)记录技术约定。遇到冲突时以最新已确认决策为准。
- 文档、注释和变更说明使用简体中文。标识符使用英文，术语和引用可保留原文，摘要与结论用中文。
- 重大技术决策（含重大架构调整）、顶层目录变更、对外接口或协议变更，先记录决策并经用户确认再实施。既有职责内的日常调整可直接进行。
- 交付物齐全、通过对应验收并同步证据后才能勾选路线图。提交和推送须有用户授权。

## 按任务查阅

| 任务 | 规则 |
|---|---|
| 编写代码、修改参数、测试或提交前检查 | [编码与测试](.codex/rules/coding-standards/RULE.md) |
| 新增或移动文件、调整目录 | [文件归位与文档同步](.codex/rules/repo-structure/RULE.md) |
| 制定技术决策、规划阶段或更新进度 | [设计决策与进度](.codex/rules/decision-memory/RULE.md) |

## 硬件安全

目前仅放行离线工作。下单、接线、上电或驱动电机前，必须获得用户明确授权并通过相应安全检查。以 [Rev B 板](hardware/base_board/design_spec.md)、[v0.18 机构](structure/control_review.md)和[底板试配](structure/base_plate_review.md)为准，旧版方案仅供追溯。

[03 装配](docs/hardware/plan_step3.md)只做无动力验收。首次转动限于 [04A.8](docs/software/plan_step6.md) 前置检查通过后的限流脱绳点动，闭环须通过 [08 验收](docs/common/acceptance.md)。仿真结果不能代替实物标定，禁止下发演示占空比。
