"""Geometry and shader helpers for ABOVE THE FUTURE (Blender Cycles)."""
import math, os
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix

ASSETS = os.environ.get('ATF_ASSETS', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets'))
TAU = 2 * math.pi


# ------------------------------------------------------------------ meshes
def mesh_obj(name, verts, faces, mat=None, smooth=True, uvs=None, uv2=None, loc=(0, 0, 0), rot=(0, 0, 0), sharp=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    for layer, data in (('UVMap', uvs), ('Seed', uv2)):
        if data is not None:
            l = me.uv_layers.new(name=layer)
            l.data.foreach_set('uv', np.asarray(data, dtype=np.float32).ravel())
    me.validate()
    if smooth:
        me.shade_smooth()
        if sharp:
            me.set_sharp_from_angle(angle=math.radians(sharp))
    ob = bpy.data.objects.new(name, me)
    ob.location, ob.rotation_euler = loc, rot
    if mat:
        me.materials.append(mat)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def recalc(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(ob.data); bm.free()
    return ob


def loft(name, rings, mat, closed=True, caps=False, smooth=True, sharp=35, **kw):
    """rings: list of equal-length point lists -> quad surface."""
    n = len(rings[0]); V = [p for r in rings for p in r]; F = []
    for i in range(len(rings) - 1):
        for j in range(n if closed else n - 1):
            k = (j + 1) % n
            F.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
    if caps:
        F.append(tuple(reversed(range(n)))); F.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return recalc(mesh_obj(name, V, F, mat, smooth, sharp=sharp, **kw))


def extrude(name, poly, z0, z1, mat, bevel=0.0, **kw):
    """Vertical prism from a 2D outline, with optional chamfered edges."""
    P = np.array(poly, float)
    if bevel:
        q = offset(P, -bevel)
        rings = [(q, z0), (P, z0 + bevel), (P, z1 - bevel), (q, z1)]
    else:
        rings = [(P, z0), (P, z1)]
    return loft(name, [[(x, y, z) for x, y in r] for r, z in rings], mat, caps=True, **kw)


def offset(P, d):
    P = np.asarray(P, float); a = np.roll(P, 1, 0); b = np.roll(P, -1, 0)
    t = b - a; t /= np.linalg.norm(t, axis=1)[:, None] + 1e-12
    n = np.stack([t[:, 1], -t[:, 0]], 1)
    area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
    return P + n * d * (1 if area > 0 else -1)


def superellipse(a, b, n=2.5, count=160, cx=0, cy=0, rot=0.0):
    t = np.linspace(0, TAU, 4000, endpoint=False); c, s = np.cos(t), np.sin(t)
    P = np.stack([a * np.sign(c) * abs(c) ** (2 / n), b * np.sign(s) * abs(s) ** (2 / n)], 1)
    P = resample(P, count, True)
    if rot:
        R = np.array([[math.cos(rot), -math.sin(rot)], [math.sin(rot), math.cos(rot)]]); P = P @ R.T
    return P + (cx, cy)


def resample(P, count, closed=False):
    P = np.asarray(P, float); Q = np.vstack([P, P[:1]]) if closed else P
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
    u = np.linspace(0, s[-1], count, endpoint=not closed)
    return np.stack([np.interp(u, s, Q[:, k]) for k in range(Q.shape[1])], 1)


def rbox(name, size, mat, r=0.05, seg=8, puff=0.0, loc=(0, 0, 0), rot=(0, 0, 0), deform=None):
    """Rounded, optionally upholstered box. deform maps (N,3) local points -> world points."""
    h = np.array(size, float) / 2; r = min(r, h.min() * 0.999); inner = h - r
    V, F = [], []
    ns = [max(4, int(min(40, seg * (0.6 + 1.4 * s / max(size))))) for s in size]
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3
        for sg in (-1, 1):
            def grid(k):   # denser sampling near the rounded edges
                t = np.linspace(-1, 1, ns[k] + 1); e = np.sin(t * math.pi / 2)
                return e * h[k]
            gu, gv = grid(u), grid(v); base = len(V)
            for a in gu:
                for b in gv:
                    p = np.zeros(3); p[ax] = sg * h[ax]; p[u] = a; p[v] = b
                    c = np.clip(p, -inner, inner); d = p - c; L = np.linalg.norm(d)
                    q = c + d / (L + 1e-12) * r
                    if puff:
                        q[ax] += sg * puff * (1 - (a / h[u]) ** 2) * (1 - (b / h[v]) ** 2)
                    V.append(q)
            m = len(gv)
            for i in range(len(gu) - 1):
                for j in range(m - 1):
                    f = (base + i * m + j, base + (i + 1) * m + j, base + (i + 1) * m + j + 1, base + i * m + j + 1)
                    F.append(f if sg > 0 else f[::-1])
    V = np.array(V)
    if deform:
        V = deform(V)
    ob = mesh_obj(name, V, F, mat, True, loc=loc, rot=rot)
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(ob.data); bm.free(); ob.data.shade_smooth()
    return ob


def box(name, c, s, mat, bevel=0.004, rot=0.0):
    x, y, z = np.array(s) / 2
    ob = extrude(name, [(-x, -y), (x, -y), (x, y), (-x, y)], -z, z, mat, min(bevel, x / 3, y / 3, z / 3), sharp=20)
    ob.location = c; ob.rotation_euler = (0, 0, rot)
    return ob


def arc_deform(R, a0, center, z=0.0):
    """Bend a box whose local X runs along an arc of radius R centred on `center`."""
    def f(V):
        ang = a0 + V[:, 0] / R; rad = R + V[:, 1]
        return np.stack([center[0] + rad * np.cos(ang), center[1] + rad * np.sin(ang), V[:, 2] + z], 1)
    return f


def tube(name, pts, radius, mat, closed=False, res=6, flat=None):
    """Tube along a 3D polyline; flat=(w,h) gives a rectangular/strip section with Z up."""
    P = np.asarray(pts, float); n = len(P)
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    if not closed:
        T[0] = P[1] - P[0]; T[-1] = P[-1] - P[-2]
    T /= np.linalg.norm(T, axis=1)[:, None]
    up = np.array([0, 0, 1.0]); rings = []
    for p, t in zip(P, T):
        ref = up if abs(t[2]) < 0.95 else np.array([1.0, 0, 0])
        a = np.cross(ref, t); a /= np.linalg.norm(a); b = np.cross(t, a)
        if flat:
            w, h = flat[0] / 2, flat[1] / 2
            sec = [(-w, -h), (w, -h), (w, h), (-w, h)]
        else:
            sec = [(radius * math.cos(k * TAU / res), radius * math.sin(k * TAU / res)) for k in range(res)]
        rings.append([p + a * x + b * y for x, y in sec])
    if closed:
        rings.append(rings[0])
    return loft(name, rings, mat, caps=not closed, sharp=50)


def lathe(name, prof, mat, count=64, loc=(0, 0, 0), sx=1.0, sy=1.0):
    t = np.linspace(0, TAU, count, endpoint=False)
    return loft(name, [[(max(rr, 1e-4) * math.cos(a) * sx, max(rr, 1e-4) * math.sin(a) * sy, z) for a in t] for rr, z in prof], mat, sharp=50, loc=loc)


def fillet_profile(R, h, r=0.03, z0=0.0, n=6):
    """Solid disc profile (for lathe) with rounded top and bottom edges."""
    p = [(0, z0)]
    p += [(R - r + r * math.sin(k / n * math.pi / 2), z0 + r - r * math.cos(k / n * math.pi / 2)) for k in range(n + 1)]
    p += [(R - r + r * math.cos(k / n * math.pi / 2), z0 + h - r + r * math.sin(k / n * math.pi / 2)) for k in range(n + 1)]
    return p + [(0, z0 + h)]


# ----------------------------------------------------------------- shaders
class NT:
    """Terse node-tree builder: n.math('ADD', a, b) returns an output socket."""
    def __init__(self, tree):
        self.t = tree; self.nodes = tree.nodes; self.links = tree.links

    def new(self, kind, **kw):
        nd = self.nodes.new(kind)
        for k, v in kw.items():
            setattr(nd, k, v)
        return nd

    def set(self, sock, v):
        if hasattr(v, 'is_output') or isinstance(v, bpy.types.NodeSocket):
            self.links.new(v, sock)
        elif v is not None:
            if sock.type == 'RGBA' and len(v) == 3:
                v = (*v, 1.0)
            sock.default_value = v

    def math(self, op, a, b=None, c=None, clamp=False):
        nd = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for s, v in zip(nd.inputs, (a, b, c)):
            self.set(s, v)
        return nd.outputs[0]

    def vec(self, op, a, b=None, out=0, scale=None):
        nd = self.new('ShaderNodeVectorMath', operation=op); self.set(nd.inputs[0], a)
        if b is not None:
            self.set(nd.inputs[1], b)
        if scale is not None:
            self.set(nd.inputs['Scale'], scale)
        return nd.outputs[out]

    def mix(self, f, a, b, blend='MIX'):
        nd = self.new('ShaderNodeMix', data_type='RGBA', blend_type=blend)
        self.set(nd.inputs[0], f); self.set(nd.inputs[6], a); self.set(nd.inputs[7], b)
        return nd.outputs[2]

    def mixs(self, f, a, b):
        nd = self.new('ShaderNodeMixShader'); self.set(nd.inputs[0], f)
        self.links.new(a, nd.inputs[1]); self.links.new(b, nd.inputs[2]); return nd.outputs[0]

    def value(self, name, v):
        nd = self.new('ShaderNodeValue'); nd.label = nd.name = name; nd.outputs[0].default_value = v
        return nd.outputs[0]

    def bsdf(self, **kw):
        nd = self.new('ShaderNodeBsdfPrincipled')
        for k, v in kw.items():
            self.set(nd.inputs[k.replace('_', ' ')], v)
        return nd.outputs[0]

    def emission(self, col, s):
        nd = self.new('ShaderNodeEmission'); self.set(nd.inputs[0], col); self.set(nd.inputs[1], s); return nd.outputs[0]

    def image(self, path, vector, box=0.0, noncolor=False):
        nd = self.new('ShaderNodeTexImage'); nd.image = bpy.data.images.load(path, check_existing=True)
        if noncolor:
            nd.image.colorspace_settings.name = 'Non-Color'
        if box:
            nd.projection = 'BOX'; nd.projection_blend = box
        self.links.new(vector, nd.inputs[0]); return nd.outputs[0]


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = NT(m.node_tree); n.nodes.clear()
    out = n.new('ShaderNodeOutputMaterial')
    return m, n, out.inputs['Surface']


def facing(n, normal=None):
    """Two-sided Schlick term |N.I|^5-style, robust for single-sided glass sheets."""
    g = n.new('ShaderNodeNewGeometry')
    d = n.vec('DOT_PRODUCT', normal if normal is not None else g.outputs['Normal'], g.outputs['Incoming'], out=1)
    return n.math('POWER', n.math('SUBTRACT', 1.0, n.math('ABSOLUTE', d), clamp=True), 5.0)


def pbr(name, folder=None, scale=1.0, tint=None, rough=None, rough_mul=None, bump=0.0, bump_dist=0.004, metallic=0.0, coat=0.0,
        sheen=0.0, color=(0.8, 0.8, 0.8), sat=1.0, val=1.0, gamma=1.0, spec=0.5, rot=(0, 0, 0)):
    """Textured (box-projected in metres) or plain physically based material."""
    m, n, surf = material(name); base, rg = color, rough if rough is not None else 0.4
    args = dict(Metallic=metallic, Specular_IOR_Level=spec, Coat_Weight=coat, Coat_Roughness=0.03, Sheen_Weight=sheen)
    if folder:
        d = os.path.join(ASSETS, 'tex', folder)
        acg = os.path.join(d, f'{folder}_2K-JPG_')
        f = (lambda a, b: acg + b + '.jpg' if os.path.exists(acg + 'Color.jpg') else os.path.join(d, a + '.jpg'))
        tc = n.new('ShaderNodeNewGeometry'); mp = n.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1 / scale,) * 3; mp.inputs['Rotation'].default_value = rot
        n.links.new(tc.outputs['Position'], mp.inputs[0]); v = mp.outputs[0]
        base = n.image(f('diff', 'Color'), v, 0.15)
        if sat != 1 or val != 1:
            h = n.new('ShaderNodeHueSaturation'); h.inputs['Saturation'].default_value = sat; h.inputs['Value'].default_value = val
            n.links.new(base, h.inputs['Color']); base = h.outputs[0]
        if gamma != 1:
            g = n.new('ShaderNodeGamma'); g.inputs[1].default_value = gamma; n.links.new(base, g.inputs[0]); base = g.outputs[0]
        if tint:
            base = n.mix(1.0, base, tint, 'MULTIPLY')
        if rough is None:
            rg = n.image(f('rough', 'Roughness'), v, 0.15, True)
            if rough_mul:
                rg = n.math('MULTIPLY', rg, rough_mul)
        if bump:
            b = n.new('ShaderNodeBump'); b.inputs['Strength'].default_value = bump; b.inputs['Distance'].default_value = bump_dist
            n.links.new(n.image(f('disp', 'Displacement'), v, 0.15, True), b.inputs['Height']); args['Normal'] = b.outputs[0]
    n.links.new(n.bsdf(Base_Color=base, Roughness=rg, **args), surf)
    return m


def emit(name, color, strength, sampled=False):
    m, n, surf = material(name); n.links.new(n.emission(color, n.math('MULTIPLY', n.value('CTRL_led', 1.0), strength)), surf)
    m.cycles.emission_sampling = 'AUTO' if sampled else 'NONE'
    return m


def glass(name, tint=(0.93, 0.955, 0.95), f0=0.05, rough=0.0, wobble=0.0):
    """Architectural glazing: straight-through transmission plus Fresnel reflection (no caustics, no refraction)."""
    m, n, surf = material(name)
    tr = n.new('ShaderNodeBsdfTransparent'); n.set(tr.inputs[0], tint)
    gl = n.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = rough; n.set(gl.inputs[0], (1, 1, 1))
    if wobble:
        tex = n.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value = 0.35; tex.inputs['Detail'].default_value = 1
        g = n.new('ShaderNodeNewGeometry'); n.links.new(g.outputs['Position'], tex.inputs['Vector'])
        b = n.new('ShaderNodeBump'); b.inputs['Strength'].default_value = wobble; b.inputs['Distance'].default_value = 0.05
        n.links.new(tex.outputs[0], b.inputs['Height']); n.links.new(b.outputs[0], gl.inputs['Normal'])
    f = n.math('ADD', f0, n.math('MULTIPLY', facing(n), 1 - f0), clamp=True)
    n.links.new(n.mixs(f, tr.outputs[0], gl.outputs[0]), surf)
    return m


def area(name, loc, size, power, color, rot=(0, 0, 0), shape='RECTANGLE', spread=math.pi):
    l = bpy.data.lights.new(name, 'AREA'); l.shape = shape; l.size = size[0]; l.size_y = size[1]
    l.energy = power; l.color = color; l.spread = spread
    o = bpy.data.objects.new(name, l); o.location = loc; o.rotation_euler = rot
    o.visible_camera = False; o.visible_glossy = False; o.visible_transmission = False
    bpy.context.scene.collection.objects.link(o); return o
