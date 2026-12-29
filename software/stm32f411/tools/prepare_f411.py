"""核对 04A 工程源码，按需在隔离目录运行 CubeMX，不连接目标板。"""

import argparse
import csv
import hashlib
import re
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NETLIST = ROOT.parents[1] / "hardware/base_board/netlist.csv"
CACHE = ROOT / ".cubemx"
MX = ROOT / "cubemx"
COMMON = MX / "common"
FW = CACHE / "STM32Cube/Repository/STM32Cube_FW_F4_V1.28.3"
IOC = ROOT / "f411.ioc"
ENCODER_PINS = {"PA6": "S_TIM3_CH1", "PA7": "S_TIM3_CH2",
                "PB8": "I2C1_SCL", "PB9": "I2C1_SDA"}
SENSOR_PINS = {"PA5": "ADCx_IN5", "PA1": "ADCx_IN1", "PB1": "GPXTI1", "PB13": "GPXTI13"}

# STM32CubeF4 v1.28.3 的子模块与本工程所需的 CMSIS 核心头文件。
ARCHIVES = {
    "STMicroelectronics/cmsis_device_f4": (
        "3c77349ce04c8af401454cc51f85ea9a50e34fc1",
        "a6d6001845f236d17dc5aa721a0e8a1bc011739a055095a40f37164e8e71ce79",
        FW / "Drivers/CMSIS/Device/ST/STM32F4xx",
    ),
    "STMicroelectronics/stm32f4xx-hal-driver": (
        "b6f0ed3829f3829eb358a2e7417d80bba1a42db7",
        "db48e624fd80cc87d1ac4c2797c3e8dbba87710297c39e99e9b6db6005d4d181",
        FW / "Drivers/STM32F4xx_HAL_Driver",
    ),
    "ThrowTheSwitch/Unity": (
        "v2.6.1",
        "a27c9779a6ca56a0c5d9b59e139d1c7992eb85254a00add52eaf74a5254aa9f0",
        CACHE / "unity",
    ),
}
FILES = {
    "package.xml": "2ca0b2176def28e82823a90254da021ca0de0e42e3bac6822a3c02480bde36d4",
    "Release_Notes.html": "163a4a83462fab4281053d0a7fb08b22b41023655dded8b5ae5ddc3c21898345",
    "core_cm4.h": "f5b63d52dd1557b15ca414cb59c264f595a7b5669db2a5878dffe22f4caedc8c",
    "cmsis_compiler.h": "b51963d271c1571ca3463654c76aa7ea50c4eac5d0a2710df10414ac64d9e0f8",
    "cmsis_gcc.h": "43bfd1fe69fbbc2ca70aaf7d43cc3e20f16e0c7f66e1bdef9b51af6dc14b2617",
    "cmsis_version.h": "184c19fd3ee73632edf35a0b4d49cd48be75fbf49e6ccb19d9db05fa83bea4b3",
    "mpu_armv7.h": "29206b52ee02290ed6f5a5415ebd4187de802cf176d9b3cb844390d8e5571372",
}


def download(path: Path, url: str, digest: str) -> None:
    """仅补齐缺失文件，首次下载及复用缓存时都校验摘要。"""
    if path.exists():
        data = path.read_bytes()
    else:
        print(f"下载 {url}", flush=True)
        with urllib.request.urlopen(url, timeout=90) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"校验失败，请检查来源和缓存 {path}")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def fetch(host_only: bool) -> None:
    """展开锁定版本的第三方源码，主机测试只需要 Unity。"""
    for repo, (ref, digest, folder) in ARCHIVES.items():
        if host_only != (folder == CACHE / "unity"):
            continue
        archive = CACHE / (repo.split("/")[1] + ".zip")
        download(archive, f"https://codeload.github.com/{repo}/zip/{ref}", digest)
        with zipfile.ZipFile(archive) as files:
            for entry in files.infolist():
                if entry.is_dir():
                    continue
                target = folder.joinpath(*Path(entry.filename).parts[1:])
                if not target.resolve().is_relative_to(folder.resolve()):
                    raise ValueError(entry.filename)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(files.read(entry))
    if host_only:
        for name in ("src/unity.c", "src/unity.h", "src/unity_internals.h", "LICENSE.txt"):
            target = ROOT / "third_party/unity" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(CACHE / "unity" / name, target)
        return
    base = "https://raw.githubusercontent.com/STMicroelectronics/STM32CubeF4/v1.28.3"
    for name, digest in FILES.items():
        path = f"Drivers/CMSIS/Include/{name}" if name.endswith(".h") else name
        download(FW / path, f"{base}/{path}", digest)


