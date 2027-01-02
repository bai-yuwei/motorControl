# 04B · i.MX6ULL 离线构建与测试记录

本记录对应 04B 批次 A，以及批次 D、E 中可以在没有板卡的情况下先行验证的主机侧基础设施。协议草案仍待用户确认，当前实现只用于离线解析、伪终端状态机和记录完整性测试，不连接真实 UART，不上电，不烧录，也不产生运动命令。

## 本轮范围

- 建立 `software/imx6ull/` 的 CMake/C99 主机工程和 `imx6ull_host` 命令行骨架。
- 实现 v1.0 草案帧的 CRC-16/CCITT-FALSE、固定长度检查、增量解码、坏帧恢复和 100 ms 组帧超时。
- 实现会话握手、严格序号、重复请求识别、STOP 例外、断线撤权和重新握手回待机。
- 实现有界记录队列、拍号顺序检查、32 位拍号回绕和 CSV 导出。
- 实现可移植传输层，支持有界发送队列、非阻塞写回调、部分写入、阻塞重试和接收统计。
- 实现会话状态机的离线部分，支持握手、严格序号、STOP 幂等、授权租期、心跳续租、过期撤权、断线撤权、响应重放和事件环形日志。
- 实现试验记录包的离线部分，保存原始二进制记录、CSV、元数据和 CRC-32，识别缺拍、重复、乱序及未完成试验。
- 增加参数和场景 JSON 校验工具，检查版本、必需字段、有限数值、步长、激励类型和非仿真场景的台架许可。
- 增加参数候选提交、回读、回滚和复位恢复，以及场景加载、仿真授权、批量执行、停止和回调失败中止。
- 增加部署包生成器，输出程序、配置模板、SHA-256 清单、只读待机安装脚本和上一版回退脚本。
- 增加分批回放比较器，检查批次连续性、零漏拍、零重复，并定位首个错误拍和误差列。
- 增加隔离网络服务状态机原型，覆盖认证、只读查询、唯一控制权、重复请求重放、租期超时、停止和断开撤权。
- 增加资源与恢复原型，拒绝磁盘/队列/记录大小超限，活动试验异常重启后恢复为只读待机，并支持日志轮换。
- 增加 JSON 行 socket 适配层，支持拆包、认证、幂等重放、坏请求和双客户端冲突测试。
- 增加 `offline_acceptance.py` 汇总入口，统一运行 CTest、主机 self-test、输入校验和 Python 离线测试并输出 JSON 报告。
- 增加部署包清单验证和篡改拒绝测试，并完成本地服务千次状态查询压力回归与跨实例恢复读取。
- POSIX UART 端点和现代只读诊断 CLI 保留在 PC 侧源码与测试中。另提供不依赖 `dataclasses` 和新式类型语法的 `uart_diagnostic_legacy.py`，可在板端 Python 3.5.1 解析，部署包只携带该兼容脚本。
- 增加协议确认前的二进制伪终端回环，覆盖固定握手向量、拆包粘包、CRC/超时、严格序号、重放、未知类型和 STOP。
- 增加可注入字节端点的非阻塞 UART 传输和会话客户端，覆盖部分写入、发送队列、STOP 优先级、增量解码、同步字丢弃、CRC/组帧超时统计、HELLO、严格序号、响应重试、读错误撤权、授权租期、断线、进程退出、MCU 复位和重连待机；该客户端只用于离线伪终端，未打开真实串口。
- 增加 POSIX 非阻塞串口端点和只读诊断 CLI。端点只在显式传入设备路径时打开，CLI 仅提供 `hello`、`status`、`fault`、`version` 和 `stop`，不会自动授权或运行场景；Windows 侧用 socketpair 验证读写和超时参数。
- 增加试验包 `index.json` 导出与哈希校验，并用独立 Python 进程验证活动试验恢复到只读待机。
- 使用协议草案中的空载荷与 12 字节 `HELLO` 固定向量做主机单测，并覆盖拆包、粘包、坏长度、坏 CRC、过期帧、重复序号、序号回绕和未知类型响应。
- 使用内存字节流测试传输层的多帧排队、部分写入、暂时阻塞、写回调异常、队列满、连续接收和 CRC 错误计数。
- 使用会话单测测试授权租期、心跳续租、到期撤权、重复 `STOP`、断线、重连待机、响应缓存和事件日志。
- 使用临时文件测试完整记录包、元数据导出、CRC-32、缺拍和重复样本中止。
- 使用可注入原始记录写回调模拟磁盘写入失败，确认试验标记为中止且停止路径保留可读元数据。
- 使用 pytest 校验仓库权威参数和场景，并注入缺版本、非有限数值、非法时序和缺少台架许可的错误样例。
- 使用 pytest 验证参数版本切换不会混用旧值，场景执行只在授权后开始，回调错误保留前缀并中止本轮。
- 使用临时文件验证部署包清单哈希、固定内容和回退脚本均被打包。
- 使用合成向量验证正常分批、拍号缺口、重复批次和人为修改一拍后的定位结果。
- 使用本地服务单测验证第二客户端冲突、错误令牌、远程 PWM 拒绝、超时和停止。
- 使用临时目录验证资源拒绝、未完成试验恢复、完整试验恢复和日志轮换。
- 使用 `socket.socketpair()` 验证分段请求、坏 JSON、远程控制拒绝和双客户端唯一控制权。
- 使用 `offline_acceptance.py --skip-build` 生成通过的结构化离线验收报告。
- 使用临时 zip 验证文件哈希篡改会被拒绝，使用 1000 次状态查询检查服务稳定性。
- 使用二进制回环测试固定帧向量和诊断命令，使用独立进程读取状态文件并生成导出索引。
- 使用 04B.4/04B.5 会话测试覆盖部分写入、STOP 优先、CRC 错误、组帧超时、读错误、租期到期、断线撤权、进程退出、MCU 复位和重连待机。

