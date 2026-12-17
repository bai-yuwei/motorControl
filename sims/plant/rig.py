"""v0.18 rig kinematics in metres and radians. CAD parity checked by tests."""
import math
from functools import lru_cache

LIMITS = math.radians(-48.4), math.radians(46.6)
E5_FACTOR = 0.6535313462713177


def _path(theta):
    c,s = math.cos(theta),math.sin(theta)
    x,z = -.002*c+.076*s, .002*s+.076*c
    dx,dz = x-.0715,z-.05275
    r = .00655
    length = math.sqrt(dx*dx+dz*dz-r*r)
    phi = math.atan2(dz,dx)-math.atan2(length,r)
    tx,tz = .0715+r*math.cos(phi),.05275+r*math.sin(phi)
    wrap = (phi+math.pi/2) % math.tau
    return length+r*wrap, (tx*z-tz*x)/length


_L0 = _path(0)[0]


@lru_cache(maxsize=8)
def transmission(theta):
    """Tendon take-up and its signed derivative w.r.t. joint angle."""
    length,arm = _path(theta)
    return _L0-length,arm


def contact_arm(theta):
    """Horizontal offset of R5 centre, for vertical force at the paper."""
    d=math.pi/4-theta
    return .075*math.cos(d)-.0302*math.sin(d)
