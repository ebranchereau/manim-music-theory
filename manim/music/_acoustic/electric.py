"""Bevelled solid bodies and modular electric hardware in model centimetres."""

from __future__ import annotations

import numpy as np

from .model import DARK, STEEL, circle, contour, string_y, unit


def _outline(shape):
    # The upper and lower horns leave clearance for the fretting wrist.
    bass = [
        (-33, 15.8),
        (-25, 12.6),
        (-20, 11.9),
        (-10, 14.4),
        (-4, 14.55),
        (-1.5, 12.7),
        (-3.2, 10.95),
        (-8.1, 10.3),
        (-11.0, 7.6),
        (-10.5, 4.6),
        (-7, 2.4),
    ]
    if shape == "single":
        bass = [
            (-32, 16.3),
            (-24, 12.1),
            (-19, 12.0),
            (-14, 13.0),
            (-9.2, 11.4),
            (-6.3, 7.0),
            (-6.1, 2.55),
        ]
    return contour(
        [
            (-49, 0),
            (-48.4, 6.8),
            (-45.2, 12.5),
            (-40.3, 15.7),
            *bass,
            (-7.35, -2.5),
            (-11.5, -4.1),
            (-12.2, -7),
            (-10.2, -9.6),
            (-6.5, -10.65),
            (-5.4, -12.3),
            (-9.6, -14.1),
            (-15, -13.1),
            (-21.7, -11.2),
            (-27.3, -12.8),
            (-36, -16.15),
            (-43, -14.8),
            (-47.35, -9.1),
        ],
        256,
    )


def _plate(m, x, y, width, height, z, depth, color, kind=0, r=0.28, angle=0):
    """Rounded rectangle, rotated about its centre."""
    rim = circle(40)
    points = rim * r + np.sign(np.round(rim, 8)) * [width / 2 - r, height / 2 - r]
    c, s = np.cos(angle), np.sin(angle)
    m.slab(points @ np.array([[c, s], [-s, c]]) + [x, y], z, z + depth, color, kind)


def _pickup(m, x, kind, paint, poles, angle, base):
    # S is a single coil, H is a pair of bobbins on one plate.
    width = 1.56 if kind == "S" else 3.24
    _plate(m, x, 0, width + 0.44, 7.44, base, 0.43 - base, DARK, r=0.56, angle=angle)
    for dx in (0,) if kind == "S" else (-0.81, 0.81):
        _plate(m, x + dx, 0, 1.53, 6.85, 0.43, 0.38, paint, r=0.62, angle=angle)
        for s in range(1, 7):
            y = string_y(s, x)
            m.disk(x + dx - np.tan(angle) * y, y, 0.81, 0.19, 0.09, poles, 4, n=12)
    for y in (-3.82, 3.82):
        m.disk(x - np.tan(angle) * y, y, base, 0.145, 0.39 - base, poles, 4, n=12)


