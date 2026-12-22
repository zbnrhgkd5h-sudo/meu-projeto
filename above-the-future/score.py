"""Original score and sound design for ABOVE THE FUTURE. 96 BPM: every 5-second story beat is exactly two bars."""
import sys, wave
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve

SR, DUR = 48000, 30.0; N = int(SR * DUR); BEAT = 60 / 96; BAR = 4 * BEAT; rng = np.random.default_rng(2035); TAU = 2 * np.pi
dry, wet = np.zeros((2, N + SR * 5)), np.zeros((2, N + SR * 5)); duck = np.ones(N + SR * 5)
hz = lambda m: 440 * 2 ** ((np.asarray(m, float) - 69) / 12); T = lambda n: np.arange(n) / SR


def filt(x, f, kind='low', order=2):
    return sosfilt(butter(order, f, kind, fs=SR, output='sos'), x)


def add(x, t, g=1.0, pan=0.0, send=0.3, sc=False):
    """x mono or (2,n); pan -1..1; send = reverb amount; sc = ducks under the kick."""
    i = int(t * SR); x = np.atleast_2d(x); x = np.vstack([x[0] * np.cos((pan + 1) * np.pi / 4), x[0] * np.sin((pan + 1) * np.pi / 4)]) * 1.2 if len(x) == 1 else x
    if i < 0:
        x = x[:, -i:]; i = 0
    x = x[:, :dry.shape[1] - i] * g; x = x * duck[i:i + x.shape[1]] if sc else x; dry[:, i:i + x.shape[1]] += x * (1 - send * .4); wet[:, i:i + x.shape[1]] += x * send


def saw(f, n, ph=0.0):
    p = np.cumsum(np.broadcast_to(f, n) / SR) + ph; dt = np.broadcast_to(f, n) / SR; p = p % 1.0; y = 2 * p - 1
    a = p < dt; q = p[a] / dt[a]; y[a] -= q + q - q * q - 1; b = p > 1 - dt; q = (p[b] - 1) / dt[b]; y[b] -= q * q + q + q + 1; return y


def adsr(n, a, r, curve=1.0):
    t = T(n); L = n / SR; return np.clip(t / a, 0, 1) ** curve * np.clip((L - t) / r, 0, 1) ** 1.3


def pad(notes, L, dark=420, bright=2600, open_=(0.2, 0.6), a=.9, r=1.2):
    """Analogue-style stack: detuned saws with drift, filter opening over the note."""
    n = int(L * SR); o = np.zeros((2, n)); t = T(n)
    for m in notes:
        for k, d in enumerate((-.11, -.045, .0, .05, .10)):
            f = hz(m + d + .018 * np.sin(TAU * (.11 + .05 * k) * t + rng.uniform(0, 6))); v = saw(f, n, rng.random()); p = (k - 2) / 2.4; o[0] += v * (1 - max(p, 0)); o[1] += v * (1 + min(p, 0))
    o /= len(notes) * 3.2; w = np.interp(t / L, (0, .7, 1), (open_[0], open_[1], open_[0])); lo, hi = filt(o, dark, order=4), filt(o, bright, order=2); return (lo * (1 - w) * 1.5 + hi * w) * adsr(n, a, r)


def strings(m, L, a=.55, r=.9, bright=4200, vib=.16):
    n = int(L * SR); t = T(n); o = np.zeros((2, n)); depth = vib * np.clip(t / 1.1, 0, 1)
    for k in range(9):
        f = hz(m + rng.normal(0, .055) + depth * np.sin(TAU * rng.uniform(5.0, 5.9) * t + rng.uniform(0, 6)) + .03 * np.sin(TAU * rng.uniform(.2, .7) * t)); v = saw(f, n, rng.random()); p = rng.uniform(-.9, .9); o[0] += v * (1 - max(p, 0)); o[1] += v * (1 + min(p, 0))
    o = filt(filt(o / 6, bright), 180, 'high'); body = filt(o, (900, 1700), 'band', 1) * .5; bow = filt(rng.standard_normal((2, n)), (2500, 7000), 'band', 1) * .012; sw = .72 + .28 * np.sin(np.pi * np.clip(t / L, 0, 1)); return (o + body + bow) * adsr(n, a, r) * sw


