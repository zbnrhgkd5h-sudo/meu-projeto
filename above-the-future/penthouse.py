"""The duplex: envelope, double-height living room, floating stair, master suite, bath, terrace and suspended pool."""
import math, os
import bpy
import numpy as np
from lib import *

H1, H2, MZ = 8.2, 9.0, 4.35          # ceiling, roof top, mezzanine floor level
GOLD, TITAN = (0.83, 0.60, 0.33), (0.50, 0.49, 0.475)
WARM, ICE = (1.0, 0.70, 0.42), (0.10, 0.30, 1.0)


def materials():
    M = {}
    M['floor'] = pbr('FloorMarble', 'Onyx015', 5.2, rough=0.055, val=0.72, gamma=1.25, sat=.55, tint=(1.0, 0.985, 0.965), rot=(0, 0, .3))
    M['black'] = pbr('BlackMarble', 'Marble016', 3.4, rough=0.06, gamma=1.35, val=.8)
    M['white'] = pbr('WhiteMarble', 'Marble012', 2.4, rough=0.09, tint=(1, .97, .93))
    M['trav'] = pbr('Travertine', 'Travertine009', 3.0, rough=0.35, val=.88, sat=.8)
    M['pavers'] = pbr('Pavers', 'Travertine009', 3.0, rough=0.38, val=.34, sat=.35)
    M['walnut'] = pbr('Walnut', 'smoked_walnut_veneer', 1.6, rough_mul=.75, val=.40, gamma=1.15, sat=.8, coat=.35, rot=(0, math.pi / 2, 0))
    M['boucle'] = pbr('Boucle', 'curly_teddy_natural', .55, tint=(1, .97, .92), bump=.8, bump_dist=.012, sheen=.35, rough=.95, sat=.35, val=1.25)
    M['wool'] = pbr('Wool', 'wool_boucle', .5, bump=.7, bump_dist=.008, rough=.95, sheen=.3, sat=.4, val=1.1)
    M['rug'] = pbr('Rug', 'curly_teddy_natural', .8, tint=(.34, .335, .33), bump=.8, bump_dist=.012, sheen=.3, rough=.95, sat=.3)
    M['linen'] = pbr('Linen', 'rough_linen', .6, bump=.4, bump_dist=.003, rough=.9, sheen=.2, sat=.3, val=1.35)
    M['velvet'] = pbr('Velvet', 'velour_velvet', .6, tint=(.35, .37, .42), bump=.3, bump_dist=.003, rough=.7, sheen=1.0, sat=.3)
    M['leather'] = pbr('Leather', 'brown_leather', .8, tint=(.55, .45, .38), bump=.35, bump_dist=.002, rough_mul=.9, sat=.6)
    M['plaster'] = pbr('Plaster', color=(.70, .685, .66), rough=.7)
    M['ceiling'] = pbr('Ceiling', color=(.60, .59, .575), rough=.55)
    M['gold'] = pbr('Champagne', color=GOLD, rough=.19, metallic=1.0)
    M['titanium'] = pbr('Titanium', color=TITAN, rough=.26, metallic=1.0)
    M['titanium_dark'] = pbr('TitaniumDark', color=(.27, .265, .26), rough=.24, metallic=1.0)
    M['titanium_h'] = pbr('TitaniumFacade', color=(.55, .53, .50), rough=.32, metallic=1.0)
    M['obsidian'] = pbr('Obsidian', color=(.008, .008, .010), rough=.05, spec=.6)
    M['smoke'] = glass('SmokedGlass', (.33, .32, .31), .06)
    M['glass'] = glass('Panorama', (.95, .965, .96), .045)
    M['clear'] = glass('Balustrade', (.94, .96, .955), .05)
    M['joint'] = pbr('Joint', color=(.03, .03, .03), rough=.5)
    M['led'] = emit('LED', (1, .62, .32), 5.0); M['led_soft'] = emit('LEDSoft', (1, .70, .43), 3.2); M['led_blue'] = emit('LEDBlue', ICE, 3.0)
    M['led_seam'] = emit('LEDSeam', (1.0, .58, .24), 2.4); M['led_edge'] = emit('LEDEdge', (1.0, .60, .27), 3.0)
    M['lamp'] = emit('Lamp', (1, .73, .46), 4.5)
    m, n, s = material('Neck'); g = n.new('ShaderNodeNewGeometry'); z = n.new('ShaderNodeSeparateXYZ'); n.links.new(g.outputs['Position'], z.inputs[0]); gr = n.math('POWER', n.math('MULTIPLY', n.math('ADD', z.outputs[2], 10.0), 1 / 5.6, clamp=True), 2.5); a = n.new('ShaderNodeAddShader'); n.links.new(n.bsdf(Base_Color=(.05, .045, .04), Roughness=.08), a.inputs[0]); n.links.new(n.emission((1.0, .60, .30), n.math('MULTIPLY', n.math('ADD', .08, gr), n.value('CTRL_neck', 1.3))), a.inputs[1]); n.links.new(a.outputs[0], s); m.cycles.emission_sampling = 'NONE'; M['neck'] = m
    m, n, s = material('Onyx')                                  # back-lit onyx: bar and bathroom wall
    g = n.new('ShaderNodeNewGeometry'); mp = n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (.42,) * 3; mp.inputs['Rotation'].default_value = (.2, .5, .1)
    n.links.new(g.outputs['Position'], mp.inputs[0]); c = n.image(os.path.join(ASSETS, 'tex', 'Onyx015', 'Onyx015_2K-JPG_Color.jpg'), mp.outputs[0], .2)
    gm = n.new('ShaderNodeGamma'); gm.inputs[1].default_value = 2.6; n.links.new(c, gm.inputs[0]); c = n.mix(1.0, gm.outputs[0], (1.0, .52, .20), 'MULTIPLY')
    a = n.new('ShaderNodeAddShader'); n.links.new(n.bsdf(Base_Color=c, Roughness=.08), a.inputs[0]); n.links.new(n.emission(c, 1.15), a.inputs[1]); n.links.new(a.outputs[0], s)
    m.cycles.emission_sampling = 'NONE'; M['onyx'] = m
    m, n, s = material('PoolWater')                             # tinted transmission over a lit basin + rippled Fresnel mirror
    g = n.new('ShaderNodeNewGeometry'); t = n.new('ShaderNodeTexNoise', noise_dimensions='4D'); t.inputs['Scale'].default_value = 1.15; t.inputs['Detail'].default_value = 2.5
    n.links.new(g.outputs['Position'], t.inputs['Vector']); n.links.new(n.math('MULTIPLY', n.value('CTRL_time', 0), .22), t.inputs['W'])
    b = n.new('ShaderNodeBump'); b.inputs['Strength'].default_value = .30; b.inputs['Distance'].default_value = .06; n.links.new(t.outputs[0], b.inputs['Height'])
    gl = n.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = .0; n.links.new(b.outputs[0], gl.inputs['Normal'])
    rf = n.new('ShaderNodeBsdfRefraction'); rf.inputs['IOR'].default_value = 1.10; rf.inputs['Roughness'].default_value = 0; n.links.new(b.outputs[0], rf.inputs['Normal']); n.set(rf.inputs[0], (.62, .88, .93))
    n.links.new(n.mixs(n.math('ADD', .03, n.math('MULTIPLY', facing(n, b.outputs[0]), .97), clamp=True), rf.outputs[0], gl.outputs[0]), s); M['water'] = m
    m, n, s = material('PoolTile'); a = n.new('ShaderNodeAddShader'); g = n.new('ShaderNodeNewGeometry'); br = n.new('ShaderNodeTexVoronoi'); br.inputs['Scale'].default_value = 3.0
    n.links.new(g.outputs['Position'], br.inputs['Vector']); cz = n.math('ADD', .55, n.math('MULTIPLY', br.outputs[0], .8))
    n.links.new(n.bsdf(Base_Color=(.015, .06, .10), Roughness=.25), a.inputs[0]); n.links.new(n.emission((.003, .050, .135), n.math('MULTIPLY', cz, n.value('CTRL_pool', .8))), a.inputs[1])
    n.links.new(a.outputs[0], s); m.cycles.emission_sampling = 'NONE'; M['pooltile'] = m
    m, n, s = material('Sheer'); tr = n.new('ShaderNodeBsdfTransparent'); tl = n.new('ShaderNodeBsdfTranslucent'); df = n.new('ShaderNodeBsdfDiffuse')
    for q in (tl, df):
        n.set(q.inputs[0], (.86, .84, .80))
    n.links.new(n.mixs(.55, tr.outputs[0], n.mixs(.5, tl.outputs[0], df.outputs[0])), s); M['sheer'] = m
    m, n, s = material('TechPanel')                             # abstract electric-blue contour field, no text or logos
    g = n.new('ShaderNodeNewGeometry'); t = n.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = 1.1; t.inputs['Detail'].default_value = 1.5; n.links.new(g.outputs['Position'], t.inputs['Vector'])
    ln = n.math('LESS_THAN', n.math('ABSOLUTE', n.math('SUBTRACT', n.math('FRACT', n.math('MULTIPLY', t.outputs[0], 17.0)), .5)), .028)
    a = n.new('ShaderNodeAddShader'); n.links.new(n.bsdf(Base_Color=(.006, .007, .01), Roughness=.05), a.inputs[0]); n.links.new(n.emission((.10, .34, 1.0), n.math('ADD', .012, n.math('MULTIPLY', ln, .55))), a.inputs[1])
    n.links.new(a.outputs[0], s); m.cycles.emission_sampling = 'NONE'; M['tech'] = m
    return M