## 验证证据

### 2027-01-02 资源监测、轮换与部署恢复

基于 `30213c4` 工作区，含上节任务对应的未提交改动。复跑入口见[主机工具说明](../../software/imx6ull/README.md#只读监测与部署校验)，[板端复核](plan_mx6ull.md#04b3-与-04b11-板端资源及清单复核2027-01-02)单独记录。本机证据位于 `logs/imx6ull/20270102_monitor/`。

- `offline.json` 对应干净构建目录 `build/imx6ull/monitor_pc`。主机自检、输入校验、CTest 3/3、i.MX6ULL pytest 119 项通过。全仓 264 项通过（含上述 119 项），anyio、dash 各一条弃用警告，F411 主机 CTest 45/45。详见 `pytest.txt` 和 `f411_ctest.txt`。
- PC 事件日志用 256 B 和 2 份备份强制轮换，重开两轮并检查未记录客户端标识、令牌或请求编号。另测归档日志同时间戳、非法前缀和目录排除。独立测试服务在连接存续时异常退出，启动新进程后旧令牌被拒绝，重新连接只读待机。注入 fsync 失败后，原活动记录仍可恢复。
- 临时目录中用模拟主程序、模拟 init 和隔离路径验证两版安装和回退。解包内容变更、新程序自检失败、无备份、备份损坏均在停止服务前拒绝。回退前按安装时的备份校验值核对文件，原安装版本另存。此测试不涉及系统 init、真实断电或 ARM 程序执行。
- `arm_abi.txt` 与 `bundle_manifest.json` 对应 ARM ELF32 hard-float 构建，最高 GLIBC 依赖 2.17。ZIP 内 9 个载荷文件加清单，已检查 ZIP、解包文件、Shell 语法及 Python 3.5 语法。SHA-256 用于检查内容一致性，不提供发行者身份认证。

### 2027-01-02 慢盘、异常退出、参数回退与只读服务持续测试

基于 `30213c4` 工作区，使用 Windows PC、临时文件、模拟 MCU 和独立 TCP 回环端口。原始输出在本机忽略目录 `logs/imx6ull/20270102_resilience/`。本轮未操作开发板。

在仓库根目录复跑。持续测试单独运行，常规 pytest 仅跑两次短连接。

```powershell
$env:PYTHONUTF8 = '1'
python -B software/imx6ull/tests/readonly_soak.py --seconds 180
python -B -m pytest -q -s software/imx6ull/tests/test_experiment_control.py software/imx6ull/tests/test_recovery.py software/imx6ull/tests/test_read_only_service.py
python -B software/imx6ull/tools/offline_acceptance.py --build-dir build/imx6ull/resilience
python -B -m pytest -q
cmake --build software/stm32f411/build/host --parallel
ctest --test-dir software/stm32f411/build/host --output-on-failure
```

| 项目 | 结果 | 证据 |
|---|---|---|
| 04B.6 慢盘 | 仅仿真模式启用独立写入线程。4000 拍场景在 128 项队列满时中止，先对内存模拟端执行 STOP，再释放写入闸门。重复 50 轮均留下连续 128 拍。模拟 STOP 调用耗时 P95 为 0.224 ms，最大 0.691 ms | `slow_writer.json`，重复执行 `test_slow_writer_cannot_block_simulated_stop`，每轮独立临时目录 |
| 04B.6 收尾 | 末拍写入未结束时，重复人工停止仅通知一次，收尾期间拒绝加载下一轮。模拟写盘错误后保留此前成功的样本，禁止自动续跑 | `targeted.txt` |
| 04B.7 参数 | 连续提交后仅允许回退一次，按整份快照恢复，复位清除候选与回退历史。无效替换不会使旧候选误提交 | `targeted.txt` |
| 04B.11 异常退出 | 子进程在完成状态文件替换前强制退出，重新读取仍为活动记录。恢复后进入只读待机并保留上次试验编号，拒绝覆盖活动或损坏的记录 | `targeted.txt` |
| 04B.11 持续查询 | 180.024 s 内 180 次 TCP 连接、18000 次 STATUS 查询。旧令牌均被拒绝，结束残留会话为 0。查询往返 P99 为 1.270 ms，最大 15.762 ms，测试进程含客户端累计 CPU 时间 10.703 s | `readonly_soak.json` |

干净构建、主机自检、输入校验、i.MX6ULL CTest 3/3 和 95 项 Python 测试通过（`offline.json`）。全仓 pytest 240 项通过（含上述 95 项），anyio、dash 各一条弃用警告。F411 主机 CTest 45/45（`pytest.txt`、`f411_ctest.txt`）。

慢盘由事件阻塞写入回调模拟，计时仅覆盖调用 `client.stop()` 至内存应答。参数快照在进程内保存。上述结果不覆盖板端 eMMC 压力、真实 UART 或输出关断延迟、掉电持久性、跨进程参数回滚及板端长时资源峰值。

### 2027-01-02 记录中止、写入失败与跨批回放

基于 `196a161` 的工作区，证据位于本机忽略目录 `logs/imx6ull/20270102_recovery/`。复跑时在仓库根目录执行下列命令。

```powershell
$env:PYTHONUTF8 = '1'
python -B software/imx6ull/tools/offline_acceptance.py --build-dir build/imx6ull/recovery_clean
ctest --test-dir build/imx6ull/recovery_clean -V -R log_roundtrip
python -B -m pytest -q
cmake --build software/stm32f411/build/host --parallel
ctest --test-dir software/stm32f411/build/host --output-on-failure
```

- C 写入回调在第二个样本模拟失败，另测只读元数据流、队列满和介质恢复。写入出错后拒绝继续追加，正常中止先排空队列，元数据写失败也不会保留完成状态。只验证标准库写入和刷新结果，未做实盘耗尽、断电持久性或实时停机延迟测试。
- [跨语言回放测试](../../software/imx6ull/tests/log_roundtrip.py)在临时目录核对当前 PC 小端结构体、CSV 各字段、原始文件 CRC32、元数据和导出索引。完整 130 拍按 64、64、2 分批，跨过 u32 回绕，修改第 66 行反馈后定位到拍号 1。67 拍中止样例保留末尾 3 拍，元数据标记中止。空数据、空比较列、非有限容差和越界拍号均拒绝。见 `log_roundtrip.txt`。
- `offline.json` 记录干净构建、CTest 3/3、自检、输入校验和 75 项 i.MX6ULL Python 测试通过。全仓 pytest 220 项通过（含这 75 项），anyio、dash 各一条弃用警告。F411 主机 CTest 45/45。见 `pytest.txt` 和 `f411_ctest.txt`。
- Zig 交叉构建关闭主机测试，`readelf` 核对 ARM ELF32、硬浮点、最高 GLIBC 依赖 2.17，见 `arm_abi.txt`。未部署该构建。板端 PTY 复核另见 [04B 计划](plan_mx6ull.md#断线恢复复核2027-01-02)。

### 2027-01-01 验收入口

2027-01-01 追加修复离线验收入口。指定不存在的构建目录时，脚本现在会先使用 Ninja 自动执行 CMake 配置；命令不可启动时返回结构化失败项，不再抛出未处理的 `FileNotFoundError`。回归测试覆盖了缺失命令和新构建目录路径。

```powershell
python software/imx6ull/tools/offline_acceptance.py `
  --build-dir build/imx6ull-current `
  --output logs/imx6ull/current_offline_acceptance_full.json
```

- CMake 自动配置、增量构建、CTest、`imx6ull_host --self-test`、参数/场景校验全部通过。
- Python 测试 `51 passed`，有 2 个第三方 pytest 弃用警告，未发现项目测试失败。
- 结构化报告保存在本机忽略目录 `logs/imx6ull/current_offline_acceptance_full.json`。

执行目录为仓库根目录，构建产物位于被忽略的 `build/`。

```powershell
cmake -S software/imx6ull -B build/imx6ull-host -G Ninja -DIMX6ULL_BUILD_TESTS=ON
cmake --build build/imx6ull-host --parallel
ctest --test-dir build/imx6ull-host --output-on-failure
build/imx6ull-host/imx6ull_host.exe --self-test
```

2026-12-30 15:05（UTC+8）结果如下。

- C99 主机库、命令行程序和测试程序构建成功。
- `imx6ull_core_tests`：1/1 通过。
- `imx6ull_host --self-test`：通过。
- 编译选项包含 `-Wall -Wextra -Werror -pedantic`，本轮无警告。

交叉编译入口使用现有 Zig wrapper，命令如下。

```powershell
$toolchain = (Resolve-Path software/imx6ull/cmake/toolchain_zig_arm_linux.cmake).Path
cmake -S software/imx6ull/tests/zig_smoke -B build/imx6ull-zig-smoke -G Ninja `
  "-DCMAKE_TOOLCHAIN_FILE=$toolchain"
cmake --build build/imx6ull-zig-smoke --parallel
readelf -h build/imx6ull-zig-smoke/imx6ull_zig_smoke
readelf -l build/imx6ull-zig-smoke/imx6ull_zig_smoke
```

检查结果为 `ELF32`、`ARM`、`hard-float ABI`，动态加载器为 `/lib/ld-linux-armhf.so.3`。这只是随板 sysroot 的离线 ABI 检查，不能代替 04B.1 的板端启动日志。

2026-12-31 19:20（UTC+8）在新建构建目录 `build/imx6ull-zig-smoke-clean` 重复核对交叉编译入口：

- 首次 CMake 配置实际加载 `software/imx6ull/cmake/toolchain_zig_arm_linux.cmake`，构建成功且无工具链缓存警告。
- `readelf` 确认产物为 `ELF32`、`Machine=ARM`、hard-float ABI，动态加载器为 `/lib/ld-linux-armhf.so.3`。
- 本轮只验证交叉编译和目标 ABI，未部署到板端，也未启动服务。摘要保存在本机忽略目录 `logs/imx6ull/20261231_192058/abi_check.txt`。
- 2026-12-31 的部署前复核发现 Zig 默认目标会引用高于板端的 glibc。`software/imx6ull/toolchain/zig_cc.cmd` 已锁定 `arm-linux-gnueabihf.2.23`，正式产物最高 GLIBC 依赖为 2.17，随后在板端验证通过。

2026-12-30 20:59（UTC+8）追加执行统一离线验收入口：

```powershell
python software/imx6ull/tools/offline_acceptance.py `
  --build-dir build/imx6ull-clean2 `
  --output logs/imx6ull/20261230_205926/offline_acceptance.json
```

- CMake 增量构建、`imx6ull_core_tests`、`imx6ull_host --self-test` 和参数/场景校验全部通过。
- Python 测试 `31 passed`，有 2 个第三方 pytest 弃用警告，未发现项目测试失败。
- 结构化报告保存在本机忽略目录 `logs/imx6ull/20261230_205926/offline_acceptance.json`。

## 看板结论

| 工作包 | 本轮结论 | 下一步 |
|---|---|---|
| A 协议和工程骨架 | 离线部分完成 | 协议草案确认后冻结向量并扩展错误响应测试 |
| B 板卡核查 | 进行中，已取得只读系统和 UART3 软件侧证据 | 补齐 V2.2 针序、跳线隔离、电平和启动日志 |
| C 部署基线 | 新包已完成[安装、回退、恢复和清单复核](plan_mx6ull.md#04b3-整包部署与回退2027-01-02) | 后续获准重启时复核新版冷启动 |
| D 会话联调 | [PC D29 对拍及板端 PTY 重放通过](plan_mx6ull.md)，真实 UART 待验 | 协议确认、针序和电平核对后接入真实 UART，再安排无动力联调 |
| E 记录与参数 | 慢盘停止、记录回放和参数快照回退已离线验证 | 确认板端记录字段，补测实盘压力和持久化恢复 |
| F 禁能回放 | 离线比较器完成 | 等待 04A.7、04C.2–6 后接入真实向量 |
| G 网络与恢复 | PC 进程恢复、[板端 36000 次回环查询及一次日志轮换](plan_mx6ull.md#04b11-板端只读负载与日志轮换2027-01-02)已验证 | 补测板端权限隔离、长时负载及异常掉电 |
| H 04B.12/13 | 主机侧离线验收汇总完成 | 依赖板端、网络和硬件验收 |

离线结果不授予接线、上电、烧录、运动或联网验收权限。
