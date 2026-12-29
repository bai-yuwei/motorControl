# 共享 C99 控制内核

按 [D30](../../docs/common/design_decisions.md#d30-共享控制源码与接口)，本目录存放 PC 仿真与 STM32F411 共用的唯一一份控制算法源码。`control.c` 在主机测试和全部 F411 预设中由同一 CMake 目标编译，使用 C99、`float`、实例状态和无 I/O 接口。

| 版本 | 输入与调度 | 计划输出 |
|---|---|---|
| V1 速度 PI | 减速箱输出轴速度参考与反馈，单位 rad/s，每 1 ms 更新 | 归一化占空比，范围为 [-1, 1] |
| V2 位置 P 串速度 PI | 关节角参考与反馈，单位 rad，第 0 拍起每 4 ms 更新外环 | 速度参考交给同拍的 V1 计算 |

`control_pi_init/step` 提供带输出限幅和抗积分饱和的基础环。`control_v1_*` 和 `control_v2_*` 提供两种控制器的实例化入口。非有限输入会清除实例历史并返回零输出。V2 的外环相位由传入的全局拍号决定，批次边界不会改变相位。

`replay.h` 提供禁能回放接口。每个批次必须从上一个拍号继续，状态保存在调用者实例中，缺拍、错误模式和输出容量不足会拒绝执行。`software/stm32f411/tools/compare_replay.py` 对两份 CSV 做拍号连续性、逐列有限值和 `atol + rtol * |reference|` 比较，并生成 JSON 报告。

内核使用单精度计算，实例保存状态。外设采样、授权、换向互锁和故障关断由 [F411 工程](../stm32f411/README.md)负责。Python 宿主和对象模型留在 [sims/](../../sims/)。

[06 开发与验证计划](../../docs/sim/plan_control.md) · [软件工程总览](../README.md)

主机验证命令如下。

```powershell
cmake --preset host
cmake --build --preset host
ctest --preset host --output-on-failure
```

该实现完成离线算法与回放边界验证，不代表 04A.9 的物理禁能对拍或 08 实时性验收已经通过。