def pluck(m, L=.42, cut=2400):
    n = int(L * SR); t = T(n); x = saw(hz(m), n, rng.random()) + .6 * saw(hz(m + .07), n, rng.random()) + .5 * np.sign(np.sin(TAU * hz(m - 12) * t)); e = np.exp(-t * 11); return (filt(x, cut, order=2) * e * .55 + filt(x, 500, order=2) * np.exp(-t * 5) * .5) * np.clip(t / .002, 0, 1) * np.clip((L - t) / .03, 0, 1)


def bass(m, L, drive=1.4):
    n = int(L * SR); t = T(n); x = np.sin(TAU * hz(m) * t) + .35 * filt(saw(hz(m), n) + saw(hz(m + .06), n), 260, order=4); return np.tanh(x * drive) / drive * np.clip(t / .012, 0, 1) * np.clip((L - t) / .06, 0, 1)


def kick(g=1.0, soft=False):
    n = int(.5 * SR); t = T(n); f = 43 + (70 if soft else 130) * np.exp(-t * 34); x = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t * 7.5); c = filt(rng.standard_normal(n), 2500, 'high') * np.exp(-t * 300) * (.05 if soft else .22); return np.tanh((x + c) * 1.5) * g


def taiko(m=36, L=1.6):
    n = int(L * SR); t = T(n); f = hz(m) * (1 + .5 * np.exp(-t * 28)); x = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t * 4.2) + .4 * np.sin(TAU * np.cumsum(f * 1.59) / SR) * np.exp(-t * 9); return np.tanh((x + filt(rng.standard_normal(n), (150, 1800), 'band') * np.exp(-t * 32) * .6) * 1.3)


def hat(L=.05, op=False):
    n = int((.26 if op else L) * SR); return filt(rng.standard_normal(n), 8500, 'high') * np.exp(-T(n) * (15 if op else 75)) * .5


def sweep(L, f0, f1, peak=.7, q=.9, shape=2.0):
    """Noise whoosh with a moving band, built in overlapping windows, slowly crossing the stereo field."""
    n = int(L * SR); w = 2048; h = w // 2; win = np.hanning(w); src = rng.standard_normal((2, n + 2 * w)); o = np.zeros((2, n + 2 * w)); F = np.fft.rfftfreq(w, 1 / SR)
    for i in range(0, n + w, h):
        u = min(1, i / n); fc = f0 * (f1 / f0) ** u; H = np.exp(-(np.log(np.maximum(F, 1) / fc) / q) ** 2); o[:, i:i + w] += np.fft.irfft(np.fft.rfft(src[:, i:i + w] * win) * H, w)
    o = o[:, :n]; u = np.linspace(0, 1, n); e = np.where(u < peak, (u / peak) ** shape, ((1 - u) / (1 - peak)) ** 1.6); pn = np.sin((u - .5) * 2.2) * .5; o = o * e; o[0] *= 1 - pn; o[1] *= 1 + pn; return o / (np.abs(o).max() + 1e-9)


def shimmer(notes, L=2.6):
    n = int(L * SR); t = T(n); o = np.zeros((2, n))
    for m in notes:
        for k in range(3):
            d = rng.uniform(0, .35); p = rng.uniform(-1, 1); x = np.sin(TAU * hz(m + 12 * k) * t + rng.uniform(0, 6)) * np.exp(-np.maximum(t - d, 0) * (2.2 + k)) * np.clip((t - d) / .01, 0, 1) / (1 + k); o[0] += x * (1 - p) / 2; o[1] += x * (1 + p) / 2
    return o / len(notes)


def impact(L=4.0, m=26):
    n = int(L * SR); t = T(n); f = hz(m) * (1 + 1.6 * np.exp(-t * 16)); x = np.tanh(np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t * 1.25) * 1.9); c = filt(rng.standard_normal((2, n)), 1800, 'high') * np.exp(-t * 3.2) * .11 + filt(rng.standard_normal((2, n)), (90, 900), 'band') * np.exp(-t * 7) * .5; return np.vstack([x, x]) + c


# ---------------------------------------------------------------- harmony (one entry per bar; bar 11 splits)
#        start  len   root  pad voicing              strings (low, mid, high line)
CH = [(0.0, 5.0, 26, (50, 57, 62, 64), None), (5.0, 2.5, 26, (50, 57, 62, 65), None), (7.5, 2.5, 34, (46, 53, 62, 65), (62, 69)),
      (10.0, 2.5, 29, (45, 53, 60, 65), (65, 72)), (12.5, 2.5, 36, (43, 52, 60, 64), (64, 72)), (15.0, 2.5, 31, (46, 50, 58, 65), (62, 70)), (17.5, 2.5, 34, (46, 53, 62, 65), (65, 74)),
      (20.0, 2.5, 26, (45, 53, 62, 65), (69, 77)), (22.5, 2.5, 29, (45, 53, 60, 67), (72, 79)), (25.0, 1.25, 34, (46, 53, 62, 65), (74, 77)), (26.25, 1.25, 36, (48, 55, 60, 64), (76, 79)), (27.5, 2.5, 26, (50, 57, 62, 66), (78, 81))]