def check_pins(config: Path, profile: str = "") -> None:
    """逐一对照 Rev B 网表和诊断阶段允许的引脚功能。"""
    with NETLIST.open(encoding="utf-8") as stream:
        pins = {r["function"]: r["net"] for r in csv.DictReader(stream)
                if r["reference"] in ("J6", "J7", "J8")
                and r["function"].startswith("P") and r["net"] != "-"}
    settings = dict(line.split("=", 1) for line in config.read_text().splitlines() if "=" in line)
    modes = {"PA13": "SYS_JTMS-SWDIO", "PA14": "SYS_JTCK-SWCLK",
             "PA2": "USART2_TX", "PA3": "USART2_RX",
             **dict.fromkeys(("PA8", "PA9", "PB0", "PB12"), "GPIO_Output")}
    if profile:
        modes.update(ENCODER_PINS)
    if profile == "sensors":
        modes.update(SENSOR_PINS)
    if len(pins) != 17 or settings["Mcu.CPN"] != "STM32F411CEU6":
        raise ValueError("器件或引脚数与 Rev B 不一致")
    for pin, net in pins.items():
        if (settings.get(f"{pin}.GPIO_Label") != net
                or settings.get(f"{pin}.Signal") != modes.get(pin, "GPIO_Analog")
                or settings.get(f"{pin}.PinState", "GPIO_PIN_RESET") != "GPIO_PIN_RESET"):
            raise ValueError(f"检查引脚 {pin} 与网络 {net}")
    print("Rev B 网表与诊断配置核对通过，共 17 个引脚。")


def hook(source: Path, hooks: dict[str, str]) -> None:
    """仅在生成副本的用户区接入应用，模板变化时停止。"""
    text = source.read_text(encoding="utf-8")
    for tag, body in hooks.items():
        start = f"/* USER CODE BEGIN {tag} */"
        end = f"/* USER CODE END {tag} */"
        before, marker, tail = text.partition(start)
        old, close, after = tail.partition(end)
        # CubeMX 把 while 的右花括号留在用户区 3，轮询必须插在它前面。
        loop = tag == "3"
        expected = "}" if loop else ""
        if not marker or not close or old.strip() != expected or start in after:
            raise ValueError(f"检查生成模板 {source} 的 {tag} 用户区")
        inserted = "\n    " + body + old if loop else "\n  " + body + "\n  "
        text = before + marker + inserted + close + after
    source.write_text(text, encoding="utf-8")


