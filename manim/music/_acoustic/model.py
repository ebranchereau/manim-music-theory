"""Parametric six-string guitars in centimetres. The soundboard is the XY plane."""

from __future__ import annotations

import mapbox_earcut as earcut
import numpy as np
from scipy.interpolate import CubicSpline

from manim.utils.color import ManimColor

from .. import palette

NUT = 32.4
SCALE = 64.8
HOLE = -17.9
IVORY = palette.PAPER
STEEL = palette.MUTED
EBONY = palette.BOARD
DARK = palette.STAGE


def wire(fret):
    return NUT - SCALE * (1 - 2 ** (-fret / 12))


def pitch(x):
    return 0.72 + (NUT - x) * 0.37 / SCALE


def string_y(string, x):
    return (string - 3.5) * pitch(x)


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-10)


def circle(n):
    a = np.arange(n) * (2 * np.pi / n)
    return np.column_stack((np.cos(a), np.sin(a)))


def contour(coords, samples=128):
    pts = np.array([*coords, coords[0]], float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1) ** 0.5)]
    return CubicSpline(t, pts, bc_type="periodic")(np.arange(samples) * t[-1] / samples)


class Mesh:
    """Indexed surfaces, with material and rigid joint IDs for the shaders."""

    def __init__(self):
        self.vertices = []
        self.indices = []
        self.count = 0
        self.joint = 0

    def add(self, xyz, normal, faces, color, kind=0):
        xyz = np.asarray(xyz).reshape(-1, 3)
        data = np.empty((len(xyz), 11), np.float32)
        data[:, :3] = xyz
        data[:, 3:6] = np.asarray(normal).reshape(-1, 3)
        data[:, 6:9] = ManimColor(color).to_rgb()
        data[:, 9:] = kind, self.joint
        self.vertices.append(data)
        self.indices.append(np.asarray(faces, dtype=np.int32).ravel() + self.count)
        self.count += len(xyz)

    def buffers(self):
        return np.concatenate(self.vertices), np.concatenate(self.indices)

    def sheet(self, xyz, normals, color, kind=0):
        rows, n = xyz.shape[:2]
        i = np.arange((rows - 1) * n)
        j = i + 1 - (i % n == n - 1) * n
        self.add(
            xyz, normals, np.column_stack([i, j, i + n, j, j + n, i + n]), color, kind
        )

    def cap(self, shape, z, color, kind=0, sign=1):
        p = np.asarray(shape, float)
        faces = earcut.triangulate_float64(p, np.array([len(p)], np.uint32))
        self.add(
            np.column_stack((p, np.full(len(p), z))), (0, 0, sign), faces, color, kind
        )

    def wall(self, shape, z0, z1, color, kind=0, sign=1):
        p = np.asarray(shape, float)
        tangent = np.roll(p, -1, axis=0) - np.roll(p, 1, axis=0)
        normal = unit(
            np.column_stack((tangent[:, 1], -tangent[:, 0], np.zeros(len(p))))
        )
        if np.sum((p - p.mean(0)) * normal[:, :2]) < 0:
            normal *= -1
        self.sheet(
            np.array([np.column_stack((p, np.full(len(p), z))) for z in (z0, z1)]),
            np.array([normal, normal]) * sign,
            color,
            kind,
        )

    def slab(self, shape, z0, z1, color, kind=0):
        self.wall(shape, z0, z1, color, kind)
        self.cap(shape, z1, color, kind)
        self.cap(shape, z0, color, kind, -1)

    def box(self, x, y, z, w, h, d, color, kind=0):
        self.slab(
            [
                (x + a * w / 2, y + b * h / 2)
                for a, b in ((1, 1), (-1, 1), (-1, -1), (1, -1))
            ],
            z - d / 2,
            z + d / 2,
            color,
            kind,
        )

    def rod(self, a, b, r, color, kind=0, *, end=None, n=16, caps=True):
        a, b = np.asarray(a, float), np.asarray(b, float)
        v = unit(b - a)
        if not v.any():
            return
        u = unit(np.cross(v, [0, 0, 1] if abs(v[2]) < 0.92 else [0, 1, 0]))
        radial = circle(n) @ np.array([u, np.cross(v, u)])
        s = r if end is None else end
        edges = np.array([a + r * radial, b + s * radial])
        normal = unit(radial + v * (r - s) / np.linalg.norm(b - a))
        self.sheet(edges, [normal, normal], color, kind)
        if caps:
            faces = np.array([[0, i, i + 1] for i in range(1, n - 1)])
            self.add(edges[0], -v, faces, color, kind)
            self.add(edges[1], v, faces, color, kind)

    def ball(self, center, radii, color, kind=0, *, n=24, rotation=None):
        angle = np.linspace(-np.pi / 2, np.pi / 2, n // 2 + 1)
        p = np.empty((len(angle), n, 3))
        p[:, :, :2] = circle(n) * np.cos(angle)[:, None, None]
        p[:, :, 2] = np.sin(angle)[:, None]
        normals = unit(p / radii)
        xyz = p * radii
        if rotation is not None:
            xyz = xyz @ rotation.T
            normals = normals @ rotation.T
        self.sheet(xyz + center, normals, color, kind)

    def disk(self, x, y, z, r, h, color, kind=0, n=28):
        self.rod((x, y, z), (x, y, z + h), r, color, kind, n=n)


def guitar(
    m,
    *,
    top,
    sides,
    fingerboard,
    binding,
    hardware,
    strings,
    pickguard,
    frets,
    electric=None,
):
    """Build the same scale length and playing surface for either body."""
    if electric is None:
        _acoustic_body(m, top, sides, binding, pickguard)
    else:
        from .electric import solid_body

        solid_body(m, electric, top, sides, binding, pickguard, hardware)
    end = _neck(m, frets, fingerboard, binding, sides, electric)
    inline = electric is not None and electric.headstock == "inline"
    if inline:
        from .electric import inline_head

        inline_head(m, sides, binding, electric.head_color)
    else:
        _head(
            m, sides, binding, fingerboard if electric is None else electric.head_color
        )
    _string_set(m, frets, end, hardware, strings, inline, electric is None)


def _acoustic_body(m, top, sides, binding, pickguard):
    # A continuous outline through the lower bout, waist and upper bout.
    half = [
        (-51.5, 0),
        (-50.7, 7),
        (-47.5, 14),
        (-42, 18.3),
        (-35, 19.5),
        (-29, 17.7),
        (-23.5, 13.85),
        (-20.4, 12.85),
        (-17.2, 13.52),
        (-12.2, 14.48),
        (-7.3, 12.3),
        (-4.2, 6.8),
        (-3.55, 0),
    ]
    shape = contour(half + [(x, -y) for x, y in half[-2:0:-1]], 240)
    center = np.array([-28, 0])

    def inset(s):
        return center + (shape - center) * s

    m.wall(shape, -10.65, 0, sides, 2)
    m.cap(shape, -10.65, sides, 2, -1)
    m.wall(shape * 1.0001, -10.66, -10.32, binding)
    m.wall(shape * 1.0001, -0.46, 0.01, binding)
    for i, (scale, c) in enumerate([(1, binding), (0.983, top)]):
        m.cap(inset(scale), i * 0.009, c, 1)
    m.wall(circle(120) * 4.96 + (HOLE, 0), -10.63, 0.04, sides, 0, -1)
    m.disk(HOLE, 0, -10.6, 5.1, 0.1, DARK, 0, 96)
    # A teardrop tortoiseshell guard wraps around the treble half of the rosette.
    if pickguard:
        guard = contour(
            [
                (-10.9, -4.2),
                (-12.8, -5.5),
                (-16.4, -7.0),
                (-20, -6.8),
                (-23.3, -4.7),
                (-25.1, -3.45),
                (-25.5, -7.7),
                (-23, -10.2),
                (-18.9, -10.4),
                (-13.9, -8.6),
                (-11.5, -6.5),
            ]
        )
        m.slab(guard, 0.055, 0.12, pickguard, 5)
    bridge = contour(
        [
            (-34.2, -7.6),
            (-32, -7.6),
            (-31.15, -7.35),
            (-30.8, -4),
            (-30.72, 0),
            (-30.8, 4),
            (-31.15, 7.35),
            (-32, 7.6),
            (-34.2, 7.6),
            (-34.8, 4),
            (-35.6, 0),
            (-34.8, -4),
        ]
    )
    m.slab(bridge, 0.06, 0.91, EBONY, 3)
    m.box(-32.4, 0, 1.091, 0.31, 7.06, 0.39, IVORY)


def _neck(m, frets, fingerboard, binding, sides, electric):
    # Neck and heel. The back is a rounded D section.
    a = np.linspace(0, np.pi, 33)
    sections = []
    normals = []
    sections_spec = [
        (-6, 9.9),
        (-3, 9.1),
        (-2.2, 5.9),
        (-1.1, 3.8),
        (1.6, 2.1),
        (8, 1.86),
        (31, 1.62),
        (33, 1.8),
    ]
    if electric is not None:
        sections_spec = [(-10.0, 2.55), (-7.0, 2.55), (-4.0, 2.05), *sections_spec[4:]]
    for x, depth in sections_spec:
        w = 3 * pitch(x)
        sections.append(
            np.column_stack(
                (np.full(len(a), x), w * np.cos(a), 0.3 - depth * np.sin(a))
            )
        )
        normals.append(np.column_stack((np.zeros(len(a)), np.cos(a), -np.sin(a))))
    m.sheet(np.array(sections), normals, sides, 2)
    end = wire(frets) - 0.58

    def board(k):
        return [
            (x, s * pitch(x) * k) for x, s in [(end, -1), (NUT, -1), (NUT, 1), (end, 1)]
        ]

    # Keep the playing surface visible as the rest of the guitar dissolves.
    m.joint = 5
    m.slab(board(3), 0.07, 0.91, binding)
    m.slab(board(2.94), 0.10, 0.96, fingerboard, 3)
    m.box(NUT + 0.21, 0, 1.0, 0.42, 4.35, 0.51, IVORY, 10)
    for f in range(1, frets + 1):
        x = wire(f)
        w = pitch(x) * 2.97
        m.rod((x, -w, 0.985), (x, w, 0.985), 0.064, STEEL, 4, n=10)
        if electric and electric.inlays is None:
            continue
        if f % 12 in (0, 3, 5, 7, 9):
            mid = (wire(f - 1) + x) / 2
            if electric and electric.inlays == "blocks":
                w = (wire(f - 1) - x) * 0.29
                for pos in (-1, 1) if f % 12 == 0 else (0,):
                    m.box(
                        mid,
                        pos * pitch(mid),
                        0.97,
                        w,
                        (1.46 if pos else 3.25) * pitch(mid),
                        0.016,
                        IVORY,
                        6,
                    )
                continue
            for y in [-pitch(mid), pitch(mid)] if f % 12 == 0 else [0]:
                m.disk(mid, y, 0.963, 0.205, 0.012, IVORY, 9)
    m.joint = 0
    return end


def _head(m, sides, binding, fingerboard):
    # Head, inlaid compass, six geared tuners and their string posts.
    rim = [
        (32.55, -2.16),
        (34.5, -2.59),
        (35.2, -3.75),
        (46.3, -4.03),
        (49, -4.38),
        (49.38, -2.75),
        (49.13, -1.7),
        (49.95, 0),
        (49.13, 1.7),
        (49.38, 2.75),
        (49, 4.38),
        (46.3, 4.03),
        (35.2, 3.75),
        (34.5, 2.59),
        (32.55, 2.16),
    ]
    m.slab(rim, -1.7, 0.58, sides, 2)
    m.cap(rim, 0.593, binding)
    m.cap((np.array(rim) - [41, 0]) * [0.982, 0.963] + [41, 0], 0.608, fingerboard, 3)
    for k in range(8):
        angle = k * np.pi / 4
        d = np.array([np.cos(angle), np.sin(angle)])
        length = 1.42 if k % 2 == 0 else 0.86
        normal = np.array([-d[1], d[0]])
        m.cap(
            [
                np.array([46.78, 0]) + r * d + w * normal
                for r, w in [(0.14, 0), (0.49, 0.18), (length, 0), (0.49, -0.18)]
            ],
            0.625,
            IVORY,
            6,
        )


def _string_set(m, frets, end, hardware, strings, inline, pins):
    for s in range(1, 7):
        if inline:
            tx = 35.1 + 2.76 * (6 - s)
            ty = 1.84 - 0.415 * (6 - s)
            button = ty + 2.71
        else:
            side = -1 if s <= 3 else 1
            tx = 36.4 + 3.68 * min(s - 1, 6 - s)
            ty = side * 2.52
            button = side * 5.25
        m.rod((tx, ty, -0.68), (tx, button, -0.68), 0.236, hardware, 4)
        m.ball((tx, button, -0.68), (1.04, 0.63, 0.45), hardware, 4)
        m.disk(tx, ty, 0.62, 0.7, 0.14, hardware, 4)
        m.disk(tx, ty, 0.76, 0.53, 0.19, hardware, 4, n=6)
        m.disk(tx, ty, 0.95, 0.32, 0.82, STEEL, 4)
        m.disk(tx, ty, 1.77, 0.27, 0.12, hardware, 4)
        y = string_y(s, -NUT)
        if pins:
            m.disk(-33.87, y, 0.91, 0.35, 0.08, IVORY)
            m.ball((-33.87, y, 1.02), (0.31, 0.31, 0.22), IVORY)
            m.disk(-33.87, y, 1.23, 0.14, 0.026, DARK)
        strand = [
            (-33.55, y, 1.02) if pins else (-34.45, y, 0.56),
            (-NUT, y, 1.32),
            (end, string_y(s, end), 1.27 + 0.05 * (NUT - end) / SCALE),
        ]
        for f in reversed(range(frets + 1)):
            x = wire(f)
            strand.append((x, string_y(s, x), 1.27 + 0.05 * (NUT - x) / SCALE))
        strand.append((tx, ty, 1.38))
        for p, q in zip(strand, strand[1:], strict=False):
            m.joint = 5 if end <= p[0] and q[0] <= NUT else 0
            m.rod(p, q, 0.044 + 0.006 * (s - 1), strings, 7, n=8)
        m.joint = 0
