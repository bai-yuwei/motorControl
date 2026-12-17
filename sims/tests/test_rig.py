import math
import pytest
from sims.plant import PlantModel, PlantParams
from sims.plant.rig import transmission, E5_FACTOR, contact_arm, LIMITS
from sims.host.rig_check import press


def test_cad_parity():
    pytest.importorskip('manifold3d')
    from structure import gen_print_parts as cad
    _,a,b = cad.inlet_path()
    assert E5_FACTOR == pytest.approx(math.sin(a)-math.sin(b))
    for ang in range(-45,46):
        takeup,arm = transmission(math.radians(ang))
        length,r = cad.rope_geom(ang)[:2]
        assert takeup*1000 == pytest.approx(cad.rope_geom(0)[0]-length)
        assert arm*1000 == pytest.approx(r)
    d = math.pi/4-PlantParams().theta_contact
    z = cad.AXIS_HEIGHT-cad.TIP_R+cad.TIP_X*math.sin(d)+(cad.TIP_Z+cad.TIP_R-cad.AXIS_HEIGHT)*math.cos(d)
    assert z == pytest.approx(cad.PAPER_Z)
    assert contact_arm(math.pi/4)*1000 == pytest.approx(cad.TIP_X)


def test_virtual_work():
    for deg in range(-45,46):
        t = math.radians(deg)
        slope=(transmission(t+1e-6)[0]-transmission(t-1e-6)[0])/2e-6
        assert transmission(t)[1] == pytest.approx(slope)


@pytest.mark.parametrize('rate',[10,80])
def test_samples(rate):
    model=PlantModel(PlantParams(hx_rate=rate))
    samples=[model.step(.3) for _ in range(1000)]
    assert sum(s.e5_vertical is not None for s in samples)==rate
    for s in samples:
        assert s.input_tension>=0
        if s.e5_vertical is not None:
            assert s.e5_vertical==pytest.approx(E5_FACTOR*s.input_tension)
            assert s.e6_vertical==0


def test_unilateral_and_stop():
    model=PlantModel(PlantParams(enable_env_contact=True))
    model.theta_j=.77
    model.w_j=-5
    assert model.step(0).contact_force==0
    model.theta_j=LIMITS[1]
    model.w_j=5
    assert model.step(0).at_stop


def test_press():
    trace=list(press())
    assert any(o.e6_vertical is not None and o.e6_vertical>0 for _,o in trace)
    assert math.pi/4<=trace[-1][1].theta_j<math.radians(45.1)
