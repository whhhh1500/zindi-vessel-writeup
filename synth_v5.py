"""v5 vessel component from REAL VTUAD passages (see vtuad_bands.py).
Each synthetic passage = one VTUAD clip's minute x 1/3-octave band matrix, with a modified time
trajectory (stretch + random placement in the 15-min window, edge taper outside the clip),
mild spectral tilt / band jitter, then rescaled to the exact target share by synth.make()."""
import numpy as np, synth
T, B = 15, 25
_P = None
def load(path="data/vtuad/passages.npz"):
    global _P
    z = np.load(path); keys = sorted([k for k in z.files if k.startswith("arr_")], key=lambda k: int(k[4:]))
    _P = [z[k] for k in keys]; return _P

PAR = dict(smin=0.7, smax=3.0, dmin=1.0, dmax=6.0, tilt=3.0)
def vessel_energy(n, rng, bg_db, idx=None):
    P = _P; out = np.empty((n, T, B)); x = np.log10(synth.F / 500)
    ids = rng.integers(0, len(P), n) if idx is None else idx[rng.integers(0, len(idx), n)]
    s = np.exp(rng.uniform(np.log(PAR["smin"]), np.log(PAR["smax"]), n))
    dec = rng.uniform(PAR["dmin"], PAR["dmax"], n)
    for i in range(n):
        p = P[ids[i]]; m = len(p)
        span = (m - 1) * s[i]                                   # clip length in window minutes
        t0 = rng.uniform(-span * 0.7, T - 1 - span * 0.3)       # clip must overlap window
        u = (np.arange(T) - t0) / s[i]
        uc = np.clip(u, 0, m - 1); j = np.floor(uc).astype(int); j1 = np.minimum(j + 1, m - 1); w = (uc - j)[:, None]
        D = (1 - w) * p[j] + w * p[j1]
        D -= dec[i] * np.abs(u - uc)[:, None]                   # taper outside the recorded interval
        D += rng.normal(0, PAR["tilt"]) * x + rng.normal(0, 1.5, B)
        out[i] = D
    E = 10 ** ((out - out.max((1, 2), keepdims=True)) / 10)
    return E / E.sum((1, 2), keepdims=True) * (10 ** (bg_db / 10)).sum((1, 2), keepdims=True)
