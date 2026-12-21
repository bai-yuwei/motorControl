# 文件归位与文档同步

目录职责见[架构第 6 节](../../../docs/common/architecture.md)。按文件用途选择位置。

- 项目文档放在 `docs/` 对应领域，代码留在工程目录。板级设计与检查脚本归 `hardware/base_board/`，机械脚本、STL 和图纸归 `structure/`。工程说明和随件试配记录可与工程同放。
- 仿真模型、宿主、测试和参数分别归 `sims/` 下的 `plant/`、`host/`、`tests/` 和 `params/`。按 [D30](../../../docs/common/design_decisions.md#d30-共享控制源码与接口)，共享 C99 控制内核只在 `software/control/` 维护一份源码。
- F411 固件和主机测试归 `software/stm32f411/`，Linux 工具归 `software/imx6ull/`。板级网表直接从硬件工程读取。
- `.codex/rules/` 存放共享规则，`.codex/plans/` 仅供本地使用。根目录不堆放临时脚本。构建产物、运行数据、日志、仿真结果和大件参考包不入库。

## 调整目录

顶层目录或重大架构变更按[决策流程](../decision-memory/RULE.md)办理。既有职责内的子目录可按需调整，无需逐项登记。

移动或重命名后检查受影响的链接、脚本和构建路径。只更新发生变化的架构说明、README 索引、规则或决策，与对应改动一起提交。
