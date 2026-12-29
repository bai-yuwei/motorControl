# i.MX6ULL 交叉编译工具

本目录整理自随板 A 盘资料。当前提供两套 Linux 主机工具链。

- `packages/gcc-linaro-4.9.4-2017.01-x86_64_arm-linux-gnueabihf.tar.xz` 是通用 ARM Linux 工具链。
- `packages/fsl-imx-x11-glibc-x86_64-meta-toolchain-qt5-cortexa7hf-neon-toolchain-4.1.15-2.1.0_20241230.sh` 是正点原子出厂系统使用的 Poky SDK，含目标 sysroot 和 Qt 组件。
- `linaro_4_9_4/` 是已解包的通用工具链。
- `../sysroot/linaro_4_9_4/` 是从 Linaro 工具链的 `arm-linux-gnueabihf/libc` 复制出的可用 sysroot，包含 glibc 头文件、启动文件和目标库。

## 运行边界

资料中的两套工具链均面向 Linux 主机。Linaro 编译器文件的魔数为 ELF，Windows 原生进程不能直接运行。目标板运行时根文件系统只含少量第三方库头文件，缺少 glibc 开发头文件，不能代替交叉编译 sysroot。项目额外提供 Windows 原生 Zig 路径，它使用已整理的 Linaro glibc sysroot 生成 ARM Linux ELF，适合 C99 控制内核和普通 C 程序。随板 Poky SDK 仍保留用于 Linux 主机下的 Qt、Yocto 相关开发。


## WSL 中的路径

将项目放在 Windows 的 `F:\gitBash\motorControl` 时，WSL 中对应路径通常为 `/mnt/f/gitBash/motorControl`。示例环境变量如下。

```sh
export IMX6ULL_TOOLCHAIN=/mnt/f/gitBash/motorControl/software/imx6ull/toolchain/linaro_4_9_4/gcc-linaro-4.9.4-2017.01-x86_64_arm-linux-gnueabihf
export IMX6ULL_SYSROOT=/mnt/f/gitBash/motorControl/software/imx6ull/sysroot/linaro_4_9_4
export PATH="$IMX6ULL_TOOLCHAIN/bin:$PATH"
arm-linux-gnueabihf-gcc --sysroot="$IMX6ULL_SYSROOT" -march=armv7-a -mfpu=neon -mfloat-abi=hard -v
```

## Windows 原生 Zig

Windows 下安装 Zig 后，`toolchain/zig_cc.cmd` 会调用 Zig 的 C 编译器，并自动使用本目录的 sysroot。新开的 PowerShell 通常可以直接找到 `zig`。如果当前终端尚未刷新 PATH，可以临时设置 `ZIG_EXE` 指向 `zig.exe`。

项目提供了 `cmake/toolchain_zig_arm_linux.cmake`，最小验证工程位于 `tests/zig_smoke/`。

```powershell
$env:ZIG_EXE = "C:\path\to\zig.exe"
$root = (Get-Location).Path
$toolchain = Join-Path $root "software/imx6ull/cmake/toolchain_zig_arm_linux.cmake"
cmake -S (Join-Path $root "software/imx6ull/tests/zig_smoke") `
  -B (Join-Path $root "build/imx6ull/zig_smoke") -G Ninja `
  ("-DCMAKE_TOOLCHAIN_FILE=" + $toolchain)
cmake --build (Join-Path $root "build/imx6ull/zig_smoke")
```

## 来源校验

```text
gcc-linaro-4.9.4-2017.01-x86_64_arm-linux-gnueabihf.tar.xz
SHA256 22914118FD963F953824B58107015C6953B5BBDCCBDCF25AD9FD9A2F9F11AC07

fsl-imx-x11-glibc-x86_64-meta-toolchain-qt5-cortexa7hf-neon-toolchain-4.1.15-2.1.0_20241230.sh
SHA256 887BEB4B0BE626FABC81A4906C12E9DA97FFE27F95770E403D23C0A1FFCEACEE
```

如果 `zig` 已经在 PATH 中，可以省略 `ZIG_EXE`。当前终端没有刷新 PATH 时，重新打开 PowerShell，或继续设置该变量。