chord = lambda t: next(c for c in reversed(CH) if t >= c[0] - 1e-6)
kicks = [(b * BEAT, .42, True) for b in range(8, 16)] + [(b * BEAT, .72 if b < 32 else .88, False) for b in range(16, 44)]
for t, g, s in kicks:
    i = int(t * SR); n = int(.36 * SR); duck[i:i + n] = np.minimum(duck[i:i + n], 1 - (.30 if s else .52) * np.exp(-T(n) * 9))
for t, g, s in kicks:
    add(kick(g, s), t, .46, send=.04)
for st, L, root, v, sv in CH:
    k = st / 30; add(pad(v, L + 1.3, 380 + 500 * k, 1700 + 2600 * k, (.12 + .25 * k, .45 + .5 * k), .9 if L > 2 else .35), st - .12 if st else 0, np.interp(st, (0, 5, 10, 20, 27.5), (.30, .30, .36, .44, .52)), send=.45, sc=True)
    if sv:
        for j, m in enumerate(sv):
            add(strings(m, L + .8, .5 if L > 2 else .22, .8, 3000 + 2600 * k), max(0, st - .10), (.15, .165)[j] * (.55 + 1.0 * k), send=.55, sc=st < 25)
        add(strings(v[0], L + .7, .45, .8, 1900, .08), st - .08, .17, send=.4)
        if st >= 20:
            add(strings(sv[1] + 12, L + .6, .4, .7, 7000), st - .05, .040 + .02 * (st >= 25), send=.7)
# deep drone and first heartbeat under the flight
n = int(5.6 * SR); t = T(n); add(np.vstack([np.sin(TAU * 36.7 * t), np.sin(TAU * 36.95 * t)]) * adsr(n, 2.2, 1.2), 0, .085, send=.1)
for q, g in ((0.0, .20), (2.5, .30), (3.75, .24)):
    add(taiko(31, 2.2), q, g, send=.7)
# electronic pulse: sixteenths that slowly open, with ping-pong echoes
for s in range(int(27.5 / (BEAT / 4))):
    tt = s * BEAT / 4
    if tt < 1.25:
        continue
    st, L, root, v, sv = chord(tt); pat = (0, 2, 1, 3, 2, 0, 3, 1, 0, 3, 2, 1, 3, 2, 1, 2); m = v[pat[s % 16]] + 12 * (1 + (s % 8 in (3, 6) and tt > 10)); g = np.interp(tt, (1.2, 5, 10, 20, 25, 27.4), (.03, .085, .13, .15, .18, .20)) * (1.0 if s % 4 == 0 else .72); cut = np.interp(tt, (0, 5, 15, 25, 27.5), (650, 1300, 2300, 3800, 6000)); x = pluck(m, .42, cut); p = .55 * (-1) ** s
    add(x, tt, g, p, .25, True); add(filt(x, 1800), tt + BEAT * .75, g * .38, -p, .4, True); add(filt(x, 1200), tt + BEAT * 1.5, g * .18, p, .5, True)
# bass line
for b in np.arange(8, 44, .5):
    tt = b * BEAT; r = chord(tt)[2]; r = r + 12 if r < 28 and b % 2 == 1.5 else r; on = b % 1 == .5 or b % 4 == 0
    if on:
        add(bass(r + 12 if r < 30 else r, BEAT * .46), tt, (.13 if tt < 10 else .20), send=.02, sc=True)
add(bass(26, 2.4, 1.2) * np.exp(-T(int(2.4 * SR)) * .7), 27.5, .24)
for b in np.arange(16, 44, .25):                                        # hats and air
    tt = b * BEAT; f = b % 1; g = {0: .0, .25: .05, .5: .13, .75: .06}[f] * np.interp(tt, (10, 15, 25), (.55, .8, 1.0)); add(hat(), tt, g, .25 if f == .25 else -.2, .12)
    if f == .5 and b % 4 == 3.5:
        add(hat(op=True), tt, .07, .1, .3)
