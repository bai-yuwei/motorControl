# 编码与测试规范

依据：`docs/common/design_decisions.md` D1–D4（步长、POD 接口、纯函数纪律、float 数值）。

## 1. 通用

- 手写代码标识符使用英文 snake_case。
- 目录与文件名：小写 + 下划线，不用空格与中文。
- 一个提交只做一个逻辑变更。
- 提交前运行当前可用的测试与编译检查；不 force push。

## 2. C（控制内核与嵌入式）

- F411 手写模块按 `driver/`、`middleware/`、`app/` 分层，源文件和头文件同目录。驱动层不依赖上层，CubeMX 生成代码与手写代码隔离。
- 标准：C99。编译警告全开（-Wall -Wextra），零警告合入。
- 算法核心纪律（D3，强制）：无 I/O、无系统调用、无动态内存分配、无文件级可变全局状态；实例状态全部保存在传入的结构体内；提供 init / step 两类入口。
- 数值类型（D4）：算法核心统一 float；被控对象模型内部可用 double；仿真宿主以 float 传参调用算法核心。
- 接口：POD 结构体传参（D2）；控制输出为归一化占空比 u ∈ [-1, +1]；物理单位 SI（rad、rad/s、rad/s²），函数头注释必须标明单位。
- 注释：每个函数头注明用途、参数含义、单位、返回值；复杂逻辑处加行内说明。

## 3. Python（仿真宿主与分析）

- 风格：PEP 8，4 空格缩进；公共函数带类型注解；docstring 中文。
- 运行环境：Python 3.11+，Windows 原生；依赖只进根级 requirements.txt（下限版本格式，如 numpy>=1.26）。
- 模块边界（D10）：仿真宿主调用与实机同源的 C99 内核，不实现控制律；分析脚本不参与控制回路。

## 4. 参数与场景文件

- 参数 JSON：分组 controller / plant / scenario，含 schema_version 与 param_version 字段（D5）。
- 场景描述：带版本号，同一份既驱动仿真回放也驱动实机下发（D6）。

## 5. 测试

- 仿真测试放在 `sims/tests/`，F411 主机测试放在 `software/stm32f411/tests/`。
- 命名：Python `test_*.py`（pytest）；C `test_*.c`（Unity + CMake）。
- 算法核心修改必须通过单测和摄动仿真，按[验收矩阵](../../../docs/common/acceptance.md)完成目标机验证。离线结果不能代替目标机验证。