def enable_sensors(settings: dict[str, str]) -> None:
    """在编码器配置上增加双 HX711 就绪中断及 TIM2 同步的双通道 ADC 扫描。"""
    for pin, signal in SENSOR_PINS.items():
        settings[f"{pin}.Signal"] = signal
    for line in (1, 13):
        settings[f"PB{line}.GPIOParameters"] += ",GPIO_ModeDefaultEXTI"
        settings[f"PB{line}.GPIO_ModeDefaultEXTI"] = "GPIO_MODE_IT_FALLING"
        settings[f"SH.GPXTI{line}.0"] = f"GPIO_EXTI{line}"
        settings[f"SH.GPXTI{line}.ConfNb"] = "1"
    for irq in ("EXTI1", "EXTI15_10", "ADC", "DMA2_Stream0"):
        settings[f"NVIC.{irq}_IRQn"] = r"true\:2\:0\:false\:false\:true\:true\:true\:true"

    settings["TIM2.IPParameters"] += ",TIM_MasterOutputTrigger"
    settings["TIM2.TIM_MasterOutputTrigger"] = "TIM_TRGO_UPDATE"
    adc = {
        "ClockPrescaler": "ADC_CLOCK_SYNC_PCLK_DIV4", "ScanConvMode": "ENABLE",
        "NbrOfConversionFlag": "1", "NbrOfConversion": "2", "master": "1",
        "ContinuousConvMode": "DISABLE", "DMAContinuousRequests": "ENABLE",
        # ADC 使用 TIM2_CH2 比较事件，固定在每个 1 ms 控制拍的 20 µs 处采样。
        "ExternalTrigConv": "ADC_EXTERNALTRIGCONV_T2_CC2",
        "ExternalTrigConvEdge": "ADC_EXTERNALTRIGCONVEDGE_RISING",
    }
    for index, channel in enumerate((5, 1)):
        settings[f"SH.ADCx_IN{channel}.0"] = f"ADC1_IN{channel},IN{channel}"
        settings[f"SH.ADCx_IN{channel}.ConfNb"] = "1"
        suffix = rf"-{index}\#ChannelRegularConversion"
        adc["Rank" + suffix] = str(index + 1)
        adc["Channel" + suffix] = f"ADC_CHANNEL_{channel}"
        adc["SamplingTime" + suffix] = "ADC_SAMPLETIME_144CYCLES"
    settings["ADC1.IPParameters"] = ",".join(adc)
    settings.update({f"ADC1.{k}": v for k, v in adc.items()})
    dma = {
        "Instance": "DMA2_Stream0", "Direction": "DMA_PERIPH_TO_MEMORY",
        "PeriphInc": "DMA_PINC_DISABLE", "MemInc": "DMA_MINC_ENABLE",
        "PeriphDataAlignment": "DMA_PDATAALIGN_HALFWORD",
        "MemDataAlignment": "DMA_MDATAALIGN_HALFWORD",
        "Mode": "DMA_CIRCULAR", "Priority": "DMA_PRIORITY_HIGH",
        "FIFOMode": "DMA_FIFOMODE_DISABLE",
    }
    settings.update({"Dma.Request0": "ADC1", "Dma.RequestsNb": "1",
                     "Dma.ADC1.0.RequestParameters": ",".join(dma)})
    settings.update({f"Dma.ADC1.0.{k}": v for k, v in dma.items()})
    settings["ProjectManager.functionlistsort"] += (
        ",8-MX_DMA_Init-DMA-false-HAL-true,9-MX_ADC1_Init-ADC1-false-HAL-true")


def configure_profile(config: Path, profile: str) -> None:
    """只修改独立诊断副本。沿用主配置的时钟、低输出、SWD 和串口。"""
    lines = config.read_text(encoding="utf-8").splitlines()
    settings = dict(line.split("=", 1) for line in lines if "=" in line)
    for pin, signal in ENCODER_PINS.items():
        settings[f"{pin}.Signal"] = signal
    ips = ["TIM3", "I2C1"]
    if profile == "sensors":
        ips.extend(["ADC1", "DMA"])
    for ip in ips:
        index = int(settings["Mcu.IPNb"])
        settings[f"Mcu.IP{index}"] = ip
        settings["Mcu.IPNb"] = str(index + 1)
    for channel in (1, 2):
        key = f"SH.S_TIM3_CH{channel}"
        settings[f"{key}.0"] = f"TIM3_CH{channel},Encoder_Interface"
        settings[f"{key}.ConfNb"] = "1"
    settings.update({
        "TIM3.IPParameters": "EncoderMode,Period",
        "TIM3.EncoderMode": "TIM_ENCODERMODE_TI12",
        "TIM3.Period": "65535",
        "PB8.Mode": "I2C", "PB9.Mode": "I2C",
        "I2C1.IPParameters": "ClockSpeed",
        "I2C1.ClockSpeed": "100000",
    })
    for irq in ("EV", "ER"):
        settings[f"NVIC.I2C1_{irq}_IRQn"] = r"true\:2\:0\:false\:false\:true\:true\:true\:true"
    settings["ProjectManager.functionlistsort"] += (
        ",6-MX_TIM3_Init-TIM3-false-HAL-true,7-MX_I2C1_Init-I2C1-false-HAL-true")
    if profile == "sensors":
        enable_sensors(settings)
    config.write_text(lines[0] + "\n" + "".join(f"{k}={v}\n" for k, v in settings.items()),
                      encoding="utf-8")
    check_pins(config, profile)


