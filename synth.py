"""Synthetic labelled windows: background (15x25 dB) + controlled vessel passage.
share = added vessel linear energy / total mixture linear energy over valid cells.
Background source: parametric ocean-noise generator (fallback, used until the official
South_African_Real_Acoustics.zip is available; then swap in real 15-min backgrounds).
No test inputs are used here."""
import numpy as np
F = 10.0 ** (1.5 + 0.1 * np.arange(25))   # band centres 31.6 .. 7943 Hz
T, B = 15, 25

def parametric_background(n, rng):
    # base spectrum: overall level + spectral slope (dB/decade) + smooth band wiggle
    lvl = rng.normal(80, 11, n)[:, None]
    slope = rng.normal(-6, 5, n)[:, None]
    x = np.log10(F / 500.0)[None, :]
    wig = np.cumsum(rng.normal(0, 1.2, (n, B)), 1); wig -= wig.mean(1, keepdims=True)
    base = lvl + slope * x + wig
    # temporal fluctuation: AR(1) per band, partially shared across bands
    rho = rng.uniform(0.3, 0.95, n)[:, None]
    sig = rng.uniform(1.0, 7.0, n)[:, None]
    out = np.empty((n, T, B))
    e = np.zeros((n, B))
    for t in range(T):
        com = rng.normal(0, 1, (n, 1)); ind = rng.normal(0, 1, (n, B))
        hf = np.clip(x + 1.5, 0, None) / 1.7            # more variability at high freq
        e = rho * e + np.sqrt(1 - rho**2) * sig * (0.6 * com + 0.8 * ind) * (0.6 + 0.8 * hf)
        out[:, t] = base + e
    # natural transients (unlabelled): broadband/HF bursts, and unlabelled natural vessels
    burst = rng.random((n, T)) < 0.06
    out += burst[:, :, None] * rng.uniform(3, 15, (n, T, 1)) * (0.3 + hf[None, None, :] if False else 1)
    nat = rng.random(n) < 0.3
    if nat.any():
        out[nat] = 10 * np.log10(10 ** (out[nat] / 10) + vessel_energy(nat.sum(), rng, out[nat]) * 10 ** rng.uniform(-1.5, 0.3, (nat.sum(), 1, 1)))
    return out

def vessel_energy(n, rng, bg_db):
    """Linear energy of a vessel passage (n,T,B), scaled to ~ bg energy (caller rescales)."""
    t = np.arange(T)[None, :]
    tc = rng.uniform(-4, T + 3, (n, 1))                 # CPA may be outside window
    w = rng.uniform(1.0, 8.0, (n, 1))                   # passage width (minutes)
    r = np.sqrt(1 + ((t - tc) / w) ** 2)                # range ~ sqrt(d^2 + v^2 t^2)
    tp = r ** -rng.uniform(1.5, 2.5, (n, 1))            # spreading loss
    # spectrum: low-frequency heavy, peak 50-300 Hz, roll-off above
    fp = 10 ** rng.uniform(1.6, 2.6, (n, 1)); roll = rng.uniform(8, 25, (n, 1))
    lf = np.log10(F[None, :] / fp)
    spec_db = -roll * np.clip(lf, 0, None) - rng.uniform(0, 8, (n, 1)) * np.clip(-lf, 0, None)
    spec_db = spec_db + rng.normal(0, 2, (n, B))        # tonal-ish irregularity
    # frequency-dependent absorption grows with range -> HF fades faster away from CPA
    absorb = rng.uniform(0, 3, (n, 1, 1)) * (r[:, :, None] - 1) * (F[None, None, :] / 8000)
    E = tp[:, :, None] * 10 ** ((spec_db[:, None, :] - absorb * 10) / 10)
    E *= np.exp(rng.normal(0, 0.15, E.shape))           # minute-level jitter
    return E / E.sum((1, 2), keepdims=True) * (10 ** (bg_db / 10)).sum((1, 2), keepdims=True)

def sample_shares(n, rng, p0=0.4, a=0.457, b=1.65):
    s = rng.beta(a, b, n); s[rng.random(n) < p0] = 0.0
    return np.clip(s, 0, 0.98)

def apply_missing(X, rng):
    X = X.copy(); n = len(X)
    X[rng.random(n) < 0.42, 0, :] = np.nan
    X[rng.random(n) < 0.067, 14, :] = np.nan
    X[rng.random((n, T)) < 0.002] = np.nan
    return X

def make(n, seed=0, background=None):
    rng = np.random.default_rng(seed)
    bg = parametric_background(n, rng) if background is None else background
    X = apply_missing(bg, rng); valid = np.isfinite(X)
    s = sample_shares(n, rng)
    Ebg = np.where(valid, 10 ** (np.nan_to_num(X) / 10), 0)
    V = vessel_energy(n, rng, np.nan_to_num(bg)) * valid
    Vs = V.sum((1, 2)); Bs = Ebg.sum((1, 2))
    k = np.where(s > 0, s / (1 - s) * Bs / np.maximum(Vs, 1e-30), 0)  # exact target share
    M = Ebg + k[:, None, None] * V
    Xm = np.where(valid, 10 * np.log10(np.maximum(M, 1e-30)), np.nan)
    share = (k * Vs) / (k * Vs + Bs)
    return Xm, share
