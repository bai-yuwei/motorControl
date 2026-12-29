# 04A · STM32F411 离线构建与测试清单

> 适用范围：D22 Rev B、STM32F411CEU6、04A 禁能诊断固件。  
> 本清单只覆盖离线构建、主机模拟和 ELF 静态检查，不包含接线、上电、烧录、串口联机或电机动作。

相关文档：

- [04A 开发计划](plan_step6.md)
- [固件构建与验证记录](f411_build.md)
- [STM32F411 程序开发进度表](f411_progress.md)
- [跨阶段验收矩阵](../common/acceptance.md)
- [项目硬件安全规则](../../AGENTS.md)

## 0. 放行边界

完成本清单，只能证明 04A 的离线构建和软件边界检查通过，不能据此宣布“可上板”或“可点动”。

本轮明确禁止：

- 连接 ST-Link、OpenOCD、STM32CubeProgrammer 或目标板
- 接线、上电、接串口、读取实物波形
- 给电机下发占空比或运行命令
- 把仿真结果当成实物标定、保护阈值或运动验收

进入 04A.8 之前，仍必须完成 03C 无动力验收、板型/电平/SWD/复位核对、实测节拍与故障关断检查，并按验收矩阵登记证据。

## 1. 固定基线和工具链

在开始构建前记录：

- [ ] 仓库提交：`git rev-parse HEAD`
- [ ] 工作区状态：`git status --short`
- [ ] CMake、Ninja、Python、Arm GNU GCC 版本
- [ ] Windows 主机和工具链路径
- [ ] 是否使用已有 `.cubemx/` 缓存
- [ ] 本轮使用的构建预设和日期

建议工具最低版本以构建记录为准：CMake 3.22+、Ninja、Python 3.11+；固件构建还需要 `arm-none-eabi-gcc`。主机测试只需要宿主 GCC、CMake、Ninja 和 Unity 源码。

如果要求完全无网络，先确认依赖已经在仓库或本地缓存中。首次补齐锁定依赖可能运行 `prepare_f411.py` 的下载步骤；这不代表需要连接硬件。

## 2. 清理并运行主机测试

进入 `software/stm32f411/`：

    Remove-Item -Recurse -Force build -ErrorAction SilentlyContinue
    cmake --preset host
    cmake --build --preset host
    ctest --preset host --output-on-failure

验收：

- [ ] 配置成功
- [ ] 编译成功且无 warning
- [ ] CTest 全部通过
- [ ] 保存 `build/host/Testing/` 结果
- [ ] 记录测试总数、失败数和任何跳过项

主机测试应覆盖：

- 诊断和观测
- 编码器和编码器端口
- 双 HX711 与 ADC 采集
- PWM 互锁
- TIM1 双零
- 应用层故障注入
- 主循环、节拍、串口忙、看门狗和错误恢复场景

## 3. 运行完整固件预设矩阵

当前 10 个固件预设如下：

| 类型 | Debug | Release |
|---|---|---|
| 基础禁能 | `debug` | `release` |
| 编码器 | `encoders` | `encoders-release` |
| 采集 | `sensors` | `sensors-release` |
| 看门狗 | `watchdog` | `watchdog-release` |
| TIM1 双零 | `tim1-zero` | `tim1-zero-release` |

PowerShell 执行：

    $presets = @(
      'debug', 'release',
      'encoders', 'encoders-release',
      'sensors', 'sensors-release',
      'watchdog', 'watchdog-release',
      'tim1-zero', 'tim1-zero-release'
    )

    foreach ($p in $presets) {
      Write-Host "=== $p ==="

      cmake --preset $p
      if ($LASTEXITCODE) { throw "$p 配置失败" }

      cmake --build --preset $p
      if ($LASTEXITCODE) { throw "$p 构建失败" }

      ctest --test-dir "build/$p" --output-on-failure
      if ($LASTEXITCODE) { throw "$p 测试失败" }
    }

每个预设应留下：

- [ ] ELF 文件和 `.map` 文件
- [ ] `compile_commands.json`
- [ ] CTest 输出
- [ ] 配置、构建和测试的通过/失败摘要

