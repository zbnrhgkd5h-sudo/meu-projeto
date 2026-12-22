"""Sky, atmosphere, city and the tower itself. Units: metres. z=0 is the penthouse floor, 340 m above ground."""
import math, os
import bpy
import numpy as np
from lib import *

GH = 340.0                       # penthouse floor height above the ground
SUN_AZ = 168.0                   # world azimuth of the sunset (degrees, 180 = due west / -X)
HDR = {'sunset': ('qwantani_sunset_puresky', 0.5999), 'dusk': ('syferfontein_0d_clear_puresky', 0.5972)}
HAZE_GAIN = 0.62
COAST = (math.cos(math.radians(158)), math.sin(math.radians(158)), 2050.0)


def coast_dist(x, y):
    """Signed distance past the shoreline (>0 is sea)."""
    s = -x * COAST[1] + y * COAST[0]
    return x * COAST[0] + y * COAST[1] - (COAST[2] + 170 * np.sin(s / 610.0) + 60 * np.sin(s / 170.0 + 1.3))


def sky_vector(n, vec, key):
    mp = n.new('ShaderNodeMapping'); mp.vector_type = 'POINT'
    mp.inputs['Rotation'].default_value = (0, 0, -(HDR[key][1] - 0.5) * TAU - math.radians(SUN_AZ))
    n.links.new(vec, mp.inputs[0]); return mp.outputs[0]


def env(n, vec, key, path):
    e = n.new('ShaderNodeTexEnvironment'); e.image = bpy.data.images.load(path, check_existing=True)
    n.links.new(sky_vector(n, vec, key), e.inputs[0]); return e.outputs[0]


def saturate(im, k):
    m = im.max(2, keepdims=True); return np.maximum(m - (m - im) * k, 0)


def baked_skies():
    """Grade each captured sky once, derive its azimuth-only horizon haze, and melt the two together near the horizon."""
    import cv2
    tint = {'sunset': ((1.04, .94, .88), 1.25, (1.0, .93, .92), .86), 'dusk': ((.84, .95, 1.18), 1.2, (.46, .41, .62), 1.0)}; out = {}
    for k, (f, _) in HDR.items():
        ps, ph = (os.path.join(ASSETS, 'hdri', f'{n}_{k}.hdr') for n in ('sky', 'haze')); out[k] = (ps, ph)
        if os.path.exists(ps) and os.path.exists(ph):
            continue
        im = cv2.imread(os.path.join(ASSETS, 'hdri', f + '.hdr'), -1)[..., ::-1].astype(np.float32); H, W = im.shape[:2]; tc, ts, hc, hs = tint[k]
        row = np.minimum(im, 14)[int(H * (0.5 - 5 / 180)):int(H * (0.5 - 0.6 / 180))].mean(0)[None]
        row = cv2.resize(row, (512, 1), interpolation=cv2.INTER_AREA); row = cv2.GaussianBlur(np.hstack([row] * 3), (0, 0), 5, borderType=cv2.BORDER_REPLICATE)[:, 512:1024]
        hz = saturate(row, hs) * np.array(hc, np.float32) * HAZE_GAIN; cv2.imwrite(ph, np.repeat(hz, 256, 0)[..., ::-1])
        el = np.sin(np.pi * (0.5 - (np.arange(H) + .5) / H)); w = np.exp(-26 * np.maximum(el, 0))[:, None, None].astype(np.float32)
        sky = saturate(im, ts) * np.array(tc, np.float32); cv2.imwrite(ps, (sky * (1 - w) + cv2.resize(hz, (W, 1), interpolation=cv2.INTER_LINEAR) * w)[..., ::-1])
    return out


def build_sky():
    w = bpy.data.worlds.new('Sky'); bpy.context.scene.world = w; w.use_nodes = True
    n = NT(w.node_tree); n.nodes.clear(); S = baked_skies(); d = n.new('ShaderNodeTexCoord').outputs['Generated']
    s = n.vec('ADD', *(n.vec('SCALE', env(n, d, k, S[k][0]), scale=n.value('CTRL_' + k, v)) for k, v in (('sunset', 1.0), ('dusk', 0.0))))
    bg = n.new('ShaderNodeBackground'); n.links.new(s, bg.inputs[0]); n.links.new(bg.outputs[0], n.new('ShaderNodeOutputWorld').inputs[0])
    w.cycles.sampling_method = 'MANUAL'; w.cycles.sample_map_resolution = 1024