def envelope(count=4000):
    P = superellipse(15.6, 25.2, 2.5, count); i = np.argmin(abs(P[:, 1] + 9) + (P[:, 0] < 0) * 99); P = np.roll(P, -i, 0)
    return P[P[:, 1] >= -9.0]                                   # east point -> north -> west point


def env_x(y):
    return 15.6 * (1 - (abs(y) / 25.2) ** 2.5) ** .4


def sheet(name, pts, z0, z1, mat, **kw):
    return loft(name, [[(x, y, z0) for x, y in pts], [(x, y, z1) for x, y in pts]], mat, closed=False, **kw)


def shell(M):
    extrude('Slab', superellipse(17.7, 27.7, 2.45, 200), -.9, -.02, M['titanium_dark'])
    inner = np.vstack([envelope(160), [(0, -10.6)]]); extrude('LivingFloor', superellipse(15.9, 25.5, 2.5, 200), -.02, .0, M['floor'])
    deck = superellipse(17.6, 27.6, 2.45, 400); t = np.linspace(-15.2, 15.2, 40); bow = np.stack([t[::-1], -9.0 - 1.6 * (1 - (t[::-1] / 15.2) ** 2)], 1)
    south = deck[deck[:, 1] < -9.0]; south = south[np.argsort(np.arctan2(south[:, 1] + 9, south[:, 0]))]
    extrude('Deck', np.vstack([south, bow]), .0, .035, M['pavers'])
    E = envelope(); sheet('Glass', resample(E, 150), 0, H1, M['glass'], sharp=60)
    g = bow[::-1]; L, R = g[g[:, 0] < -3.2], g[g[:, 0] > 3.2]    # south glass, slid open in the middle
    for nm, q in (('L', L), ('R', R)):
        sheet('South' + nm, q, 0, H1, M['glass'], sharp=60); sheet('SouthSlide' + nm, q[-7:] + (0, .16) if nm == 'L' else q[:7] + (0, .16), 0, H1, M['glass'], sharp=60)
        for p in (q[0], q[-1]):
            tube('SJ' + nm, [(*p, 0), (*p, H1)], 0, M['titanium'], flat=(.05, .05))
    # roof plate with champagne edge and an oval light cove
    top = superellipse(17.5, 27.4, 2.45, 400); n = top[top[:, 1] > -10.5]; n = n[np.argsort(np.arctan2(n[:, 1] + 10.5, n[:, 0]))]
    x = np.linspace(n[-1, 0], n[0, 0], 40)[1:-1]; w = abs(n[0, 0]); s = np.stack([x, -10.5 - 3.4 * (1 - (x / w) ** 2)], 1); roof = resample(np.vstack([n, s]), 320, True)
    extrude('Roof', roof, H1, H2, M['ceiling'], .06); tube('RoofEdge', [(*p, H1 + .42) for p in offset(roof, .015)], 0, M['gold'], closed=True, flat=(.05, .12))
    extrude('RoofTop', offset(roof, -1.0), H2, H2 + .05, M['pavers']); tube('SoffitLED', [(*p, H1 - .012) for p in offset(roof, -.55)], 0, M['led_edge'], closed=True, flat=(.05, .02))
    for a, b, d in ((11.2, 6.6, .16), (9.3, 5.0, .30)):          # stepped oval cove above the living room
        P = superellipse(a, b, 2.2, 140, 0, -1.2)
        loft(f'Cove{a}', [[(x, y, H1) for x, y in P], [(x, y, H1 - d) for x, y in P], [(x, y, H1 - d) for x, y in offset(P, -1.1)], [(x, y, H1) for x, y in offset(P, -1.1)]], M['plaster'], sharp=30)
        tube(f'CoveLED{a}', [(x, y, H1 - .05) for x, y in offset(P, .10)], 0, M['led_soft'], closed=True, flat=(.05, .05))
    # blade columns
    for x, y in ((12.4, -6.2), (-12.4, -6.2), (13.0, 3.4), (-13.0, 3.4)):
        extrude('Column', superellipse(.16, .52, 2.2, 40, x, y), 0, H1, M['titanium'])
    for sx in (-1, 1):                                           # crown supports, tucked beside the glass so the terrace view stays clear
        extrude('CrownPost', superellipse(.11, .42, 2.2, 32, sx * 16.6, -11.6, .15 * sx), 0, 9.8, M['titanium_dark'])


