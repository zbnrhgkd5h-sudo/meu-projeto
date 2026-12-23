"""Temporal reconstruction, lens and grade. python3 post.py framesdir out.mp4 [--range a:b] [--size WxH] [--audio x.wav]"""
import sys, os, argparse, subprocess, math, functools
import numpy as np, cv2, OpenEXR
import PyOpenColorIO as ocio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shots

FPS = 24
# which rendered frames exist for each take: (first, last, step)
KEYS = {'A': [(0, 72, 3), (72, 132, 2), (73, 131, 2), (132, 252, 3), (133, 142, 3), (134, 143, 3)], 'B': [(236, 371, 3)], 'C': [(356, 432, 4)], 'E': [(416, 492, 4)], 'D': [(477, 720, 3), (550, 577, 3), (551, 578, 3), (580, 640, 3), (581, 641, 3)]}


def keylist(take):
    return sorted({f for a, b, s in KEYS[take] for f in range(a, b + 1, s)})


def render_step(take, f):
    """Spacing used by the job that rendered this key (the first one containing it)."""
    return next(s for a, b, s in KEYS[take] if a <= f <= b and (f - a) % s == 0)


def view(take, t, w):
    """Camera basis (right, up, forward) and focal length in pixels."""
    p, q, lens = shots.camera(take, t); f = np.asarray(q, float) - np.asarray(p, float); f /= np.linalg.norm(f)
    r = np.cross(f, (0, 0, 1.0)); r /= np.linalg.norm(r); return np.stack([r, np.cross(r, f), f]), w * lens / 36.0


def sky_motion(take, f, other, h, w):
    """Cycles writes no motion for the background; at infinity it is pure camera rotation, so derive it exactly."""
    A, fa = view(take, f / FPS, w); B, fb = view(take, other / FPS, w); g = grid(h, w); cx, cy = (w - 1) / 2, (h - 1) / 2
    d = np.stack([(g[..., 0] - cx) / fa, -(g[..., 1] - cy) / fa, np.ones((h, w))], -1) @ (A @ B.T); z = np.maximum(d[..., 2], 1e-3)
    return np.stack([cx + fb * d[..., 0] / z - g[..., 0], cy - fb * d[..., 1] / z - g[..., 1]], -1).astype(np.float32)


@functools.lru_cache(maxsize=10)
def load(d, take, f):
    c = {k: v for p in OpenEXR.File(f'{d}/{take}_{f:04d}.exr').parts for k, v in p.channels.items()}
    def get(kind):
        k = [n for n in c if kind in n]; p = c[k[0]].pixels
        return p if p.ndim == 3 else np.stack([c[n].pixels for n in sorted(k, key=lambda n: 'RGBAXYZW'.index(n[-1]))], -1)
    rgb = np.nan_to_num(np.asarray(get('Combined'), np.float32)[..., :3]); v = np.asarray(get('Vector'), np.float32)
    s = render_step(take, f); v = np.nan_to_num(v); sky = (v == 0).all(-1)[..., None]; v = np.clip(v, -400, 400) / s       # pixels per film frame
    prev = np.stack([v[..., 0], -v[..., 1]], -1); nxt = np.stack([-v[..., 2], v[..., 3]], -1)      # image space, y down
    h, w = rgb.shape[:2]; prev = np.where(sky, sky_motion(take, f, f - s, h, w) / s, prev); nxt = np.where(sky, sky_motion(take, f, f + s, h, w) / s, nxt)
    return rgb, prev.astype(np.float32), nxt.astype(np.float32)


def grid(h, w):
    return np.stack(np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32)), -1)