def haze_group():
    if 'Haze' in bpy.data.node_groups:
        return bpy.data.node_groups['Haze']
    g = bpy.data.node_groups.new('Haze', 'ShaderNodeTree')
    g.interface.new_socket('Shader', in_out='INPUT', socket_type='NodeSocketShader')
    g.interface.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader')
    n = NT(g); gi = n.new('NodeGroupInput'); go = n.new('NodeGroupOutput'); S = baked_skies()
    cam = n.new('ShaderNodeCombineXYZ')
    for i, a in enumerate('xyz'):
        n.links.new(n.value('CTRL_cam' + a, 0.0), cam.inputs[i])
    P = n.new('ShaderNodeNewGeometry').outputs['Position']
    v = n.vec('SUBTRACT', P, cam.outputs[0]); dist = n.vec('LENGTH', v, out=1); dr = n.vec('NORMALIZE', v)
    flat = n.vec('NORMALIZE', n.vec('ADD', n.vec('MULTIPLY', dr, (1, 1, 0)), (0, 0, 0.02)))
    col = n.vec('ADD', *(n.vec('SCALE', env(n, flat, k, S[k][1]), scale=n.value('CTRL_' + k, v)) for k, v in (('sunset', 1.0), ('dusk', 0.0))))
    # density falls with altitude: 1-exp(-d/L) weighted by mean height of the ray
    z = n.new('ShaderNodeSeparateXYZ'); n.links.new(P, z.inputs[0])
    hf = n.math('EXPONENT', n.math('MULTIPLY', n.math('ADD', z.outputs[2], GH), -1 / 420.0))
    dens = n.math('MULTIPLY', n.math('ADD', 0.35, n.math('MULTIPLY', hf, 0.65)), n.value('CTRL_haze', 1 / 3800.0))
    f = n.math('SUBTRACT', 1.0, n.math('EXPONENT', n.math('MULTIPLY', n.math('MULTIPLY', dist, dens), -1.0)), clamp=True)
    n.links.new(n.mixs(f, gi.outputs[0], n.emission(col, 1.0)), go.inputs[0])
    return g


def hazed(n, shader, surf):
    g = n.new('ShaderNodeGroup'); g.node_tree = haze_group(); n.links.new(shader, g.inputs[0]); n.links.new(g.outputs[0], surf)


