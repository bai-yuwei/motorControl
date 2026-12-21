"""离线按压演示，可用 --csv sims/results/press.csv 导出逐拍结果。"""
import argparse
import csv
import math
from collections.abc import Iterator
from pathlib import Path

from sims.plant import PlantModel, PlantOutput
from sims.plant.params import load_plant_params


def press() -> Iterator[tuple[int, PlantOutput]]:
    """逐拍返回仿真时刻（ms）和模型输出，达到 45° 后停止。"""
    params = load_plant_params(Path(__file__).resolve().parents[1] / "params/params.json")
    params.enable_env_contact = True
    model = PlantModel(params)
    # 仅供仿真。先快速接近，最后 5° 减速，禁止下发到电机。
    for tick in range(1, 12001):
        out = model.step(0.4 if model.theta_j < math.radians(40) else 0.17)
        if out.at_stop:
            raise RuntimeError("unexpected hard stop")
        yield tick, out
        if out.theta_j >= math.pi / 4:
            return
    raise RuntimeError("45 degrees not reached")


def main() -> None:
    """打印仿真摘要，按需创建输出目录并写入 CSV。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    data = list(press())
    measured = [o for _, o in data if o.e6_vertical is not None]
    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="", encoding="utf8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "ms", "deg", "Tin_N", "Tout_N", "Fc_N", "E5_vertical_N", "E6_tared_N"
            ])
            for t, o in data:
                writer.writerow([
                    t, math.degrees(o.theta_j), o.input_tension, o.tension,
                    o.contact_force, o.e5_vertical, o.e6_vertical,
                ])
    print('Sim only: %d ms | %.3f deg | %d samples/channel | %d contact samples'
          % (len(data), math.degrees(data[-1][1].theta_j), len(measured),
             sum(o.e6_vertical > 0 for o in measured)))
    print('Peak E5 vertical %.4f N | E6 tared %.4f N' %
          (max(o.e5_vertical for o in measured), max(o.e6_vertical for o in measured)))


if __name__ == '__main__':
    main()
