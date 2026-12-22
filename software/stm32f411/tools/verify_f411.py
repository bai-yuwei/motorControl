"""离线检查最终 ELF 的向量绑定、内存布局和诊断边界。"""

import struct
import subprocess
import sys
import tempfile
from pathlib import Path


def verify(elf: Path, encoders: bool = False, sensors: bool = False,
           watchdog: bool = False, tim1_zero: bool = False) -> None:
    """核对实际链接结果，避免只检查工程配置。"""
    listing = subprocess.check_output(
        ["arm-none-eabi-nm", "--defined-only", elf], text=True
    )
    symbols = {}
    functions = set()
    for row in listing.splitlines():
        address, kind, name = row.split(maxsplit=2)
        symbols[name] = int(address, 16)
        if kind == "T":
            functions.add(name)
    expected = {
        "g_pfnVectors": 0x08000000, "_sdata": 0x20000000, "_estack": 0x20020000,
        "_Min_Heap_Size": 0, "_Min_Stack_Size": 4096,
    }
    for name, value in expected.items():
        if symbols.get(name) != value:
            raise ValueError(f"链接布局不符 {name}")
    for name in ("main", "app_early", "app_start", "app_poll", "app_tick_begin", "app_tick_end",
                 "output_safety_init", "force_outputs_low", "diag_uart_poll"):
        if not 0x08000000 <= symbols[name] < 0x08080000:
            raise ValueError(f"应用入口不在 Flash 内 {name}")
    for name in ("_malloc_r", "malloc", "_sbrk", "HAL_TIM_PWM_Start",
                 "HAL_TIM_PWM_Start_IT", "HAL_TIM_PWM_Start_DMA",
                 "pwm_guard_arm", "pwm_guard_step", "pwm_guard_stop",
                 "tim1_preload_stage"):
        if name in symbols:
            raise ValueError(f"诊断镜像不应链接 {name}")
    for name in ("tim1_preload_start", "tim1_preload_poll", "tim1_preload_zero",
                 "tim1_preload_stop"):
        if (name in symbols) != tim1_zero:
            raise ValueError(f"镜像与 TIM1 双零配置不一致 {name}")
    with tempfile.TemporaryDirectory() as folder:
        raw = Path(folder) / "vectors.bin"
        subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", "-j", ".isr_vector",
                        elf, raw], check=True)
        vectors = raw.read_bytes()
    # Cortex-M 的外部中断从第 16 项开始，F411 的 TIM2_IRQn 为 28。
    checks = [(0, "_estack"), (1, "Reset_Handler"),
              (15, "SysTick_Handler"), (16 + 28, "TIM2_IRQHandler")]
    for name in ("encoder_start", "encoder_tick", "encoder_poll",
                 "HAL_I2C_Mem_Read_IT", "HAL_TIM_Encoder_Start"):
        if (name in symbols) != encoders:
            raise ValueError(f"镜像与编码器配置不一致 {name}")
    if encoders:
        checks.extend([(16 + 31, "I2C1_EV_IRQHandler"), (16 + 32, "I2C1_ER_IRQHandler")])
    for name in ("sensors_start", "sensors_tick", "sensors_poll", "HAL_ADC_Start_DMA"):
        if (name in symbols) != sensors:
            raise ValueError(f"镜像与采集配置不一致 {name}")
    for name in ("watchdog_start", "watchdog_poll", "HAL_IWDG_Init", "HAL_IWDG_Refresh"):
        if (name in symbols) != watchdog or (watchdog and name not in functions):
            raise ValueError(f"镜像与独立看门狗配置不一致 {name}")
    if sensors:
        for name in ("HAL_GPIO_EXTI_Callback", "HAL_ADC_ConvHalfCpltCallback",
                     "HAL_ADC_ConvCpltCallback", "HAL_ADC_ErrorCallback"):
            if name not in functions:
                raise ValueError(f"未绑定采集回调 {name}")
        checks.extend([(16 + 7, "EXTI1_IRQHandler"), (16 + 40, "EXTI15_10_IRQHandler"),
                       (16 + 18, "ADC_IRQHandler"), (16 + 56, "DMA2_Stream0_IRQHandler")])
    for index, name in checks:
        target = symbols[name] | int(index != 0)
        if struct.unpack_from("<I", vectors, 4 * index)[0] != target:
            raise ValueError(f"向量表未绑定 {name}")
        if index and symbols[name] == symbols["Default_Handler"]:
            raise ValueError(f"{name} 仍指向默认异常入口")
    gap = symbols["_sstack"] - symbols["_ebss"]
    if gap < 0:
        raise ValueError("静态数据与预留栈重叠")
    print(f"{elf.name} 向量和布局检查通过，BSS 末端距预留栈底 {gap} 字节。")


if __name__ == "__main__":
    sensors = "--sensors" in sys.argv[2:]
    verify(Path(sys.argv[1]), sensors or "--encoders" in sys.argv[2:], sensors,
           "--watchdog" in sys.argv[2:], "--tim1-zero" in sys.argv[2:])