def facade_material(name, hero=False):
    """Procedural curtain wall: mullions, spandrels, per-pane reflection wobble and individually lit rooms."""
    m, n, surf = material(name); m.cycles.emission_sampling = 'NONE'
    uv = n.new('ShaderNodeSeparateXYZ'); n.links.new(n.new('ShaderNodeUVMap', uv_map='UVMap').outputs[0], uv.inputs[0])
    sd = n.new('ShaderNodeSeparateXYZ'); n.links.new(n.new('ShaderNodeUVMap', uv_map='Seed').outputs[0], sd.inputs[0])
    seed, kind = sd.outputs[0], sd.outputs[1]
    def rnd(k):
        w = n.new('ShaderNodeTexWhiteNoise', noise_dimensions='2D'); c = n.new('ShaderNodeCombineXYZ')
        n.links.new(seed, c.inputs[0]); c.inputs[1].default_value = k * 7.31; n.links.new(c.outputs[0], w.inputs[0]); return w.outputs['Value']
    r1, r2, r3 = rnd(1), rnd(2), rnd(3)
    bay = 1.55 if hero else n.math('ADD', 1.8, n.math('MULTIPLY', r1, 2.4)); flo = 4.0 if hero else n.math('ADD', 3.4, n.math('MULTIPLY', r2, 0.8))
    u, v = n.math('DIVIDE', uv.outputs[0], bay), n.math('DIVIDE', uv.outputs[1], flo)
    cu, cv = n.math('FLOOR', u), n.math('FLOOR', v); fu, fv = n.math('FRACT', u), n.math('FRACT', v)
    mw = 0.05 if hero else n.math('ADD', 0.06, n.math('MULTIPLY', kind, 0.34)); sw = 0.2 if hero else n.math('ADD', 0.16, n.math('MULTIPLY', kind, 0.3))
    frame = n.math('MAXIMUM', n.math('LESS_THAN', fu, mw), n.math('LESS_THAN', fv, sw))
    cell = n.new('ShaderNodeCombineXYZ'); n.links.new(cu, cell.inputs[0]); n.links.new(cv, cell.inputs[1]); n.links.new(seed, cell.inputs[2])
    wn = n.new('ShaderNodeTexWhiteNoise', noise_dimensions='3D'); n.links.new(cell.outputs[0], wn.inputs[0])
    wc = n.new('ShaderNodeSeparateColor'); n.links.new(wn.outputs['Color'], wc.inputs[0])
    room = n.new('ShaderNodeCombineXYZ'); n.links.new(n.math('FLOOR', n.math('DIVIDE', u, 4.0 if hero else 3.0)), room.inputs[0]); n.links.new(cv, room.inputs[1]); n.links.new(seed, room.inputs[2])
    rn = n.new('ShaderNodeTexWhiteNoise', noise_dimensions='3D'); n.links.new(room.outputs[0], rn.inputs[0])
    rc = n.new('ShaderNodeSeparateColor'); n.links.new(rn.outputs['Color'], rc.inputs[0])
    lit = n.math('LESS_THAN', n.math('ADD', n.math('MULTIPLY', rc.outputs[0], 0.8), n.math('MULTIPLY', wc.outputs[0], 0.2)), n.value('CTRL_hlit' if hero else 'CTRL_lit', 0.2))
    warm = n.mix(rc.outputs[2], (1.0, 0.50, 0.19), (1.0, 0.74, 0.47))
    warm = n.mix(n.math('GREATER_THAN', wc.outputs[2], 2.0) if hero else n.math('GREATER_THAN', rc.outputs[2], 0.92), warm, (0.55, 0.74, 1.0))
    grad = n.math('ADD', 0.18, n.math('MULTIPLY', n.math('POWER', fv, 2.2), 1.5))
    power = n.math('MULTIPLY', n.math('MULTIPLY', lit, n.math('ADD', 0.07, n.math('MULTIPLY', n.math('POWER', rc.outputs[1], 3.5), n.math('ADD', .55, n.math('MULTIPLY', wc.outputs[1], .45))))), n.math('MULTIPLY', grad, n.value('CTRL_hwindow' if hero else 'CTRL_window', 2.0)))
    power = n.math('MULTIPLY', power, n.math('SUBTRACT', 1.0, frame))
    g = n.new('ShaderNodeNewGeometry')
    nrm = n.vec('NORMALIZE', n.vec('ADD', g.outputs['Normal'], n.vec('SCALE', n.vec('SUBTRACT', wn.outputs['Color'], (0.5, 0.5, 0.5)), scale=0.012 if hero else 0.022)))
    tint = (0.030, 0.036, 0.042) if hero else n.mix(r3, (0.02, 0.035, 0.05), (0.05, 0.055, 0.05))
    gl = n.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = 0.03; n.links.new(nrm, gl.inputs['Normal']); gl.inputs[0].default_value = (0.92, 0.95, 1, 1)
    df = n.new('ShaderNodeBsdfDiffuse'); n.set(df.inputs[0], tint)
    fres = n.math('ADD', 0.24 if hero else n.math('ADD', 0.12, n.math('MULTIPLY', r2, 0.25)), n.math('MULTIPLY', facing(n, nrm), 0.75), clamp=True)
    pane = n.mixs(fres, df.outputs[0], gl.outputs[0])
    skin = (0.42, 0.41, 0.40) if hero else n.mix(r2, n.mix(r1, (0.70, 0.62, 0.52), (0.30, 0.31, 0.33)), n.mix(r3, (0.78, 0.76, 0.73), (0.42, 0.33, 0.25)))
    fr = n.bsdf(Base_Color=skin, Roughness=0.38 if hero else 0.6, Metallic=1.0 if hero else 0.0)
    wall = n.mixs(frame, pane, fr)
    add = n.new('ShaderNodeAddShader'); n.links.new(wall, add.inputs[0]); n.links.new(n.emission(warm, power), add.inputs[1])
    roofn = n.new('ShaderNodeTexNoise'); roofn.inputs['Scale'].default_value = 0.08; n.links.new(g.outputs['Position'], roofn.inputs['Vector'])
    roof = n.bsdf(Base_Color=n.mix(roofn.outputs[0], (0.16, 0.155, 0.15), (0.50, 0.46, 0.41)), Roughness=0.85)
    nz = n.new('ShaderNodeSeparateXYZ'); n.links.new(g.outputs['Normal'], nz.inputs[0])
    full = n.mixs(n.math('GREATER_THAN', nz.outputs[2], 0.7), add.outputs[0], roof)
    hazed(n, full, surf)
    return m


