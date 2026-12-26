"""Seated player with an independently posed fretting arm."""

import numpy as np
from scipy.interpolate import CubicHermiteSpline
from scipy.spatial.transform import Rotation

from .model import circle, unit


def _primitives(m):
    def oval(center, radii, color, angle=0, n=24):
        m.ball(
            center,
            radii,
            color,
            8,
            n=n,
            rotation=Rotation.from_euler("z", angle).as_matrix(),
        )

    def limb(points, radii, color):
        for i, (p, r) in enumerate(zip(points, radii, strict=True)):
            oval(p, (r, r, r), color, n=16)
            if i:
                m.rod(points[i - 1], p, radii[i - 1], color, 8, end=r)

    return oval, limb


def musician(m, *, skin, hair, shirt, trousers):
    oval, limb = _primitives(m)
    m.joint = 1
    cuff = "#224955"
    for x in (-30, 2):
        limb([(x, -14, -21), (x, -32, -6), (x, -65, -3)], [8, 9, 7], trousers)
    oval((-14, 6, -23), (22, 28, 12), shirt, n=44)
    oval((-14, 20, -22), (20, 9, 10), shirt)
    oval((-12, 26, -19), (9, 3.8, 8), cuff)
    limb([(-12, 26, -18), (-12, 34, -18)], [5.3, 5], skin)
    limb([(-29, 19, -22), (-38, 23, -12), (-42, 18, 3)], [8, 6, 4.6], shirt)
    # Right elbow is the pivot of the strumming arm.
    m.joint = 2
    limb([(-42, 18, 3), (-38, 15, 4)], [5.36, 5.05], cuff)
    limb([(-39, 15.8, 4), (-24, 4, 4)], [4.31, 2.65], skin)
    oval((-21, 2.6, 4), (5.4, 3.5, 2.4), skin, -0.61)
    for i in range(4):
        x = -17.4 - i * 1.38
        y = 2.1 - 0.73 * i
        limb(
            [(x, y, 4.2), (x + 0.7, y - 1.6, 3.85), (x, y - 2.2, 3)],
            [0.98, 0.87, 0.74],
            skin,
        )
    m.slab([(-19, 1.85), (-16.4, 2.1), (-18, 0)], 1.49, 1.8, "#F7D780")
    limb([(-21, 4.4, 4.9), (-18.3, 3.6, 4.5), (-17, 2, 3)], [1.37, 1.25, 1.03], skin)
    m.joint = 3
    oval((-12, 40, -17), (11.5, 12, 10.7), skin, n=48)
    for s in (-1, 1):
        oval((-12 + s * 11.1, 39, -17), (2, 2.65, 1.55), skin)
        oval((-12 + s * 11.2, 39, -15.8), (1.05, 1.54, 0.48), "#AA5850")
    oval((-12, 44, -19), (12.3, 11.3, 11.7), hair, n=40)
    for x, y, z, w, h, angle in [
        (-21, 46, -12, 2.6, 6, -0.36),
        (-5, 48, -10, 5.9, 3.5, -0.69),
        (-14, 50, -10, 8.7, 4.6, 0.24),
        (-19, 48, -11, 5.4, 3.2, 0.39),
        (-9, 53, -15, 6.6, 3.1, -0.28),
    ]:
        oval((x, y, z), (w, h, 4.3), hair, angle)
    oval((-11, 38, -6.45), (1.32, 1.22, 1.46), skin)
    t = np.linspace(-1, 1, 10)
    limb(
        [(-11 + 2.35 * x, 35 + 0.75 * x * x, -7.3) for x in t],
        [0.2] * len(t),
        "#672F2F",
    )
    for x in (-15, -7.1):
        z = -6.66 if x == -15 else -7.3
        m.joint = 3
        oval((x, 43.2, z - 0.38), (1.83, 0.41, 0.42), hair, 0.11 if x == -15 else -0.11)
        m.joint = 4
        oval((x, 40, z), (0.88, 1.46, 0.65), "#231C20")
        oval((x + 0.22, 40.5, z + 0.56), (0.23, 0.27, 0.15), "#F6EEDD")