def sample(im, xy):
    xy = np.ascontiguousarray(xy, np.float32)
    return cv2.remap(np.asarray(im, np.float32), xy[..., 0], xy[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def tm(x):                                                     # perceptual-ish space for stable blending
    return np.log1p(np.maximum(x, 0) * 4)


def inv(x):
    return np.expm1(x) / 4


@functools.lru_cache(maxsize=8)
def stable(d, take, f):
    """Key frame accumulated with its reprojected neighbours, clamped to the local colour range (TAA)."""
    rgb, prev, nxt = load(d, take, f); K = keylist(take); i = K.index(f); g = grid(*rgb.shape[:2]); c = tm(rgb)
    k3 = np.ones((3, 3), np.uint8); lo, hi = cv2.erode(c, k3), cv2.dilate(c, k3); pad = (hi - lo) * .35 + .02; acc, w = c * 1.0, 1.0
    for j, vec in ((i - 1, prev), (i + 1, nxt)):
        if 0 <= j < len(K):
            n = tm(sample(load(d, take, K[j])[0], g + vec * abs(K[j] - f))); n = np.clip(n, lo - pad, hi + pad)
            q = np.exp(-(np.abs(n - c).max(-1, keepdims=True) / .35) ** 2) * .55; acc = acc + n * q; w = w + q
    return inv(acc / w).astype(np.float32), prev, nxt


def nearest(im, xy):
    xy = np.ascontiguousarray(xy, np.float32); return cv2.remap(im, xy[..., 0], xy[..., 1], cv2.INTER_NEAREST, borderMode=cv2.BORDER_REPLICATE)


def dilate_motion(v):
    """Foreground silhouettes carry their own motion: take the fastest vector in a 3x3 window."""
    best, bm = v.copy(), (v ** 2).sum(-1)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            q = np.roll(v, (dy, dx), (0, 1)); m = (q ** 2).sum(-1); k = m > bm * 1.05 + .05; best[k] = q[k]; bm = np.where(k, m, bm)
    return best


def solve(vec, a, g, it=6):
    """Find where each output pixel came from in a key frame, a fraction `a` of the way along its motion."""
    v = dilate_motion(vec); x = g.copy(); best, err = None, None
    for _ in range(it):
        x = g - a * nearest(v, x); e = np.linalg.norm(x + a * nearest(v, x) - g, axis=-1, keepdims=True)
        if best is None:
            best, err = x, e
        else:
            k = e < err; best = np.where(k, x, best); err = np.where(k, e, err)
    return best, err


def frame(d, take, f):
    """Linear RGB and per-frame velocity (pixels) for any frame of a take."""
    K = keylist(take)
    if f in K:
        rgb, prev, nxt = stable(d, take, f); return rgb, (nxt - prev) / 2
    b = next(k for k in K if k > f); a = K[K.index(b) - 1]; al = (f - a) / (b - a); A, _, na = stable(d, take, a); B, pb, _ = stable(d, take, b); g = grid(*A.shape[:2]); na, pb = na * (b - a), pb * (b - a)
    xa, ra = solve(na, al, g); xb, rb = solve(pb, 1 - al, g); IA, IB = tm(sample(A, xa)), tm(sample(B, xb))
    e = max(shots.exposure(f / FPS), .1); gray = lambda I: np.clip(cv2.cvtColor(inv(I).astype(np.float32), cv2.COLOR_RGB2GRAY) * e, 0, 4) ** .45 * 130
    h, w = g.shape[:2]; ga, gb = (cv2.resize(np.clip(gray(I), 0, 255).astype(np.uint8), (w // 2, h // 2), interpolation=cv2.INTER_AREA) for I in (IA, IB))
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST); fl = cv2.GaussianBlur(dis.calc(ga, gb, None), (0, 0), 4); fl = cv2.resize(fl, (w, h)) * 2      # leftover motion = reflections
    fl *= np.clip(1.5 - np.linalg.norm(fl, axis=-1, keepdims=True) / 14, 0, 1); IA, IB = sample(IA, g - al * fl), sample(IB, g + (1 - al) * fl)
    wa = (1 - al) * np.exp(-(ra / 1.2) ** 2) + 1e-3; wb = al * np.exp(-(rb / 1.2) ** 2) + 1e-3
    return inv((IA * wa + IB * wb) / (wa + wb)).astype(np.float32), (sample(na, xa) / (b - a) - sample(pb, xb) / (b - a)) / 2


def motion_blur(rgb, v, shutter=.5):
    m = np.linalg.norm(v, axis=-1).max() * shutter
    if m < .8:
        return rgb
    v = cv2.GaussianBlur(v, (0, 0), 3); n = int(min(15, 3 + m // 2 * 2)); g = grid(*rgb.shape[:2]); acc = 0
    for t in np.linspace(-.5, .5, n):
        acc = acc + sample(rgb, g + v * (t * shutter))
    return (acc / n).astype(np.float32)


def lens(x):
    """Veiling glare, soft bloom and a faint horizontal anamorphic streak, all in scene-linear light."""
    h, w = x.shape[:2]; s = cv2.resize(np.minimum(x, 24), (w // 4, h // 4), interpolation=cv2.INTER_AREA); b = 0
    for sig, k in ((3, .45), (9, .3), (28, .25)):
        b = b + cv2.GaussianBlur(s, (0, 0), sig) * k
    hot = np.maximum(s - 2.2, 0); st = cv2.GaussianBlur(hot, (0, 0), sigmaX=60, sigmaY=.8) * np.array([.55, .75, 1.25], np.float32)
    up = lambda q: cv2.resize(q, (w, h), interpolation=cv2.INTER_CUBIC)
    return np.maximum(x * .945 + up(b) * .055 + up(st) * .10, 0)


def agx():
    import bpy
    c = ocio.Config.CreateFromFile(os.path.join(bpy.utils.system_resource('DATAFILES'), 'colormanagement', 'config.ocio'))
    t = ocio.LookTransform() if False else ocio.DisplayViewTransform(src='Linear Rec.709', display='sRGB', view='AgX')
    return c.getProcessor(t).getDefaultCPUProcessor()


def smooth(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1); return u * u * (3 - 2 * u)


def grade(x, t, proc):
    wb = np.array([.955, 1.0, 1.065], np.float32) * smooth(4.5, 7, t) + (1 - smooth(4.5, 7, t)); x = lens(x * shots.exposure(t) * 1.16 * wb); h, w = x.shape[:2]; x = np.ascontiguousarray(x.astype(np.float32)); proc.applyRGB(x); x = np.clip(x, 0, 1)
    x = np.clip((x - .030) / .965, 0, 1); x = x + .92 * (x * x * (3 - 2 * x) - x)                      # film-print contrast
    y = (x * np.array([.2126, .7152, .0722], np.float32)).sum(-1, keepdims=True); sh, hl = 1 - smooth(.0, .45, y), smooth(.45, 1., y)
    x = y + (x - y) * 1.13; x = x + sh * np.array([-.010, -.001, .013], np.float32) + hl * np.array([.010, .002, -.012], np.float32)
    gx, gy = np.meshgrid(np.linspace(-1, 1, w, dtype=np.float32), np.linspace(-1, 1, h, dtype=np.float32)); x = x * (1 - .20 * smooth(.55, 1.45, np.sqrt(gx ** 2 + gy ** 2)))[..., None]
    f = min(1.0, t / .55) * min(1.0, max(0.0, (30.0 - t) / .38))        # fade from and to black
    return np.clip(x, 0, 1) * (f * f * (3 - 2 * f))


def compose(d, f, proc):
    """Frame f of the film, including the soft dissolves between takes (done in scene light)."""
    t = f / FPS; on = [k for k, (a, b, _) in shots.TAKES.items() if a <= t < b or (k == 'D' and t >= a)]; ims = []
    for k in on:
        rgb, v = frame(d, k, f); ims.append(motion_blur(rgb, v))
    if len(ims) == 2:
        a, b = next((a, b) for p, q, a, b in shots.FADES if {p, q} == set(on)); u = smooth(a, b, t); order = [on.index(next(p for p, q, *_ in shots.FADES if {p, q} == set(on)))]; i = order[0]
        x = inv(tm(ims[i]) * (1 - u) + tm(ims[1 - i]) * u)
    else:
        x = ims[0]
    return grade(x, t, proc)


def finish(x, W, H, f):
    if x.shape[1] != W:
        x = cv2.resize(x.astype(np.float32), (W, H), interpolation=cv2.INTER_LANCZOS4); k = W / 1920
        x = x + .55 * (x - cv2.GaussianBlur(x, (0, 0), .62 * k)) + .16 * (x - cv2.GaussianBlur(x, (0, 0), 1.9 * k))
    r = np.random.default_rng(f); g = r.standard_normal((H // 2, W // 2), np.float32) if W > 1920 else r.standard_normal((H, W), np.float32); g = cv2.GaussianBlur(cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR), (0, 0), .6)
    y = x.mean(-1); g = g * (.0095 * (1 - .65 * y))                      # fine 65 mm grain, also keeps skies free of banding
    return (np.clip(x + g[..., None], 0, 1) * 65535 + .5).astype(np.uint16)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('frames'); p.add_argument('out'); p.add_argument('--range', default='0:720'); p.add_argument('--size', default='3840x2160'); p.add_argument('--audio'); p.add_argument('--crf', default='17'); p.add_argument('--preset', default='medium'); p.add_argument('--stills', default=''); p.add_argument('--pix', default='yuv420p')
    a = p.parse_args(); W, H = map(int, a.size.split('x')); proc = agx(); cv2.setNumThreads(2)
    if a.stills:
        for f in map(int, a.stills.split(',')):
            cv2.imwrite(f'{a.out}_{f:04d}.jpg', (finish(compose(a.frames, f, proc), W, H, f) >> 8).astype(np.uint8)[..., ::-1], [1, 93])
        sys.exit()
    f0, f1 = map(int, a.range.split(':')); cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-s', a.size, '-r', str(FPS), '-i', '-'] + (['-i', a.audio] if a.audio else [])
    cmd += ['-c:v', 'libx264', '-preset', a.preset, '-crf', a.crf, '-pix_fmt', a.pix, '-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709'] + (['-c:a', 'aac', '-b:a', '320k'] if a.audio else []) + ['-movflags', '+faststart', a.out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(f0, f1):
        ff.stdin.write(finish(compose(a.frames, f, proc), W, H, f).tobytes())
        if f % 24 == 0:
            print('post', f, flush=True)
    ff.stdin.close(); sys.exit(ff.wait())