def mezzanine(M):
    E = envelope(); n = E[E[:, 1] > 8.4] * .985; t = np.linspace(-1, 1, 60); wx = n[-1, 0], n[0, 0]
    front = np.stack([wx[0] + (t + 1) / 2 * (wx[1] - wx[0]), 8.4 - .75 * np.sin((t + 1) / 2 * math.pi) ** 1.5], 1)
    poly = np.vstack([n, front[1:-1]]); extrude('Mezz', poly, MZ - .38, MZ - .02, M['plaster'], .03); extrude('MezzFloor', offset(poly, -.02), MZ - .02, MZ, M['floor'])
    tube('MezzGold', [(*p, MZ - .19) for p in offset(front, .0) - (0, .02)], 0, M['gold'], flat=(.03, .20)); tube('MezzLED', [(*p, MZ - .392) for p in front + (0, .10)], 0, M['led'], flat=(.04, .02))
    rail = np.array([p for p in front if p[0] < 5.3 or p[0] > 7.0])
    for nm, q in (('a', rail[rail[:, 0] < 6]), ('b', rail[rail[:, 0] > 6])):
        q = q + (0, .06); sheet('Rail' + nm, q, MZ - .05, MZ + 1.08, M['clear'], sharp=60); tube('RailCap' + nm, [(*p, MZ + 1.09) for p in q], 0, M['gold'], flat=(.035, .02))
    # upper gallery wall: fluted walnut with a hidden light line, screening the suite
    x0, x1 = -env_x(11) * .97, env_x(11) * .97; N = 190; fl = [(x0 + (x1 - x0) * i / N, 11.0 - .035 * abs(math.sin(i * math.pi / 2))) for i in range(N + 1)]
    sheet('Fluted', fl, MZ, H1, M['walnut'], smooth=False); box('FlutedBack', (0, 11.12, (MZ + H1) / 2), (x1 - x0, .2, H1 - MZ), M['walnut']); tube('FluteLED', [(x0, 10.90, MZ + .02), (x1, 10.90, MZ + .02)], 0, M['led'], flat=(.03, .03))
    # below: dining and a back-lit onyx bar against a walnut wall
    x0, x1 = -env_x(15.2) * .97, env_x(15.2) * .97; fl = [(x0 + (x1 - x0) * i / N, 15.2 - .035 * abs(math.sin(i * math.pi / 2))) for i in range(N + 1)]
    sheet('Fluted2', fl, 0, MZ - .38, M['walnut'], smooth=False); box('Fluted2Back', (0, 15.32, 1.98), (x1 - x0, .2, 3.95), M['walnut'])
    box('OnyxPanel', (1.2, 15.05, 1.95), (6.4, .10, 2.7), M['onyx'], .01); box('BarFrame', (1.2, 15.09, 1.95), (6.6, .10, 2.9), M['gold'], .01)
    rbox('Bar', (6.2, .85, 1.08), M['black'], .06, 8, loc=(1.2, 13.4, .55)); tube('BarLED', [(-1.8, 12.96, .06), (4.2, 12.96, .06)], 0, M['led'], flat=(.03, .03))
    for i in range(4):
        x = -.9 + i * 1.4; lathe('Stool', [(0, .0), (.21, .0), (.21, .02), (.03, .035), (.03, .62)], M['gold'], 28, (x, 12.45, 0)); rbox('StoolSeat', (.44, .42, .13), M['leather'], .06, 6, .02, (x, 12.45, .69))
    # dining table
    lathe('DineTop', fillet_profile(1.0, .05, .02), M['black'], 90, (-7.2, 11.6, .72), 1.9, .72); lathe('DineLeg', [(.55, 0), (.30, .25), (.28, .5), (.6, .72)], M['gold'], 60, (-7.2, 11.6, 0), 1.6, .6)
    for i in range(3):
        for sy in (-1, 1):
            chair(M, -8.4 + i * 1.2, 11.6 + sy * 1.08, math.pi / 2 * (1 - sy) + math.pi)
    tube('DinePend', [(-8.6, 11.6, 2.5), (-5.8, 11.6, 2.5)], 0, M['gold'], flat=(.05, .07)); tube('DinePendL', [(-8.55, 11.6, 2.455), (-5.85, 11.6, 2.455)], 0, M['lamp'], flat=(.035, .012))
    # monolithic double-height marble hearth
    box('Monolith', (-9.6, 7.35, H1 / 2), (5.6, .7, H1), M['black'], .01); box('HearthVoid', (-9.6, 6.985, 1.15), (4.2, .03, .55), M['obsidian'], .005); tube('Hearth', [(-11.5, 6.96, .93), (-7.7, 6.96, .93)], 0, emit('Fire', (1.0, .30, .06), 7), flat=(.03, .05))
    rbox('HearthBench', (6.6, 1.1, .32), M['black'], .05, 8, loc=(-9.3, 6.6, .30)); tube('HearthGlow', [(-12.4, 6.2, .10), (-6.2, 6.2, .10)], 0, M['led'], flat=(.03, .02))
    for sx in (-12.42, -6.78):
        tube('MonoGold', [(sx, 7.0, 0), (sx, 7.0, H1)], 0, M['gold'], flat=(.03, .03))