class Prisms:
    """Accumulates thousands of building volumes into one mesh with metre-scale facade UVs."""
    def __init__(self):
        self.V, self.F, self.U, self.S = [], [], [], []

    def add(self, rings, seed, kind, cap=True, z_uv0=None):
        n = len(rings[0]); b = len(self.V)
        for r in rings:
            self.V += [tuple(p) for p in r]
        P = np.asarray(rings[0])[:, :2]; per = np.r_[0, np.cumsum(np.linalg.norm(np.roll(P, -1, 0) - P, axis=1))]
        z0 = rings[0][0][2] if z_uv0 is None else z_uv0
        for i in range(len(rings) - 1):
            va, vb = rings[i][0][2] - z0, rings[i + 1][0][2] - z0
            for j in range(n):
                k = (j + 1) % n
                self.F.append((b + i * n + j, b + i * n + k, b + (i + 1) * n + k, b + (i + 1) * n + j))
                self.U += [(per[j], va), (per[j + 1], va), (per[j + 1], vb), (per[j], vb)]; self.S += [(seed, kind)] * 4
        if cap:
            self.F.append(tuple(range(b + (len(rings) - 1) * n, b + len(rings) * n))); self.U += [(0, 0)] * n; self.S += [(seed, kind)] * n

    def prism(self, poly, z0, z1, seed, kind, z_uv0=None):
        self.add([[(x, y, z0) for x, y in poly], [(x, y, z1) for x, y in poly]], seed, kind, z_uv0=z_uv0)

    def build(self, name, mat, smooth=False):
        return mesh_obj(name, self.V, self.F, mat, smooth, self.U, self.S)


def rect(cx, cy, w, d, a):
    c, s = math.cos(a), math.sin(a)
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]


def ellipse(cx, cy, a, b, rot, n=28):
    t = np.linspace(0, TAU, n, endpoint=False); c, s = math.cos(rot), math.sin(rot)
    return [(cx + a * math.cos(k) * c - b * math.sin(k) * s, cy + a * math.cos(k) * s + b * math.sin(k) * c) for k in t]


GRID_ROT = math.radians(COAST and 158 - 90)
PITCH = 88.0
HIGHWAYS = [
    [(-430, -4600), (-410, -2600), (-360, -1200), (-330, -400), (-345, 300), (-420, 1100), (-640, 2100), (-900, 3600)],
    [(4200, -1500), (2400, -900), (1200, -560), (500, -470), (-150, -520), (-900, -820), (-1700, -1500), (-2500, -2600)],
]


def spline(P, step=12.0):
    P = np.array(P, float); t = np.arange(len(P)); u = np.linspace(0, len(P) - 1, 60 * len(P))
    from scipy.interpolate import CubicSpline
    Q = CubicSpline(t, P)(u); L = np.linalg.norm(np.diff(Q, axis=0), axis=1).sum()
    return resample(Q, int(L / step))