注意：

- `watchdog` 继承采集配置，并额外启用 IWDG
- `tim1-zero` 只能使用基础配置，不能和编码器、采集或看门狗组合
- CMake 的交叉构建会执行 `verify_elf` 测试
- 五种镜像都必须保持 PA8、PA9 低输出，不能包含电机运行入口

## 4. ELF 静态边界检查

以每个预设的 CTest `verify_elf` 为准。重点检查：

- [ ] 向量表位于 `0x08000000`
- [ ] 栈、Flash、SRAM 边界和预留栈布局正确
- [ ] `main`、`app_early`、`app_start`、`app_poll`、`app_tick_begin`、`app_tick_end` 位于 Flash
- [ ] 诊断镜像没有链接 `malloc`、PWM 启动函数或非零 PWM 互锁入口
- [ ] 基础、编码器、采集、看门狗、TIM1 双零符号与预设一致
- [ ] TIM2、I2C、EXTI、ADC/DMA 回调按镜像正确绑定
- [ ] 编码器、采集和看门狗模块没有出现在不应包含它们的镜像中
- [ ] BSS 末端没有越过预留栈
- [ ] 复位和故障路径仍先保持输出禁能

单独重跑某个预设的 ELF 检查：

    ctest --test-dir build/debug -R verify_elf --output-on-failure

如果 ELF 检查失败，不要用手工修改生成物的方式绕过；先检查预设、源码清单、CubeMX 配置和链接脚本。

## 5. 离线可复现性复核

建议至少选择 `debug` 和 `watchdog-release` 做一次完整复核：

- [ ] 不改源码，重复构建，第二次没有额外编译任务
- [ ] 清空 `build/` 后重新构建
- [ ] 比较两次 ELF 或可加载 binary 的 SHA-256
- [ ] 记录构建提交、预设、工具链和配置摘要
- [ ] 保留失败构建的日志和首个失败测试，不覆盖原始结果

提取并计算 binary 哈希：

    arm-none-eabi-objcopy -O binary build/debug/f411_diag.elf build/debug/f411_diag.bin
    Get-FileHash build/debug/f411_diag.bin -Algorithm SHA256

## 6. 修改 IOC 或生成脚本后的额外检查

只有修改 `f411.ioc`、`prepare_f411.py` 或 CubeMX 生成代码时，才执行生成流程：

- [ ] 确认 `CUBEMX_HOME` 指向正确的 CubeMX 安装
- [ ] 依次更新基础、编码器和采集配置
- [ ] 检查生成差异和各配置的 `config.sha256`
- [ ] 对照 `hardware/base_board/netlist.csv` 核对 17 个 Rev B 信号
- [ ] 重新跑完整 10 预设矩阵和 ELF 检查
- [ ] 记录生成器、HAL、CMSIS 和 CubeMX 版本

没有修改 IOC 或生成脚本时，不要为了“完整”重复生成；直接使用仓库中已锁定的生成源码构建。

## 7. 证据记录模板

每个预设至少记录一行：

    commit:
    preset:
    toolchain:
    configure: pass/fail
    build: pass/fail
    ctest: pass/fail
    test_count:
    verify_elf: pass/fail
    elf:
    map:
    binary_sha256:
    config_sha256:
    failure_or_next_step:

构建证据应区分：

- **离线软件证据**：主机测试、交叉编译、ELF 检查、哈希、日志
- **禁能台架证据**：实物板型、电平、波形、SWD、复位、故障关断
- **运动验收证据**：04A.8 之后的脱绳点动、反馈极性、停止距离和限值

本清单只产生第一类证据，不替代后两类。

## 8. 最终判断

勾完本清单后，可以说：

> 04A 禁能诊断固件已完成离线构建、主机模拟和 ELF 边界检查。

不能说：

> 固件已经可以烧录、上板或驱动电机。

后续顺序建议：

1. host
2. debug/release
3. encoders
4. sensors
5. watchdog
6. tim1-zero
7. 可复现性复核
8. 另行完成 03C、实物 04A.1–04A.6，再评估 04A.8