def chair(M, x, y, a):
    rbox('ChairSeat', (.52, .52, .11), M['velvet'], .05, 7, .015, (x, y, .46), (0, 0, a))
    bk = rbox('ChairBack', (1.05, .07, .40), M['velvet'], .033, 8, .0, deform=arc_deform(.34, math.pi / 2, (0, 0), .74)); bk.location = (x, y, 0); bk.rotation_euler = (0, 0, a)
    lathe('ChairLeg', [(0, 0), (.24, 0), (.24, .015), (.025, .03), (.025, .41)], M['gold'], 28, (x, y, 0))


def stair(M, cx=7.0, cy=4.35, r0=1.05, r1=2.75, n=24, sweep=math.radians(292)):
    """Helical stair: marble treads cantilevered from a champagne ribbon, no visible newel."""
    a1 = math.radians(90); rise = MZ / n; ang = lambda i: a1 - sweep + sweep * i / n
    for i in range(n):
        b0, b1 = ang(i) - .02, ang(i + 1) + .05; z = (i + 1) * rise; q = np.linspace(b0, b1, 7)
        P = [(cx + (r1 - .05) * math.cos(k), cy + (r1 - .05) * math.sin(k)) for k in q] + [(cx + r0 * math.cos(k), cy + r0 * math.sin(k)) for k in q[::-1]]
        extrude('Tread', P, z - .075, z, M['white'], .012); tube('TreadLED', [(cx + r * math.cos(b0 + .035), cy + r * math.sin(b0 + .035), z - .082) for r in (r0 + .1, r1 - .15)], 0, M['led'], flat=(.03, .012))
    t = np.linspace(-.03, 1.0, 90)
    for nm, r, h0, h1, w in (('O', r1, -.30, .10, .05), ('I', r0 - .02, -.22, .06, .035)):
        ring = []
        for k in t:
            a = a1 - sweep + sweep * k; z = max(0, k) * MZ + rise * .6; c, s = math.cos(a), math.sin(a); lo = max(0.0, z + h0)
            ring.append([(cx + (r - w / 2) * c, cy + (r - w / 2) * s, lo), (cx + (r + w / 2) * c, cy + (r + w / 2) * s, lo), (cx + (r + w / 2) * c, cy + (r + w / 2) * s, z + h1), (cx + (r - w / 2) * c, cy + (r - w / 2) * s, z + h1)])
        loft('Ribbon' + nm, ring, M['gold'], caps=True, sharp=40)
    for nm, r in (('O', r1), ('I', r0 - .02)):
        lo, hi = [], []
        for k in t:
            a = a1 - sweep + sweep * k; z = max(0, k) * MZ + rise * .6; p = (cx + r * math.cos(a), cy + r * math.sin(a)); lo.append((*p, z + .08)); hi.append((*p, z + 1.02))
        loft('StairGlass' + nm, [lo, hi], M['clear'], closed=False, sharp=60); tube('Hand' + nm, [(x, y, z + .02) for x, y, z in hi], .022, M['gold'], res=10)


def landing(M):
    P = [(5.25, 8.6), (5.25, 5.95), (5.80, 5.36), (7.03, 5.36), (7.03, 8.6)]; extrude('Landing', P, MZ - .30, MZ - .02, M['plaster'], .02); extrude('LandingFloor', offset(P, -.01), MZ - .02, MZ + .002, M['floor'])
    e = resample([(7.03, 5.36), (5.80, 5.36), (5.25, 5.95), (5.25, 7.9)], 40); tube('LandingGold', [(*p, MZ - .15) for p in e], 0, M['gold'], flat=(.03, .26)); tube('LandingLED', [(p[0] + .06, p[1] + .06, MZ - .312) for p in e], 0, M['led'], flat=(.04, .02))
    for nm, q in (('S', resample([(7.0, 5.38), (5.81, 5.38), (5.27, 5.96), (5.27, 7.72)], 40)), ('N', np.array([(7.0, 7.10), (7.0, 7.70)]))):
        sheet('LandingRail' + nm, q, MZ, MZ + 1.08, M['clear'], sharp=60); tube('LandingCap' + nm, [(*p, MZ + 1.09) for p in q], .022, M['gold'], res=10)


def seat_arc(M, mat, c, R, a0, a1, depth=1.05, n=3, back=True):
    """Curved modular sofa: plinth, puffed cushions, continuous wrapped back."""
    L = R * (a1 - a0); mid = (a0 + a1) / 2; g = .025
    rbox('Plinth', (L * .97, depth * .86, .12), M['obsidian'], .03, 14, deform=arc_deform(R, mid, c, .09))
    for i in range(n):
        w = L / n; rbox('Cushion', (w - g, depth, .33), mat, .13, 13, .035, deform=arc_deform(R, a0 + (a1 - a0) * (i + .5) / n, c, .31))
    if back:
        rbox('BackRest', (L + .30, .30, .62), mat, .14, 18, .02, deform=arc_deform(R + depth / 2 - .03, mid, c, .52))


def pillow(M, mat, x, y, z, a, tilt=.35, s=.52):
    rbox('Pillow', (s, .10, s), mat, .048, 9, .055, (x, y, z), (tilt, .06, a))