def check_sensor_init(project: Path) -> None:
    """部分 CubeMX 版本只记录 DMA 导入警告，必须检查真正参与构建的初始化代码。"""
    src = project / "Src"
    main = (src / "main.c").read_text(encoding="utf-8")
    msp = (src / "stm32f4xx_hal_msp.c").read_text(encoding="utf-8")
    irq = (src / "stm32f4xx_it.c").read_text(encoding="utf-8")
    if main.index("MX_DMA_Init();") > main.index("MX_ADC1_Init();"):
        raise ValueError("DMA 时钟必须在 ADC1 初始化前启用")
    if (re.findall(r"sConfig\.Channel = ADC_CHANNEL_(\d+);", main) != ["5", "1"]
            or re.findall(r"sConfig\.Rank = (\d+);", main) != ["1", "2"]):
        raise ValueError("ADC 扫描顺序应为 R_IS、L_IS")
    for token in ("ADC_CLOCK_SYNC_PCLK_DIV4", "ADC_EXTERNALTRIGCONV_T2_CC2",
                  "ADC_RESOLUTION_12B", "ADC_DATAALIGN_RIGHT", "ScanConvMode = ENABLE",
                  "ContinuousConvMode = DISABLE", "NbrOfConversion = 2;",
                  "ADC_EXTERNALTRIGCONVEDGE_RISING", "ADC_SAMPLETIME_144CYCLES",
                  "DMAContinuousRequests = ENABLE", "TIM_TRGO_UPDATE", "GPIO_MODE_IT_FALLING",
                  "HX1_DT_Pin|HX2_DT_Pin", "__HAL_RCC_DMA2_CLK_ENABLE();"):
        if token not in main:
            raise ValueError(f"缺少采集配置 {token}")
    for token in ("DMA2_Stream0", "DMA_CHANNEL_0", "DMA_PERIPH_TO_MEMORY",
                  "DMA_PINC_DISABLE", "DMA_MINC_ENABLE", "DMA_PDATAALIGN_HALFWORD", "DMA_MDATAALIGN_HALFWORD",
                  "DMA_CIRCULAR", "DMA_FIFOMODE_DISABLE"):
        if f"= {token};" not in msp:
            raise ValueError(f"缺少 ADC DMA 配置 {token}")
    for call in ("HAL_GPIO_EXTI_IRQHandler(HX1_DT_Pin);", "HAL_GPIO_EXTI_IRQHandler(HX2_DT_Pin);",
                 "HAL_ADC_IRQHandler(&hadc1);", "HAL_DMA_IRQHandler(&hdma_adc1);"):
        if call not in irq:
            raise ValueError(f"未接入采集中断 {call}")


def input_digest() -> str:
    """统一换行后记录配置和生成脚本版本，兼容 Git 的 LF 与 CRLF 检出。"""
    inputs = (IOC, Path(__file__))
    data = "\0".join(path.read_text(encoding="utf-8") for path in inputs)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def export_sources(work: Path, profile: str) -> None:
    """只导出构建输入，公共文件由基础配置维护，派生配置必须与之相同。"""
    common = [work / "startup_stm32f411xe.s", work / "STM32F411xx_FLASH.ld"]
    common.extend(work / "Core/Src" / name for name in
                  ("syscalls.c", "sysmem.c", "system_stm32f4xx.c"))
    project = MX / (profile or "base")
    files = {COMMON / path.name: path for path in common}
    for folder, pattern in (("Inc", "*.h"), ("Src", "*.c")):
        for path in (work / "Core" / folder).glob(pattern):
            if path not in common:
                files[project / folder / path.name] = path
    if profile:
        files[project / IOC.name] = work / IOC.name
    for target, path in files.items():
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".ld":
            # 按 ST 模板说明兼容 GCC 10，直接维护各版本工具链共用的脚本。
            text = text.replace("(READONLY)", "")
        if profile and target.parent == COMMON:
            if target.read_text(encoding="utf-8") != text:
                raise ValueError(f"共用文件不一致，请先检查基础配置 {target}")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    (project / "config.sha256").write_text(input_digest() + "\n", encoding="ascii")


