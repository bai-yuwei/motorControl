@echo off
setlocal

if not defined ZIG_EXE set "ZIG_EXE=zig"
if defined IMX6ULL_SYSROOT (
  set "SYSROOT=%IMX6ULL_SYSROOT%"
) else (
  set "SYSROOT=%~dp0..\sysroot\linaro_4_9_4"
)

rem Target board glibc baseline is 2.23.
"%ZIG_EXE%" cc -target arm-linux-gnueabihf.2.23 -mcpu=cortex_a7 -mfpu=neon -mfloat-abi=hard --sysroot "%SYSROOT%" %*