def build_city():
    rng = np.random.default_rng(20352035); C = Prisms(); g = -GH
    c, s = math.cos(GRID_ROT), math.sin(GRID_ROT)
    roads = [spline(h) for h in HIGHWAYS]
    clusters = [(-1250, -260, 520, 190), (-760, 560, 420, 150), (-520, -900, 460, 170), (-1250, -1900, 700, 180), (-900, 2500, 620, 230),
                (-1500, 1500, 420, 120), (900, -950, 420, 110), (1700, 600, 600, 90), (700, 1500, 500, 110), (2600, -1500, 700, 100)]
    count = 0
    for i in range(-48, 49):
        for j in range(-48, 49):
            x0, y0 = i * PITCH, j * PITCH; bx, by = x0 * c - y0 * s, x0 * s + y0 * c
            r = math.hypot(bx, by)
            if r > 4300 or r < 130 or coast_dist(bx, by) > -45:
                continue
            if min(np.hypot(R[:, 0] - bx, R[:, 1] - by).min() for R in roads) < 62:
                continue
            if math.hypot(bx + 1190, by - 215) < 230 or math.hypot(bx + 930, by - 40) < 170:       # spire plaza and lagoon
                continue
            boost = sum(h * math.exp(-((bx - X) ** 2 + (by - Y) ** 2) / (2 * R * R)) for X, Y, R, h in clusters)
            if rng.random() < (0.22 if boost > 25 else 0.34):
                if rng.random() < 0.5:
                    continue
            split = 1 if boost > 45 or rng.random() < 0.35 else 2
            for q in range(split * split):
                w = PITCH - 24
                ox = (q % split - (split - 1) / 2) * w / split; oy = (q // split - (split - 1) / 2) * w / split
                X, Y = bx + ox * c - oy * s, by + ox * s + oy * c
                h = 9 + rng.gamma(2.0, 7.5) + boost * rng.uniform(0.25, 1.35) * (1 if split == 1 else 0.45)
                if rng.random() < 0.05 and boost > 40:
                    h *= 1.45
                h = min(h, 355); lim = 90 + 0.40 * r
                h = min(h, lim * rng.uniform(0.75, 1.0)) if r < 620 else h
                al = (X * 580 - Y * 400) / 704.6; ac = abs(X * 400 + Y * 580) / 704.6
                if -40 < al < 760 and ac < 75 + .16 * max(al, 0):
                    h = min(h, rng.uniform(26, 78))
                seed, kind = rng.random(), rng.random() ** 1.5; sz = w / split * rng.uniform(0.62, 0.95); rot = GRID_ROT + rng.choice([0, 0, 0, 0.12, -0.2])
                building(C, rng, X, Y, sz, h, rot, g, seed, kind); count += 1
    spire(C, g)
    C.build('City', facade_material('Facade'))
    ground(roads)
    return count


def building(C, rng, X, Y, sz, h, rot, g, seed, kind):
    k = rng.random(); d = sz * rng.uniform(0.6, 1.0)
    def boxes(w, dd, z):                                     # rooftop plant
        for _ in range(rng.integers(1, 4)):
            a, b = rng.uniform(-.28, .28, 2); C.prism(rect(X + a * w, Y + b * dd, w * rng.uniform(.12, .3), dd * rng.uniform(.12, .3), rot), z, z + rng.uniform(2, 5.5), seed, .9)
    if h < 48:
        C.prism(rect(X, Y, sz, d, rot), g, g + h, seed, max(kind, .35)); boxes(sz, d, g + h); return
    pod = rng.uniform(10, 22); C.prism(rect(X, Y, sz, max(d, sz * .85), rot), g, g + pod, seed, .7)
    w, dd = sz * rng.uniform(.48, .72), d * rng.uniform(.5, .78)
    if k < .30:                                              # crowned slab with setbacks
        z = pod; lv = rng.integers(2, 5); zs = pod + (h - pod) * np.sort(np.r_[rng.uniform(.45, .92, lv - 1), 1.0])
        for i, zz in enumerate(zs):
            f = 1 - .13 * i; C.prism(rect(X, Y, w * f, dd * f, rot), g + z, g + zz, seed, kind, z_uv0=g); z = zz
        boxes(w * f, dd * f, g + z)
        if rng.random() < .3:
            C.prism(rect(X, Y, 1.6, 1.6, rot), g + z, g + z + h * .16, seed, .95)
    elif k < .52:                                            # elliptical tower
        C.prism(ellipse(X, Y, w * .56, dd * .5, rot), g + pod, g + h, seed, kind, z_uv0=g); C.prism(ellipse(X, Y, w * .36, dd * .32, rot), g + h, g + h + 6, seed, .8)
    elif k < .66:                                            # twisting tower
        tw = rng.uniform(.5, 1.4); N = 26
        C.add([[(x, y, g + pod + (h - pod) * i / N) for x, y in rect(X, Y, w, dd, rot + tw * i / N)] for i in range(N + 1)], seed, kind)
    elif k < .82:                                            # tapered blade with raked crown
        r0, r1 = rect(X, Y, w * 1.1, dd, rot), rect(X, Y, w * .62, dd * .8, rot)
        top = [(x, y, g + h * (1 + (.07 if i in (1, 2) else 0))) for i, (x, y) in enumerate(r1)]
        C.add([[(x, y, g + pod) for x, y in r0], top], seed, kind)
    else:                                                    # paired towers
        for sg in (-1, 1):
            ax, ay = X + sg * w * .42 * math.cos(rot), Y + sg * w * .42 * math.sin(rot); hh = h * (1 if sg > 0 else rng.uniform(.8, 1))
            C.prism(rect(ax, ay, w * .5, dd, rot), g + pod, g + hh, seed, kind, z_uv0=g); C.prism(rect(ax, ay, w * .22, dd * .4, rot), g + hh, g + hh + 5, seed, .8)


def spire(C, g):
    """The skyline's supertall: three stepped wings spiralling around a core."""
    X, Y, H = -1190, 215, 600.0; tiers = 9
    for w in range(3):
        a = math.radians(20 + 120 * w); L0 = 62.0; z = 0.0
        for i in range(tiers):
            z1 = H * (0.16 + 0.80 * (i + (w + 1) / 3) / tiers) ** 0.92 if i < tiers - 1 else H * (0.93 - .03 * w)
            L = L0 * (1 - (i / tiers) ** 0.85) + 7; W = 13.5 * (1 - .55 * i / tiers)
            t = np.linspace(-math.pi / 2, math.pi / 2, 9)
            loc = [(0, -W)] + [(L - W + W * math.cos(q), W * math.sin(q)) for q in t] + [(0, W)]
            poly = [(X + x * math.cos(a) - y * math.sin(a), Y + x * math.sin(a) + y * math.cos(a)) for x, y in loc]
            C.prism(poly, g + z, g + z1, 0.37, 0.08, z_uv0=g); z = z1
    C.prism(ellipse(X, Y, 13, 13, 0, 18), g, g + H * .96, 0.37, .08); C.prism(ellipse(X, Y, 5.5, 5.5, 0, 14), g + H * .96, g + H * 1.05, 0.37, .3)
    C.add([[(X + 2.6 * math.cos(q), Y + 2.6 * math.sin(q), g + H * 1.05) for q in np.linspace(0, TAU, 8, endpoint=False)],
           [(X + .4 * math.cos(q), Y + .4 * math.sin(q), g + H * 1.21) for q in np.linspace(0, TAU, 8, endpoint=False)]], 0.37, .95)


def ground(roads):
    m, n, surf = material('Ground'); m.cycles.emission_sampling = 'NONE'
    P = n.new('ShaderNodeNewGeometry').outputs['Position']; mp = n.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0, 0, -GRID_ROT)
    mp.inputs['Location'].default_value = (0, 0, 0); n.links.new(P, mp.inputs[0])
    q = n.new('ShaderNodeSeparateXYZ'); n.links.new(mp.outputs[0], q.inputs[0])
    def cellpos(s):
        return n.math('ABSOLUTE', n.math('SUBTRACT', n.math('FRACT', n.math('ADD', n.math('DIVIDE', s, PITCH), 0.0)), 0.5))
    ax, ay = cellpos(q.outputs[0]), cellpos(q.outputs[1]); edge = n.math('MINIMUM', ax, ay); road = n.math('LESS_THAN', edge, 0.085)
    ns = n.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 0.02; ns.inputs['Detail'].default_value = 8; n.links.new(P, ns.inputs['Vector'])
    n2 = n.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 0.0035; n2.inputs['Detail'].default_value = 3; n.links.new(P, n2.inputs['Vector'])
    land = n.mix(ns.outputs[0], (0.20, 0.16, 0.115), (0.42, 0.35, 0.27)); green = n.math('GREATER_THAN', n2.outputs[0], 0.60)
    land = n.mix(n.math('MULTIPLY', green, 0.8), land, (0.055, 0.075, 0.032)); base = n.mix(road, land, (0.055, 0.055, 0.058))
    def dots(s, p):
        f = n.math('ABSOLUTE', n.math('SUBTRACT', n.math('FRACT', n.math('DIVIDE', s, p)), 0.5)); return n.math('LESS_THAN', f, 0.05)
    lamps = n.math('MAXIMUM', n.math('MULTIPLY', n.math('LESS_THAN', n.math('ABSOLUTE', n.math('SUBTRACT', ax, 0.075)), 0.012), dots(q.outputs[1], 29.3)),
                   n.math('MULTIPLY', n.math('LESS_THAN', n.math('ABSOLUTE', n.math('SUBTRACT', ay, 0.075)), 0.012), dots(q.outputs[0], 29.3)))
    pool = n.math('MULTIPLY', road, n.math('MULTIPLY', n2.outputs[0], 0.10))
    e = n.math('MULTIPLY', n.math('ADD', n.math('MULTIPLY', lamps, 14.0), pool), n.value('CTRL_street', 0.0))
    ad = n.new('ShaderNodeAddShader'); n.links.new(n.bsdf(Base_Color=base, Roughness=0.9), ad.inputs[0]); n.links.new(n.emission((1.0, 0.66, 0.34), e), ad.inputs[1])
    hazed(n, ad.outputs[0], surf)
    R = 60000.0; mesh_obj('Land', [(-R, -R, -GH), (R, -R, -GH), (R, R, -GH), (-R, R, -GH)], [(0, 1, 2, 3)], m, False)
    # sea and lagoon
    w, n, surf = material('Sea'); P = n.new('ShaderNodeNewGeometry').outputs['Position']; h = None
    for sc, a in ((0.012, 1.0), (0.05, 0.45), (0.19, 0.18)):
        t = n.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = sc; t.inputs['Detail'].default_value = 3; n.links.new(P, t.inputs['Vector'])
        k = n.math('MULTIPLY', t.outputs[0], a); h = k if h is None else n.math('ADD', h, k)
    b = n.new('ShaderNodeBump'); b.inputs['Strength'].default_value = 0.55; b.inputs['Distance'].default_value = 1.4; n.links.new(h, b.inputs['Height'])
    hazed(n, n.bsdf(Base_Color=(0.010, 0.035, 0.05), Roughness=0.13, Normal=b.outputs[0], IOR=1.33), surf)
    s = np.linspace(-26000, 26000, 700); u = np.array(COAST[:2]); v = np.array([-u[1], u[0]])
    near = [u * (COAST[2] + 170 * math.sin(k / 610) + 60 * math.sin(k / 170 + 1.3)) + v * k for k in s]; far = [u * 58000 + v * k * 2.4 for k in s]
    V = [(*p, -GH + .6) for p in near] + [(*p, -GH + .6) for p in far]; N = len(s)
    mesh_obj('SeaPlane', V, [(i, i + 1, N + i + 1, N + i) for i in range(N - 1)], w, False)
    extrude('Lagoon', superellipse(120, 78, 2.2, 90, -930, 45, 0.5) + 0, -GH + .3, -GH + .8, w)
    # traffic: animated light streams on the two highways
    hw, n, surf = material('Highway'); hw.cycles.emission_sampling = 'NONE'
    uv = n.new('ShaderNodeSeparateXYZ'); n.links.new(n.new('ShaderNodeUVMap', uv_map='UVMap').outputs[0], uv.inputs[0]); U, V_ = uv.outputs[0], uv.outputs[1]
    lane = n.math('FLOOR', V_); fl = n.math('ABSOLUTE', n.math('SUBTRACT', n.math('FRACT', V_), 0.5)); fwd = n.math('LESS_THAN', V_, 5.0)
    sp = n.math('ADD', 21.0, n.math('MULTIPLY', n.math('FRACT', n.math('MULTIPLY', lane, 0.618)), 9.0)); sg = n.math('SUBTRACT', n.math('MULTIPLY', fwd, 2.0), 1.0)
    x = n.math('DIVIDE', n.math('SUBTRACT', U, n.math('MULTIPLY', n.math('MULTIPLY', sp, sg), n.value('CTRL_time', 0.0))), 17.0)
    c = n.new('ShaderNodeCombineXYZ'); n.links.new(n.math('FLOOR', x), c.inputs[0]); n.links.new(lane, c.inputs[1])
    wn = n.new('ShaderNodeTexWhiteNoise', noise_dimensions='2D'); n.links.new(c.outputs[0], wn.inputs[0])
    car = n.math('MULTIPLY', n.math('MULTIPLY', n.math('LESS_THAN', wn.outputs['Value'], 0.55), n.math('LESS_THAN', n.math('FRACT', x), 0.24)), n.math('LESS_THAN', fl, 0.30))
    col = n.mix(fwd, (1.0, 0.06, 0.02), (1.0, 0.90, 0.72)); mid = n.math('LESS_THAN', n.math('ABSOLUTE', n.math('SUBTRACT', V_, 5.0)), 0.35)
    st = n.math('ADD', n.math('MULTIPLY', car, 7.0), n.math('MULTIPLY', mid, 0.5)); st = n.math('MULTIPLY', st, n.math('ADD', 0.12, n.value('CTRL_street', 0.0)))
    ad = n.new('ShaderNodeAddShader'); n.links.new(n.bsdf(Base_Color=(0.05, 0.05, 0.055), Roughness=0.8), ad.inputs[0]); n.links.new(n.emission(n.mix(mid, col, (1.0, 0.68, 0.36)), st), ad.inputs[1])
    hazed(n, ad.outputs[0], surf)
    for k, R in enumerate(roads):
        T = np.gradient(R, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; Nn = np.stack([-T[:, 1], T[:, 0]], 1); L = np.arange(len(R)) * 12.0; z = -GH + 7 + 2 * k; W = 21
        V = [(*p, z) for p in R - Nn * W] + [(*p, z) for p in R + Nn * W]; M = len(R); F, Q = [], []
        for i in range(M - 1):
            F.append((i, i + 1, M + i + 1, M + i)); Q += [(L[i], 0), (L[i + 1], 0), (L[i + 1], 10), (L[i], 10)]
        mesh_obj(f'Highway{k}', V, F, hw, False, Q)


# ------------------------------------------------------------------- tower
def tower_ring(s, count=176):
    """Plan outline at normalised height s (0 ground, 1 crown): soft entasis and a slow 32-degree twist."""
    a, b = 16.4 * (1 + .42 * (1 - s) ** 2), 26.4 * (1 + .24 * (1 - s) ** 2)
    return superellipse(a, b, 2.5, count, rot=math.radians(-32) * (1 - s) ** 1.35)


def build_tower(M):
    top, floors = -9.6, 82; zs = np.linspace(-GH, top, floors + 1); T = Prisms(); n = 176
    rings = [[(x, y, z) for x, y in tower_ring((z + GH) / (GH + top), n)] for z in zs]
    T.add(rings, 0.5, 0.0); T.build('TowerSkin', facade_material('HeroFacade', True), True)
    V, F = [], []                                              # titanium floor blades
    for r in rings[1:]:
        P = np.array(r)[:, :2]; z = r[0][2]; b = len(V); o = offset(P, .42)
        for Q, zz in ((P, z - .17), (o, z - .10), (o, z + .10), (P, z + .17)):
            V += [(x, y, zz) for x, y in Q]
        for k in range(3):
            F += [(b + k * n + j, b + k * n + (j + 1) % n, b + (k + 1) * n + (j + 1) % n, b + (k + 1) * n + j) for j in range(n)]
    mesh_obj('TowerBlades', V, F, M['titanium_h'], False)
    V, F = [], []                                              # vertical fins that follow the twist
    for f in range(0, n, 4):
        b = len(V)
        for r in rings:
            P = np.array(r)[:, :2]; o = offset(P, .95); t = P[(f + 1) % n] - P[f - 1]; t = t / np.linalg.norm(t) * .07; z = r[0][2]
            V += [(*(P[f] - t), z), (*(o[f] - t), z), (*(o[f] + t), z), (*(P[f] + t), z)]
        F += [(b + i * 4 + k, b + (i + 1) * 4 + k, b + (i + 1) * 4 + k + 1, b + i * 4 + k + 1) for i in range(len(rings) - 1) for k in range(3)]
    mesh_obj('TowerFins', V, F, M['titanium_h'], False)
    for f in (22, 110):                                        # two full-height champagne light seams
        tube(f'Seam{f}', [(*offset(np.array(r)[:, :2], 1.02)[f], r[0][2]) for r in rings], 0, M['led_seam'], flat=(.16, .16))
    # recessed sky lobby, then the hull that carries the penthouse
    neck = superellipse(11.6, 20.5, 2.4, 120); extrude('Neck', neck, top - .3, -4.4, M['neck'])
    for k in range(18):
        a = superellipse(13.4, 22.6, 2.4, 18)[k]; tube(f'NeckCol{k}', [(*a, top), (*a, -3.9)], .24, M['titanium'], res=12)
    extrude('NeckDeck', superellipse(16.4, 26.4, 2.5, 176), top, top + .25, M['pavers'])
    hull = []
    for u in np.linspace(0, 1, 22):
        e = math.sin(u * math.pi / 2) ** .8; z = -4.5 + 3.6 * (1 - math.cos(u * math.pi / 2)) ** 1.15
        hull.append([(x, y, z) for x, y in superellipse(11.2 + 6.6 * e, 20.2 + 7.6 * e, 2.45, 176)])
    hull.append([(x, y, -.02) for x, y in superellipse(17.8, 27.8, 2.45, 176)]); loft('Hull', hull, M['titanium_dark'], sharp=60, caps=True)
    h = superellipse(17.84, 27.84, 2.45, 700); k = np.argmax((abs(h[:, 1] + 18.6) < 3.6) & (h[:, 0] < 0)); h = np.roll(h, -k, 0)
    h = np.array([p for p in h if not (abs(p[1] + 18.6) < 3.55 and p[0] < 0)]); tube('HullLED', [(x, y, -.62) for x, y in h], 0, M['led_edge'], flat=(.03, .05))
    # crown: a single airfoil ring that lifts from the terrace into a crest over the north end
    P = superellipse(18.3, 28.6, 2.45, 200); u = np.clip((P[:, 1] + 10) / 38.6, 0, 1); lift = 9.75 + 14.5 * (u * u * (3 - 2 * u)) ** 1.25; wid = .75 + 1.5 * u
    sec = [(-1, 0), (-.6, .55), (.2, .8), (.8, .45), (1, 0), (.55, -.32), (-.4, -.35)]; N = offset(P, 1) - P; ringz = []
    for su, sv in sec:
        ringz.append([(P[i, 0] + N[i, 0] * su * wid[i], P[i, 1] + N[i, 1] * su * wid[i], lift[i] + sv * .42) for i in range(len(P))])
    ringz.append(ringz[0]); loft('Crown', ringz, M['titanium_dark'], sharp=60)
    I = P - N * .35 * wid[:, None]
    tube('CrownLED', [(x, y, z - .30) for (x, y), z in zip(I, lift)], 0, M['led_edge'], closed=True, flat=(.10, .06))
    for i in range(0, 200, 4):                                 # crest fins
        if lift[i] > 10.6:
            q = P[i] * .972; tube(f'Crest{i}', [(*q, 8.9), (*(P[i]), lift[i] - .1)], 0, M['titanium_dark'], flat=(.10, .42))