for b in range(17, 44, 2):
    n = int(.3 * SR); add(filt(rng.standard_normal((2, n)), (1100, 5200), 'band') * np.exp(-T(n) * 17), b * BEAT, .055 if b < 32 else .08, send=.5)
for q in (10, 15, 20, 25):
    add(taiko(33), q, .36, send=.6); add(taiko(38), q + 2 * BEAT + BEAT / 2, .15, .3, .6)
for i, q in enumerate(np.arange(25, 27.5, BEAT / 2)):                   # percussion climb into the final chord
    add(taiko(33 + i, 1.0), q, .12 + .028 * i, (-1) ** i * .35, .5)
# transitions and foley
add(sweep(3.4, 160, 1500, .86, 1.0, 2.4), 2.35, .16, send=.3)           # rush toward the facade
add(sweep(1.0, 5200, 700, .22, .7, 1.0), 5.28, .20, send=.6); add(shimmer((86, 90, 93, 98), 3.0), 5.34, .075, send=.8)      # through the glass
for q in (9.55, 14.6, 17.25, 19.6):
    add(sweep(1.5, 300, 3400, .62, .8), q - .35, .075, send=.6)
add(shimmer((81, 88, 93), 2.4), 15.05, .035, send=.8); add(shimmer((88, 93, 100), 2.4), 17.6, .035, send=.8)
add(sweep(4.6, 220, 7500, .97, .9, 2.6), 22.9, .15, send=.35)
add(impact(3.8, 26), 27.5, .40, send=.35); add(impact(2.4, 29), 5.42, .22, send=.5); add(impact(2.4, 26), 20.0, .24, send=.5); add(shimmer((78, 81, 86, 90, 93), 2.6), 27.52, .10, send=.9)
# ambience: wind at altitude (outside only) and the far hum of the city
n = N; t = T(n); gust = .55 + .45 * np.interp(t, np.arange(0, 31, .75), rng.random(42)); out = np.interp(t, (0, .5, 4.6, 5.7, 19.7, 20.8, 24, 28.6, 30), (0, 1, 1.25, .05, .05, .75, 1.0, .8, .3)); wind = filt(filt(rng.standard_normal((2, n)), (180, 900), 'band', 1), 1500); add(wind * gust * out, 0, .085, send=.1)
add(filt(rng.standard_normal((2, n)), (45, 170), 'band', 2) * np.interp(t, (0, 1, 5, 6, 20, 21, 30), (0, 1, 1, .25, .25, .8, .8)), 0, .06, send=0); w = filt(rng.standard_normal((2, n)), (700, 2600), 'band', 1) * np.interp(t, (0, 19.8, 20.6, 22.5, 24), (0, 0, 1, .7, 0)) * (.6 + .4 * np.sin(TAU * .55 * t + 1) * np.sin(TAU * .23 * t)); add(w, 0, .022, send=.2)
# hall
L = int(3.6 * SR); ir = rng.standard_normal((2, L)) * np.exp(-T(L) * 1.9) * np.clip(T(L) / .018, 0, 1); ir = filt(filt(ir, 5200, order=1), 160, 'high'); ir /= np.sqrt((ir ** 2).sum(1, keepdims=True))
rev = np.vstack([fftconvolve(wet[c], ir[c])[:dry.shape[1]] for c in (0, 1)]); m = (dry + rev * .62)[:, :N]; m = filt(m, 26, 'high'); m = m + .55 * filt(m, 3200, 'high', 1)      # air shelf
m *= 10 ** (np.interp(T(N), (0, 5, 10, 20, 25, 27.5, 30), (-4.5, -3.5, -2, -1, 0, 1.2, 1.2)) / 20) * np.interp(T(N), (0, .35, 28.9, 30), (0, 1, 1, 0)) ** 1.3; m = np.tanh(m / np.percentile(np.abs(m), 99.85) * .92); m *= .89 / np.abs(m).max()
with wave.open(sys.argv[1], 'wb') as f:
    f.setnchannels(2); f.setsampwidth(3); f.setframerate(SR); q = np.ascontiguousarray((m.T * 8388607).astype("<i4")); f.writeframes(np.ascontiguousarray(q.view(np.uint8).reshape(-1, 2, 4)[:, :, :3]).tobytes())
print('rms per 5 s (dB):', [round(20 * np.log10(np.sqrt((m[:, int(a * SR):int((a + 5) * SR)] ** 2).mean())), 1) for a in range(0, 30, 5)])