def lounge(M, mat, x, y, z, a):
    lathe('LoungeBase', [(0, 0), (.33, 0), (.33, .02), (.05, .04), (.05, .20)], M['gold'], 40, (x, y, z)); rbox('LoungeSeat', (.86, .84, .27), mat, .12, 11, .04, (x, y, z + .33), (0, 0, a))
    b = rbox('LoungeBack', (1.75, .17, .52), mat, .08, 14, .01, deform=arc_deform(.47, math.pi, (0, 0), .56)); b.location = (x, y, z); b.rotation_euler = (0, 0, a)


def living(M):
    c = (-2.2, -1.4)
    lathe('Rug', fillet_profile(4.9, .025, .012), M['rug'], 120, (c[0], c[1], 0), 1.0, .78)
    seat_arc(M, M['boucle'], (c[0], c[1] - .2), 3.15, math.radians(-78), math.radians(62), n=4)      # main sofa, opens to the west
    seat_arc(M, M['boucle'], (c[0], c[1] - .2), 3.15, math.radians(98), math.radians(150), .98, n=2)
    for a, m in ((-60, 'velvet'), (-48, 'linen'), (8, 'linen'), (20, 'velvet'), (52, 'linen'), (108, 'velvet')):
        r = math.radians(a); pillow(M, M[m], c[0] + 3.28 * math.cos(r), c[1] - .2 + 3.28 * math.sin(r), .72, r - math.pi / 2, -.30)
    # sculpted lounge chairs facing in
    for x, y, a in ((-5.9, -3.4, math.radians(22)), (-4.4, -5.0, math.radians(58))):
        lounge(M, M['velvet'], x, y, 0, a)
    # marble and gold table cluster
    lathe('TableA', fillet_profile(.95, .30, .05), M['black'], 90, (c[0] - .1, c[1] + .1, .03), 1.15, .85); lathe('TableB', fillet_profile(.52, .43, .04), M['white'], 80, (c[0] - 1.25, c[1] - .95, .03)); lathe('TableC', fillet_profile(.34, .54, .02), M['gold'], 64, (c[0] + .35, c[1] + 1.35, .03))
    lathe('Bowl', [(0, 0), (.10, 0), (.24, .07), (.30, .15), (.285, .15), (.22, .085), (0, .03)], M['gold'], 60, (c[0] + .15, c[1] + .15, .33)); box('Book1', (c[0] - .55, c[1] + .05, .35), (.36, .27, .035), M['linen'], .004, .3); box('Book2', (c[0] - .54, c[1] + .06, .382), (.31, .23, .028), M['obsidian'], .004, .1)
    lathe('Vase', [(0, 0), (.09, 0), (.15, .10), (.16, .22), (.08, .36), (.055, .42), (.07, .46), (.05, .46), (.04, .42), (.06, .3)], M['obsidian'], 60, (c[0] - 1.2, c[1] - .95, .46))
    # chandelier: three drifting ellipses
    for k, (a, b, z, tx, ty) in enumerate(((2.7, 1.7, 5.35, .10, .05), (2.0, 1.25, 5.95, -.08, .12), (1.25, .8, 6.5, .12, -.10))):
        P = superellipse(a, b, 2.0, 140, 0, 0, .25 * k); W = [(c[0] + x, c[1] + y, z + tx * x + ty * y) for x, y in P]
        tube(f'Ring{k}', W, 0, M['gold'], closed=True, flat=(.045, .085)); tube(f'RingL{k}', [(x, y, zz - .046) for x, y, zz in W], 0, M['lamp'], closed=True, flat=(.03, .012))
        for j in (0, 47, 94):
            tube('Wire', [W[j], (W[j][0], W[j][1], H1)], .004, M['titanium'], res=5)
    # champagne trefoil-knot sculpture
    q = np.linspace(0, TAU, 160, endpoint=False); K = [((1 + .42 * math.cos(3 * k)) * math.cos(2 * k) * .55, (1 + .42 * math.cos(3 * k)) * math.sin(2 * k) * .55, .55 * math.sin(3 * k)) for k in q]
    rot = Matrix.Rotation(math.radians(78), 3, 'X'); tube('Knot', [tuple(rot @ Vector(p) + Vector((11.2, -6.9, 1.95))) for p in K], .115, M['gold'], closed=True, res=18); rbox('KnotPlinth', (.95, .95, 1.02), M['black'], .02, 6, loc=(11.2, -6.9, .52), rot=(0, 0, .5))


