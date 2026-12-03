import numpy as np
def feats(X):
    """X: (n,15,25) dB with NaN. Per-band temporal stats + window-level excess-energy shares."""
    n = len(X); t = np.arange(15.0)
    q = np.nanpercentile(X, [0, 10, 25, 50, 75, 100], axis=1)          # (6,n,25)
    f = [q[i] for i in range(6)], 
    out = list(q) + [q[5] - q[0], q[5] - q[3], np.nanstd(X, 1)]
    # quadratic fit per band (CPA curvature): use valid minutes
    W = np.isfinite(X); Xz = np.nan_to_num(X - np.nanmean(X, 1, keepdims=True))
    tc = (t - 7)[None, :, None]
    out += [(Xz * tc * W).sum(1) / np.maximum((tc**2 * W).sum(1), 1),
            (Xz * (tc**2 - 18.7) * W).sum(1) / np.maximum(((tc**2 - 18.7)**2 * W).sum(1), 1)]
    E = np.where(W, 10 ** (np.nan_to_num(X) / 10), 0); Et = E.sum((1, 2))
    g = []
    for qq in [0, 10, 20, 30, 50]:
        bgq = 10 ** (np.nanpercentile(X, qq, axis=1) / 10)[:, None, :]
        g.append(np.clip(E - bgq * W, 0, None).sum((1, 2)) / Et)
    # broadband temporal profile: total-energy per minute normalized
    Em = E.sum(2); Em = Em / np.maximum(Em.max(1, keepdims=True), 1e-30)
    lo, hi = E[:, :, :10].sum((1, 2)), E[:, :, 15:].sum((1, 2))
    g += [np.log10(lo / np.maximum(hi, 1e-30)), W.mean((1, 2))]
    A = np.concatenate([o.reshape(n, -1) for o in out] + [np.stack(g, 1), np.log10(np.maximum(Em, 1e-6)),
                       np.sort(np.log10(np.maximum(Em, 1e-6)), 1)], 1)
    return A.astype(np.float32)