def check_sources(profile: str) -> None:
    """构建前只读检查工程内的配置及采集初始化，不访问生成缓存。"""
    project = MX / (profile or "base")
    if (project / "config.sha256").read_text(encoding="ascii").strip() != input_digest():
        raise ValueError("基础配置或生成脚本已变更，请按构建说明重新生成 CubeMX 源码")
    if profile:
        check_pins(project / IOC.name, profile)
    if profile == "sensors":
        check_sensor_init(project)


def generate(cube: Path, profile: str) -> None:
    """在隔离工作目录中运行 CubeMX 的命令行生成器。"""
    cube = cube.resolve()
    java = cube / "jre/bin/java.exe"
    if not (FW / "package.xml").is_file():
        raise FileNotFoundError("请先运行 --fetch 准备固件依赖")
    with tempfile.TemporaryDirectory(dir=CACHE) as temp:
        generate_project(java, cube, profile, Path(temp) / "f411")


def generate_project(java: Path, cube: Path, profile: str, work: Path) -> None:
    """校验临时工程，在用户区接入应用后同步到源码目录。"""
    work.mkdir()
    config = work / IOC.name
    shutil.copyfile(IOC, config)
    suffix = f"_{profile}" if profile else ""
    if profile:
        configure_profile(config, profile)
    script = CACHE / f"generate{suffix}.txt"
    script.write_text(f"config load {config.as_posix()}\n"
                      "project generate noFirmwareDownload\nexit\n", encoding="utf-8")
    log = CACHE / f"generate{suffix}.log"
    # 仅给当前 JVM 指定本地解析表，避免首次启动等待在线插件索引。
    hosts = CACHE / "local_hosts"
    hosts.write_text("127.0.0.1 localhost\n::1 localhost\n", encoding="ascii")
    with log.open("wb") as out:
        subprocess.run(
            [java, f"-Duser.home={CACHE}", f"-Djdk.net.hosts.file={hosts}",
             "-jar", cube / "STM32CubeMX.exe", "-q", script],
            cwd=CACHE, stdout=out, stderr=subprocess.STDOUT, check=True, timeout=300,
        )
    src = work / "Core/Src"
    if not (src / "main.c").exists():
        raise RuntimeError(f"CubeMX 生成失败，见 {log}")
    check_pins(config, profile)
    if profile == "sensors":
        check_sensor_init(work / "Core")
    hook(src / "main.c", {"Includes": '#include "app.h"', "1": "app_early();",
                          "2": "app_start();", "3": "app_poll();"})
    hook(src / "stm32f4xx_it.c", {"Includes": '#include "app.h"',
                                  "TIM2_IRQn 0": "app_tick_begin();",
                                  "TIM2_IRQn 1": "app_tick_end();"})
    export_sources(work, profile)
    print(f"已更新 {MX / (profile or 'base')}，日志见 {log}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="准备第三方缓存")
    parser.add_argument("--host-only", action="store_true", help="配合 --fetch 从锁定版本恢复工程中的 Unity")
    parser.add_argument("--cube", type=Path, help="指定 CubeMX 安装目录，重新生成工程")
    variants = parser.add_mutually_exclusive_group()
    variants.add_argument("--encoders", dest="profile", action="store_const", const="encoders",
                          help="生成独立的双编码器诊断工程")
    variants.add_argument("--sensors", dest="profile", action="store_const", const="sensors",
                          help="生成双编码器、双 HX711 与双通道 ADC 诊断工程")
    parser.set_defaults(profile="")
    args = parser.parse_args()
    check_pins(IOC)
    if args.host_only and (not args.fetch or args.cube):
        parser.error("--host-only 仅与 --fetch 配合使用")
    if args.fetch:
        fetch(args.host_only)
    if args.cube:
        generate(args.cube, args.profile)
    if args.cube or not args.fetch:
        check_sources(args.profile)