def suite(M):
    z = MZ; E = envelope(); n = E[E[:, 1] > 11.15] * .985
    box('HeadWall', (-.6, 17.2, (z + H1) / 2), (.25, 12.0, H1 - z), M['walnut'], .005)
    for i in range(9):                                           # padded leather headboard panels with an integrated light line
        rbox('HeadPad', (.09, .72, 1.55), M['leather'], .035, 9, .02, (-.80, 14.05 + i * .745, z + 1.05))
    tube('HeadLED', [(-.80, 13.6, z + 1.90), (-.80, 20.4, z + 1.90)], 0, M['led'], flat=(.05, .03)); box('HeadShelf', (-.80, 17.0, z + 1.86), (.16, 6.9, .035), M['gold'], .004)
    lathe('SuiteRug', fillet_profile(3.3, .03, .012), M['rug'], 110, (-3.4, 17.0, z), 1.0, 1.05)
    rbox('BedBase', (2.55, 2.75, .20), M['walnut'], .06, 9, loc=(-2.25, 17.0, z + .24)); tube('BedGlow', [(-3.45, 15.75, z + .10), (-3.45, 18.25, z + .10)], 0, M['led_blue'], flat=(.03, .03)); box('BedPlinth', (-2.1, 17.0, z + .08), (2.0, 2.2, .15), M['obsidian'])
    rbox('Mattress', (2.22, 2.25, .30), M['linen'], .10, 13, .02, (-2.12, 17.0, z + .47)); duv = rbox('Duvet', (1.55, 2.52, .17), M['linen'], .08, 24, .05, (-2.52, 17.0, z + .62))
    rng = np.random.default_rng(4); co = np.array([v.co[:] for v in duv.data.vertices]); wr = sum(rng.uniform(.004, .011) * np.sin(co[:, 0] * rng.uniform(3, 9) + co[:, 1] * rng.uniform(-8, 8) + rng.uniform(0, 6)) for _ in range(9)); co[:, 2] += wr * (co[:, 2] > 0); co[:, 2] -= np.clip(abs(co[:, 1]) - 1.10, 0, 1) ** 1.2 * 1.6; duv.data.vertices.foreach_set('co', co.ravel()); duv.data.update()
    rbox('Throw', (.62, 2.62, .07), M['velvet'], .03, 14, .02, (-3.0, 17.0, z + .745)); 
    for y in (16.42, 17.58):
        for k, (m, s, dx) in enumerate((('linen', .66, .0), ('velvet', .52, -.20), ('linen', .40, -.36))):
            rbox('BedPillow', (.15, .74 if k == 0 else s, s * .78), M[m], .07, 10, .05, (-1.18 + dx, y, z + .93 - .05 * k), (0, .38, 0))
    for y in (15.05, 18.95):
        rbox('Night', (.55, .62, .34), M['black'], .05, 8, loc=(-1.05, y, z + .42)); tube('NightGold', [(-1.33, y - .28, z + .42), (-1.33, y + .28, z + .42)], 0, M['gold'], flat=(.02, .02)); lathe('Globe', [(.0, 0), (.06, .01), (.105, .07), (.115, .12), (.10, .17), (.05, .215), (0, .22)], M['lamp'], 40, (-1.05, y, z + 1.25)); tube('GlobeWire', [(-1.05, y, z + 1.46), (-1.05, y, H1)], .005, M['gold'], res=6)
    lounge(M, M['boucle'], -7.9, 14.3, z, math.radians(35)); lathe('SuiteTable', fillet_profile(.25, .48, .015), M['gold'], 48, (-7.1, 13.5, z))
    box('TechPanel', (-4.6, 11.32, z + 1.75), (3.2, .035, 1.6), M['tech'], .006); box('TechFrame', (-4.6, 11.30, z + 1.75), (3.26, .03, 1.66), M['gold'], .006); rbox('SuiteConsole', (3.8, .45, .28), M['walnut'], .03, 8, loc=(-4.6, 11.55, z + .42)); tube('ConsoleLED', [(-6.4, 11.55, z + .265), (-2.8, 11.55, z + .265)], 0, M['led_soft'], flat=(.04, .02))
    sheer(M, n, z)
    P = superellipse(4.4, 3.6, 2.4, 120, -5.6, 17.0); loft('SuiteCove', [[(x, y, H1) for x, y in P], [(x, y, H1 - .22) for x, y in P], [(x, y, H1 - .22) for x, y in offset(P, 1.2)], [(x, y, H1) for x, y in offset(P, 1.2)]], M['plaster'], sharp=30); tube('SuiteCoveLED', [(x, y, H1 - .05) for x, y in offset(P, -.10)], 0, M['led_soft'], closed=True, flat=(.05, .05))


def sheer(M, n, z):
    for y0, y1, sg in ((11.6, 13.4, -1), (20.6, 22.2, -1)):
        N = 240; ys = np.linspace(y0, y1, N); pts = [(-env_x(y) * .965 + .06 * math.sin(i * .42) + .015 * math.sin(i * .17), y) for i, y in enumerate(ys)]; sheet('Curtain', pts, z + .02, H1 - .03, M['sheer'], sharp=80)


def bath(M):
    z = MZ; x1 = env_x(17)
    extrude('BathFloor', superellipse(6.6, 5.7, 3.2, 90, 6.2, 17.0), z, z + .012, M['black'])
    box('OnyxWall', (4.9, 22.05, (z + H1) / 2), (7.6, .12, H1 - z - .1), M['onyx'], .01); box('BathSouth', (6.0, 11.35, (z + H1) / 2), (12.6, .22, H1 - z), M['trav'], .005); box('BathWest', (-.40, 17.2, (z + H1) / 2), (.20, 12, H1 - z), M['trav'], .005)
    rb = 16                                                      # monolithic egg tub on a lit plinth
    lathe('Tub', [(0, .06), (.52, .06), (.70, .12), (.86, .30), (.95, .50), (.99, .60), (.985, .625), (.955, .63), (.925, .61), (.88, .50), (.78, .28), (.60, .17), (0, .15)], M['white'], 120, (8.4, 17.2, z + .03), 1.02, .62)
    lathe('TubWater', [(0, .46), (.855, .46)], M['clear'], 90, (8.4, 17.2, z + .03), 1.02, .62); lathe('TubPlinth', fillet_profile(1.5, .06, .012), M['black'], 100, (8.4, 17.2, z), 1.05, .72); tube('TubGlow', [(x, y, z + .022) for x, y in superellipse(1.60, 1.10, 2.0, 120, 8.4, 17.2)], 0, M['led_soft'], closed=True, flat=(.03, .02))
    tube('Filler', [(8.1, 16.15, z), (8.1, 16.15, z + .98), (8.12, 16.20, z + 1.05), (8.16, 16.34, z + 1.08), (8.2, 16.58, z + 1.07)], .021, M['gold'], res=12)
    rbox('Vanity', (.62, 4.6, .34), M['trav'], .03, 10, loc=(.10, 17.2, z + .78)); tube('VanityLED', [(.12, 14.95, z + .60), (.12, 19.45, z + .60)], 0, M['led'], flat=(.04, .02))
    for y in (16.0, 18.4):
        lathe('Basin', [(0, .02), (.17, .02), (.23, .10), (.235, .13), (.215, .13), (.16, .05), (0, .04)], M['white'], 60, (.14, y, z + .95), .85, 1.15); tube('Tap', [(-.18, y, z + .95), (-.18, y, z + 1.24), (-.15, y, z + 1.28), (.04, y, z + 1.28)], .013, M['gold'], res=10)
        d = lathe('Mirror', fillet_profile(.60, .03, .008), pbr('MirrorM', color=(.9, .9, .9), rough=.01, metallic=1), 90, (-.27, y, z + 2.05)); d.rotation_euler = (0, math.pi / 2, 0); tube('MirrorGlow', [(-.285, y + .64 * math.cos(k), z + 2.05 + .64 * math.sin(k)) for k in np.linspace(0, TAU, 90, endpoint=False)], 0, M['led'], closed=True, flat=(.02, .05))
    sheet('ShowerGlass', [(1.6, 13.6), (4.6, 13.6)], z, z + 2.9, M['smoke']); box('ShowerRail', (3.1, 13.6, z + 2.91), (3.05, .03, .03), M['gold']); lathe('RainHead', fillet_profile(.24, .02, .006), M['gold'], 60, (3.0, 12.5, H1 - .35)); tube('RainArm', [(3.0, 12.5, H1 - .33), (3.0, 12.5, H1)], .015, M['gold'], res=10)
    lathe('BathStool', fillet_profile(.22, .46, .02), M['black'], 48, (9.9, 15.5, z)); rbox('Towel', (.34, .26, .10), M['linen'], .04, 8, .015, (9.9, 15.5, z + .515), (0, 0, .4)); tube('BathCoveL', [(x, y, H1 - .02) for x, y in superellipse(3.8, 3.2, 2.3, 110, 6.4, 17.2)], 0, M['led_soft'], closed=True, flat=(.06, .02))


