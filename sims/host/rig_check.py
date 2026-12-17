"""Run from repository root: python -m sims.host.rig_check [--csv samples.csv]."""
import argparse
import csv
import math
from pathlib import Path

from sims.plant import PlantModel
from sims.plant.params import load_plant_params


def press():
    params = load_plant_params(Path(__file__).resolve().parents[1]/'params/params.json')
    params.enable_env_contact = True
    model = PlantModel(params)
    # Simulation only. Approach rapidly, then slow down for the last five degrees.
    for tick in range(1, 12001):
        out = model.step(.4 if model.theta_j < math.radians(40) else .17)
        if out.at_stop:
            raise RuntimeError("unexpected hard stop")
        yield tick, out
        if out.theta_j >= math.pi / 4:
            return
    raise RuntimeError("45 degrees not reached")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv',type=Path)
    args = parser.parse_args()
    data = list(press())
    measured = [(t,o) for t,o in data if o.e6_vertical is not None]
    trace = [(t,math.degrees(o.theta_j),o.input_tension,o.tension,
              o.contact_force,o.e5_vertical,o.e6_vertical) for t,o in data]
    if args.csv:
        with args.csv.open('w',newline='',encoding='utf8') as f:
            writer = csv.writer(f)
            writer.writerow(['ms','deg','Tin_N','Tout_N','Fc_N','E5_vertical_N','E6_tared_N'])
            writer.writerows(trace)
    print('Sim only: %d ms | %.3f deg | %d samples/channel | %d contact samples'
          % (len(data),trace[-1][1],len(measured),sum(o.e6_vertical>0 for _,o in measured)))
    print('Peak E5 vertical %.4f N | E6 tared %.4f N' %
          (max(o.e5_vertical for _,o in measured),max(o.e6_vertical for _,o in measured)))


if __name__ == '__main__':
    main()