def solid_body(m, cfg, top, sides, binding, pickguard, hardware):
    shape = _outline(cfg.body)
    tangent = np.roll(shape, -1, axis=0) - np.roll(shape, 1, axis=0)
    inward = unit(np.column_stack((tangent[:, 1], -tangent[:, 0])))
    # Roll the lacquered rim from the side wall into the flat front.
    depth = cfg.thickness
    m.cap(shape, -depth, sides, 2, -1)
    m.wall(shape, -depth, -0.72, sides, 2)
    angles = np.linspace(0, np.pi / 2, 9)
    rings = []
    normals = []
    for a in angles:
        xy = shape + 0.72 * (1 - np.cos(a)) * inward
        rings.append(np.column_stack((xy, np.full(len(xy), 0.72 * (np.sin(a) - 1)))))
        normals.append(
            np.column_stack((-np.cos(a) * inward, np.full(len(xy), np.sin(a))))
        )
    m.sheet(np.array(rings), np.array(normals), top, 11)
    m.cap(rings[-1][:, :2], 0, binding, 11)
    m.cap(shape + 0.9 * inward, 0.009, top, 11)
    base = 0.22 if pickguard is not None else 0.01
    if pickguard is not None:
        plate = contour(
            [
                (-34.8, 4.4),
                (-28.5, 6.25),
                (-18, 6.8),
                (-10.6, 11.45) if cfg.body == "double" else (-11.6, 10.05),
                (-13, 7.4),
                (-12.3, 4.8),
                (-10.4, 2.6),
                (-10.8, -2.6),
                (-13.6, -5.7),
                (-14.35, -9.8),
                (-19.8, -9.25),
                (-28.1, -11.05),
                (-34.7, -12.35),
                (-37.45, -10.15),
                (-33.85, -6.1),
                (-31.25, -4.36),
                (-31.25, 4.06),
            ]
        )
        m.slab(plate, 0.02, 0.22, pickguard, 5)
        for x, y in [
            (-29, 5.4),
            (-15.2, 6.93),
            (-15.7, -8.8),
            (-34.8, -11.38),
            (-25, -9.32),
        ]:
            m.disk(x, y, 0.22, 0.115, 0.08, STEEL, 4, n=10)
    for i, (x, kind) in enumerate(zip(cfg.centers, cfg.pickups, strict=True)):
        _pickup(m, x, kind, cfg.pickup_color, hardware, cfg.angle if not i else 0, base)
    # Individual saddles and the string anchor block.
    _plate(m, -33.5, 0, 3.55, 7.2, 0.03, 0.35, hardware, 4)
    _plate(m, -33.42, 0, 3.1, 6.6, 0.38, 0.16, DARK)
    for s in range(1, 7):
        y = string_y(s, -32.4)
        m.box(-32.8, y, 0.84, 1.15, 0.88, 0.62, STEEL, 4)
        m.rod((-32.4, y - 0.4, 1.14), (-32.4, y + 0.4, 1.14), 0.12, hardware, 4, n=12)
        m.disk(-34.45, y, 0.54, 0.24, 0.055, hardware, 4, n=12)
        m.disk(-34.45, y, 0.6, 0.11, 0.015, DARK, n=10)
    if cfg.tremolo:
        a, b, c = (-34.4, -3.22, 0.42), (-32.9, -4.04, 1.65), (-23.6, -4.85, 2.1)
        m.rod(a, b, 0.19, hardware, 4)
        m.rod(b, c, 0.16, hardware, 4)
        m.rod(c, (-21.7, -4.97, 2.15), 0.275, cfg.pickup_color, end=0.39)
    for x, y in [(-29.3, -6.12), (-32.1, -8.2), (-35.0, -9.78)][: cfg.knobs]:
        m.disk(x, y, base, 1.15, 0.39 - base, DARK)
        m.disk(x, y, 0.39, 0.99, 0.83, hardware, 4)
        m.disk(x, y, 1.22, 0.76, 0.045, cfg.knob_color)
        m.rod((x, y + 0.32, 1.27), (x, y + 0.74, 1.27), 0.075, hardware, 4)
    if len(cfg.pickups) > 1:
        _plate(m, -23, -7.6, 4, 0.48, base, 0.04, DARK, r=0.21, angle=0.23)
        t = (cfg.selector / (len(cfg.pickups) - 1) - 0.5) * 3
        m.rod(
            (-23 + t, -7.6 + 0.23 * t, base + 0.04),
            (-22.8 + t, -7.4 + 0.23 * t, 1.23),
            0.19,
            STEEL,
            4,
            end=0.35,
        )
    # Recessed jack and strap pin.
    _plate(m, -42, -6, 5.1, 2.6, 0.02, 0.14, hardware, 4, r=1.22, angle=0.43)
    _plate(m, -42, -6, 4.46, 2.05, 0.16, 0.08, DARK, r=0.99, angle=0.43)
    m.disk(-41.1, -5.6, 0.25, 0.68, 0.12, STEEL, 4, n=6)
    m.disk(-41.1, -5.6, 0.37, 0.38, 0.05, DARK)
    m.rod((-48.85, 0, -depth / 2), (-49.82, 0, -depth / 2), 0.26, hardware, 4, end=0.54)


def inline_head(m, sides, binding, face):
    rim = contour(
        [
            (32.45, -2.15),
            (33.75, -1.92),
            (39.5, -1.45),
            (45.3, -2.08),
            (49.3, -3.22),
            (51.8, -2.5),
            (52.0, -0.12),
            (50.66, 0.94),
            (47.0, 1.22),
            (39, 2.38),
            (35.0, 3.12),
            (33.9, 2.91),
            (32.45, 2.15),
        ],
        104,
    )
    m.slab(rim, -1.71, 0.56, sides, 2)
    m.cap(rim, 0.575, binding)
    m.cap((rim - [42, 0]) * [0.982, 0.94] + [42, 0], 0.59, face, 3)
    for k in range(4):
        a = k * np.pi / 2
        v = np.array([np.cos(a), np.sin(a)])
        c = np.array([50.45, -1.33])
        normal = np.array([-v[1], v[0]])
        m.cap([c - 0.28 * normal, c + 0.28 * normal, c + v * 1.03], 0.615, STEEL, 6)