def carve_pool(O):
    """Open the slab, floors, deck and hull where the pool trough passes through."""
    cut = extrude('Cutter', offset(O, -.03), -2.4, .3, None); names = ('Slab', 'LivingFloor', 'Deck', 'Hull')
    for nm in names:
        ob = bpy.data.objects[nm]; md = ob.modifiers.new('pool', 'BOOLEAN'); md.object = cut; md.operation = 'DIFFERENCE'; md.solver = 'EXACT'
    dg = bpy.context.evaluated_depsgraph_get()
    for nm in names:
        ob = bpy.data.objects[nm]; me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg)); ob.modifiers.clear(); ob.data = me
    bpy.data.objects.remove(cut)


def terrace(M):
    # suspended pool: rounded trough that projects eight metres past the tower edge
    cx, cy, a, b = -15.4, -18.6, 9.6, 2.9; O = superellipse(a + .32, b + .32, 5.0, 200, cx, cy, math.radians(4)); I = superellipse(a, b, 5.0, 200, cx, cy, math.radians(4))
    carve_pool(O)
    loft('PoolShell', [[(x, y, .02) for x, y in offset(O, -.06)], [(x, y, -.05) for x, y in O], [(x, y, -1.2) for x, y in O], [(x, y, -1.95) for x, y in offset(O, -.75)], [(x, y, -2.15) for x, y in offset(O, -1.6)]], M['titanium_dark'], sharp=50)
    extrude('PoolBelly', offset(O, -1.58), -2.2, -2.1, M['titanium_dark']); loft('PoolRim', [[(x, y, .02) for x, y in offset(O, -.06)], [(x, y, .02) for x, y in I]], M['black'], sharp=50)
    loft('PoolIn', [[(x, y, .02) for x, y in I], [(x, y, -1.45) for x, y in offset(I, -.12)]], M['pooltile'], sharp=50); extrude('PoolFloor', offset(I, -.1), -1.5, -1.44, M['pooltile'])
    G = 60; W = np.array([(x, y) for x, y in I]); mesh_obj('PoolWater', [(*p, .006) for p in W], [tuple(range(len(W)))], M['water'], False)
    tube('PoolLED', [(x, y, -1.0) for x, y in offset(O, .012)], 0, M['led_edge'], closed=True, flat=(.03, .05))
    # edge balustrade, interrupted by the pool
    B = superellipse(17.25, 27.25, 2.45, 900); B = B[B[:, 1] < -9.3]; B = B[np.argsort(np.arctan2(B[:, 1] + 9.3, B[:, 0]))]; inp = lambda p: abs(p[1] - cy) < b + .55 and p[0] < -8
    for nm, q in (('W', np.array([p for p in B if p[0] < 0 and not inp(p) and p[1] > cy])), ('S', np.array([p for p in B if (not inp(p)) and (p[1] < cy or p[0] > 0)]))):
        sheet('Balu' + nm, resample(q, 80), .03, 1.12, M['clear'], sharp=60); tube('BaluCap' + nm, [(*p, 1.13) for p in resample(q, 120)], 0, M['titanium'], flat=(.05, .045)); tube('BaluLED' + nm, [(*p, .045) for p in resample(offset(q, 0) * .988, 120)], 0, M['led_soft'], flat=(.03, .015))
    # loungers on a low travertine island
    for i, y in enumerate((-13.0, -14.6)):
        rbox('Lounger', (2.1, .82, .20), M['linen'], .09, 11, .02, (-7.0, y + .1, .40), (0, 0, .05)); rbox('LoungerBack', (.85, .80, .17), M['linen'], .08, 9, .02, (-5.75, y + .15, .66), (0, -.62, .05)); rbox('LoungerBase', (2.6, .72, .10), M['titanium_dark'], .03, 6, loc=(-6.7, y + .1, .22), rot=(0, 0, .05))
    lathe('SideT', fillet_profile(.24, .42, .02), M['black'], 48, (-7.6, -13.75, .03))
    c = (5.4, -17.6); seat_arc(M, M['linen'], c, 2.5, math.radians(-70), math.radians(75), .98, 3); seat_arc(M, M['linen'], c, 2.5, math.radians(105), math.radians(160), .95, 1); lathe('FireBowl', fillet_profile(.85, .42, .06), M['black'], 90, (*c, .03)); lathe('Embers', [(0, 0), (.42, 0), (.42, .03), (0, .06)], emit('Embers', (1.0, .30, .06), 5), 40, (*c, .44)); lathe('TRug', fillet_profile(3.0, .012, .005), M['wool'], 80, (*c, .035))
    for a, m in ((-50, 'velvet'), (-5, 'velvet'), (55, 'velvet')):
        r = math.radians(a); pillow(M, M[m], c[0] + 2.62 * math.cos(r), c[1] + 2.62 * math.sin(r), .72, r - math.pi / 2, -.30)
    for x, y, r, h in ((10.9, -12.9, 1.0, .62), (2.4, -25.1, .6, .55), (-10.8, -11.6, .55, .75), (11.2, -20.6, .6, .6)):
        lathe('Planter', [(0, 0), (r * .72, 0), (r * .9, h * .4), (r, h - .04), (r - .03, h), (r - .10, h), (r - .12, h - .08), (0, h - .08)], M['black'], 72, (x, y, .035)); lathe('PlantGlow', [(r * .74, .012), (r * .82, .012)], M['led_soft'], 60, (x, y, .035))


