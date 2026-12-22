"""Camera choreography, time-of-day curves and render settings (96 BPM: every 5 s section = 8 beats)."""
import math
import bpy
import numpy as np
from mathutils import Vector
from scipy.interpolate import CubicSpline, PchipInterpolator

FPS, DUR = 24, 30.0
MZ = 4.35
# take: (start, end, [(t, position, look-at, lens mm)])
TAKES = {
    'A': (0.0, 10.4, [(-.6, (860, -372, 92), (0, 0, -42), 30), (0, (742, -322, 80), (0, 0, -40), 30), (1, (500, -204, 56), (0, 0, -30), 30), (2, (302, -108, 37), (0, 0, -17), 30),
                      (3, (158, -44, 21), (0, -1, -6), 29), (4, (66, -13, 9.0), (-4, -2, 1.6), 27), (5, (24.5, -4.1, 3.7), (-10, -2.2, 3.1), 24.5), (6, (13.4, -3.0, 2.75), (-13, -1.4, 3.1), 22.5),
                      (7.5, (8.6, -3.2, 2.35), (-13, .4, 3.0), 22), (9, (6.0, -3.9, 2.1), (-12, 2.4, 2.9), 22), (10.6, (4.3, -4.7, 1.95), (-11, 4.4, 2.8), 22)]),
    'B': (9.9, 15.4, [(9.8, (-2.6, -7.75, 1.34), (4.0, 3.2, 2.45), 24), (12.6, (-.9, -7.35, 1.44), (4.7, 3.7, 2.55), 24.5), (15.5, (1.0, -6.75, 1.56), (5.4, 4.2, 2.65), 25)]),
    'C': (14.9, 17.95, [(14.8, (-1.5, 21.9, MZ + 1.62), (-5.6, 15.0, MZ + .90), 21), (18.0, (-2.6, 21.8, MZ + 1.45), (-6.3, 14.5, MZ + .98), 21)]),
    'E': (17.45, 20.4, [(17.3, (3.4, 14.0, MZ + 1.30), (9.0, 18.9, MZ + .95), 25), (20.5, (4.7, 13.7, MZ + 1.18), (8.9, 18.5, MZ + .92), 25)]),
    'D': (19.9, 30.0, [(19.7, (-6.9, -18.0, .74), (-30, -19.6, .10), 22), (21.2, (-5.2, -18.1, .98), (-30, -18.6, .4), 22), (22.6, (-.6, -19.3, 2.35), (-28, -15.5, .9), 22.5), (23.8, (7.6, -22.9, 5.1), (-20, -9.5, 1.6), 23),
                       (25, (24, -31.5, 7.4), (-9, -4.5, 1.2), 24), (26, (64, -53, 6), (-2, -2, -5), 25), (27, (150, -104, -12), (0, 0, -36), 26), (28, (274, -181, -48), (0, 0, -84), 26), (29, (392, -256, -88), (0, 0, -124), 26), (30, (470, -306, -112), (0, 0, -142), 26), (30.6, (490, -319, -118), (0, 0, -146), 26)]),
}
FADES = [('A', 'B', 9.9, 10.4), ('B', 'C', 14.9, 15.4), ('C', 'E', 17.45, 17.95), ('E', 'D', 19.9, 20.4)]


def camera(take, t):
    K = TAKES[take][2]; T = [k[0] for k in K]
    f = (lambda Y: CubicSpline(T, Y, bc_type='natural')(t)) if len(K) > 2 else (lambda Y: np.array([np.interp(t, T, np.array(Y)[:, i]) for i in range(np.array(Y).shape[1])]))
    if take in 'AD':                                            # monotone interpolation avoids overshoot at large speed changes
        f = lambda Y: PchipInterpolator(T, Y)(t)
        d = lambda Y: np.mean([PchipInterpolator(T, Y)(np.clip(t + o, T[0], T[-1])) for o in np.linspace(-.42, .42, 15)], 0)
        return d([k[1] for k in K]), d([k[2] for k in K]), float(d([[k[3]] for k in K])[0])
    return f([k[1] for k in K]), f([k[2] for k in K]), float(f([[k[3]] for k in K])[0])


def setup(sc, W, H, spp):
    sc.render.engine = 'CYCLES'; c = sc.cycles; c.device = 'CPU'; r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
    c.samples = spp; c.use_adaptive_sampling = False
    c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; c.denoising_prefilter = 'FAST'
    c.max_bounces = 5; c.diffuse_bounces = 2; c.glossy_bounces = 2; c.transmission_bounces = 3; c.transparent_max_bounces = 12
    c.sample_clamp_indirect = 3.0; c.sample_clamp_direct = 0; c.caustics_reflective = False; c.caustics_refractive = False; c.blur_glossy = 0.6
    c.use_light_tree = True; r.use_persistent_data = True; r.film_transparent = False; r.use_motion_blur = False


_cache = {}


def ctrl(name, v):
    if not _cache:
        for t in [m.node_tree for m in bpy.data.materials if m.node_tree] + list(bpy.data.node_groups) + [bpy.context.scene.world.node_tree]:
            for n in t.nodes:
                if n.type == 'VALUE' and n.name.startswith('CTRL_'):
                    _cache.setdefault(n.name.split('.')[0], []).append(n)
    for n in _cache.get(name, []):
        n.outputs[0].default_value = v


def lerp(t, *k):
    for (a, x), (b, y) in zip(k, k[1:]):
        if t <= b:
            u = max(0, min(1, (t - a) / (b - a))); u = u * u * (3 - 2 * u); return x + (y - x) * u
    return k[-1][1]


def controls(sc, t):
    ctrl('CTRL_time', t); ctrl('CTRL_led', lerp(t, (0, 1.1), (10, .85), (20, .62), (25, .42), (30, .36)))
    ctrl('CTRL_sunset', lerp(t, (0, .30), (10, .25), (15, .12), (19.6, 0)))
    ctrl('CTRL_dusk', lerp(t, (0, 0), (10, .015), (15, .045), (20, .066), (25, .044), (30, .024)))
    ctrl('CTRL_lit', lerp(t, (0, .12), (15, .26), (25, .36), (30, .40))); ctrl('CTRL_window', lerp(t, (0, .70), (15, .60), (25, .42), (30, .30)))
    ctrl('CTRL_hlit', lerp(t, (0, .18), (25, .34))); ctrl('CTRL_hwindow', lerp(t, (0, .60), (25, .40), (30, .40)))
    ctrl('CTRL_street', lerp(t, (0, .04), (15, .08), (25, .13), (30, .12))); ctrl('CTRL_neck', lerp(t, (0, .9), (20, .6), (30, .5))); ctrl('CTRL_pool', lerp(t, (0, .22), (20, .34), (30, .30)))
    ctrl('CTRL_haze', lerp(t, (0, 1 / 5200), (15, 1 / 6500), (25, 1 / 8500)))


def exposure(t):
    """Stops applied in the grade."""
    return 2 ** lerp(t, (0, .55), (4.6, .55), (6.2, .95), (15, 1.15), (20, 1.25), (24, 1.5), (30, 2.0))


def place(sc, p, q, lens):
    c = sc.camera; c.data.sensor_width = 36; c.data.lens = lens; c.data.clip_start = .05; c.data.clip_end = 90000
    p, q = Vector([float(v) for v in p]), Vector([float(v) for v in q]); c.location = p; c.rotation_euler = (q - p).to_track_quat('-Z', 'Y').to_euler()
    for a, v in zip('xyz', p):
        ctrl('CTRL_cam' + a, v)


def apply(sc, take, t):
    controls(sc, t); place(sc, *camera(take, t))