def _finger(m, points, radii, skin):
    """Sweep a tapered surface around the flexed joints, with a round fingertip."""
    # Limit tangents at the final joint so a long reach cannot carry the
    # fingertip beyond the string or below the playing surface.
    segments = unit(np.diff(points, axis=0))
    slopes = np.vstack(
        (segments[0], unit(segments[:-1] + segments[1:]), [0.0, 0.0, -1.0])
    )
    spline = CubicHermiteSpline(
        np.arange(len(points)),
        np.column_stack((points, radii)),
        np.column_stack((slopes, np.gradient(radii))),
    )
    t = np.linspace(0, len(points) - 1, 33)
    path = spline(t)
    tangent = unit(spline(t, 1)[:, :3])
    side = unit(np.cross(tangent, [1.0, 0.0, 0.0]))
    frame = np.stack((side, np.cross(tangent, side)), axis=1)
    radial = circle(20) @ frame
    surface = path[:, None, :3] + path[:, None, 3:] * radial
    normal = unit(
        radial
        - tangent[:, None, :]
        * spline(t, 1)[:, None, 3:]
        / np.maximum(0.01, np.linalg.norm(spline(t, 1)[:, :3], axis=1)[:, None, None])
    )
    m.sheet(surface, normal, skin, 8)
    m.ball(points[-1], (radii[-1],) * 3, skin, 8, n=20)


def fretting_arm(m, grip, *, shirt, skin, radius, finger_colors):
    """Bend the arm with the wrist and curl each finger over the strings."""
    oval, limb = _primitives(m)
    m.joint = 6
    x = grip.palm
    elbow = (0.52 * x - 4, -10, -15)
    sleeve = (0.62 * x - 3, -9.6, -11.8)
    limb([(1, 17, -22), elbow], [7, 5.2], shirt)
    limb([elbow, sleeve], [5.3, 5.0], "#224955")
    # Approach from below the neck so the arm clears the heel.
    limb([sleeve, (x - 3, -7, -3.6), (x, -5, -1.7)], [4.4, 2.7, 2.65], skin)
    oval((x, -4.3, -1.1), (4.5, 2.5, 2.05), skin)
    thumb, *fingers = grip.pads
    limb(
        [
            (x + 1.6, -4, -1.65),
            (thumb.x, 1.1, -2.3),
            (thumb.x, 3.2, -1.1),
            (thumb.x, thumb.y, thumb.z),
        ],
        [1.45, 1.05, 0.82, radius],
        skin,
    )
    for i, pad in enumerate(fingers, 1):
        base = x + (2.5 - i) * 1.84
        # The proximal knuckle clears the underside of the neck. The
        # distal pad approaches along Z and extends down a partial barre.
        press = pad.pressure
        bend = pad.heel - 0.55 * press + 0.52 * (1 - press)
        mid = pad.z + 1.12
        barre = min(1.0, (pad.y - pad.heel) / 0.72)
        knuckle = pad.x + 0.62 * (base - pad.x) * (1 - 0.9 * barre)
        joints = [
            (base, -5.1, -0.5),
            (base, -5.0, 1.4),
            (knuckle, -4.35, 3.55 + 0.45 * (1 - press)),
            (pad.x, bend, mid),
            (pad.x, pad.heel, pad.z),
        ]
        _finger(m, joints, [0.88, 0.84, 0.74, 0.59, radius], skin)
        if pad.y > pad.heel + 0.001:
            limb(
                [(pad.x, pad.heel, pad.z), (pad.x, pad.y, pad.z)],
                [radius, radius],
                skin,
            )
        if i in finger_colors and press > 0.001:
            # A straight barre displays the marker at the far end of the finger.
            if barre < 1:
                oval(
                    (pad.x, bend, mid + 0.62),
                    (0.34 * press * (1 - barre), 0.37 * press * (1 - barre), 0.19),
                    finger_colors[i],
                    n=16,
                )
            if barre > 0:
                oval(
                    (pad.x, pad.y, pad.z + radius - 0.04),
                    (0.32 * press * barre, 0.32 * press * barre, 0.13),
                    finger_colors[i],
                    n=16,
                )