def plants():
    """CC0 scans (Poly Haven): olive-like tree and quiver trees outside, pachira indoors."""
    col = bpy.context.scene.collection
    def load(m, names):
        with bpy.data.libraries.load(os.path.join(ASSETS, 'models', m, m + '.blend')) as (a, b):
            b.objects = [o for o in a.objects if o in names]
        return [o for o in b.objects if o]
    def put(src, loc, rz, s):
        for o in src:
            c = o.copy(); c.parent = None; c.animation_data_clear(); c.matrix_world = Matrix.Translation(loc) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Scale(s, 4); col.objects.link(c)
    T = load('island_tree_02', ['island_tree_02_geometry_nodes']); Q = load('quiver_tree_01', ['quiver_tree_01_LOD1'])
    put(T, (10.9, -12.9, .60), .6, 1.25); put(Q, (2.4, -25.1, .52), 0, .95); put(Q, (-10.8, -11.6, .70), 2.1, .85); put(Q, (11.2, -20.6, .55), 1.0, .95)
    P = load('pachira_aquatica_01', ['pachira_aquatica_01_leaves_d', 'pachira_aquatica_01_bark_d'])
    return put, P


def lights():
    """Soft practical-motivated fill; hidden from camera and reflections."""
    a = lambda *k, **w: area(*k, **w)
    L = [a('LivingCove', (0, -1.2, 7.7), (17, 9), 620, (1, .80, .60), shape='ELLIPSE'), a('Chand', (-2.2, -1.4, 5.1), (4.6, 3), 320, (1, .78, .55), shape='ELLIPSE'),
         a('StairL', (7.0, 4.35, 7.6), (3, 3), 170, (1, .80, .6)), a('Dining', (-7.2, 11.6, 2.4), (2.6, .3), 85, (1, .74, .5)), a('Bar', (1.2, 12.6, 3.7), (6, .6), 130, (1, .74, .5)),
         a('OnyxOut', (1.2, 14.9, 1.95), (6, 2.6), 90, (1, .62, .32), (math.radians(90), 0, 0)), a('Mono', (-9.6, 6.2, 8.0), (5, .3), 120, (1, .82, .62), (math.radians(-12), 0, 0)),
         a('Gallery', (0, 9.6, 8.0), (20, .5), 170, (1, .78, .56)), a('HearthL', (-9.6, 6.6, .9), (3.8, .2), 40, (1, .42, .14), (math.radians(90), 0, math.pi)),
         a('SuiteCoveA', (-5.6, 17.0, 7.9), (8, 6.5), 210, (1, .78, .56), shape='ELLIPSE'), a('HeadA', (-1.2, 17.0, MZ + 2.4), (.3, 6), 70, (1, .74, .5), (0, math.radians(-35), 0)), a('BedBlue', (-3.7, 17, MZ + .12), (.2, 2.4), 5, (.12, .34, 1), (0, math.radians(60), 0)),
         a('BathA', (6.4, 17.2, 8.0), (6, 5), 210, (1, .80, .6), shape='ELLIPSE'), a('BathOnyx', (4.9, 21.8, MZ + 1.9), (7, 3.4), 150, (1, .60, .30), (math.radians(90), 0, 0)), a('Mirrors', (.5, 17.2, MZ + 2.0), (3.6, 1.2), 45, (1, .8, .6), (0, math.radians(90), math.radians(90))),
         a('Terr', (2, -16, 9.3), (20, 10), 130, (1, .78, .55), shape='ELLIPSE'), a('Fire', (5.4, -17.6, .75), (.8, .8), 45, (1, .42, .14), (math.pi, 0, 0)), a('Soffit', (0, -12, 8.1), (24, 1.5), 150, (1, .78, .55)),
         a('PoolGlow', (-15.4, -18.6, .2), (16, 4), 60, (.10, .55, .85), (math.pi, 0, 0))]
    for l in L:
        l.data.energy *= .42; l['base'] = l.data.energy
    return L


def build(M):
    shell(M); mezzanine(M); stair(M); landing(M); living(M); suite(M); bath(M); terrace(M); put, P = plants()
    lathe('IndoorPot', [(0, 0), (.30, 0), (.38, .2), (.42, .52), (.40, .55), (.35, .55), (.34, .48), (0, .48)], M['obsidian'], 60, (-11.6, -4.6, 0)); put(P, (-11.6, -4.6, .48), .5, 1.5)
    lathe('IndoorPot2', [(0, 0), (.30, 0), (.38, .2), (.42, .52), (.40, .55), (.35, .55), (.34, .48), (0, .48)], M['obsidian'], 60, (11.9, 9.6, 0)); put(P, (11.9, 9.6, .48), 2.5, 1.45)
    lathe('SuitePot', [(0, 0), (.24, 0), (.31, .2), (.33, .45), (.27, .45), (.26, .4), (0, .4)], M['obsidian'], 60, (-9.6, 19.6, MZ)); put(P, (-9.6, 19.6, MZ + .4), 1.5, 1.15)
    lathe('BathPot', [(0, 0), (.24, 0), (.31, .2), (.33, .45), (.27, .45), (.26, .4), (0, .4)], M['obsidian'], 60, (9.6, 19.6, MZ)); put(P, (9.6, 19.6, MZ + .4), 3.5, 1.2)
    return lights()
