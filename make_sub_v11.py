"""v11: per-window CPA template energy fit (no learning on Test).

Model: E[t,f] = B[f] + g * A(t; t0,w,p) * S[f], A is a CPA lobe
A(t) = (1 + ((t-t0)/w)^2)^(-p/2). B,g >= 0. share = ship energy / total energy.

Two spectrum modes, both selected on synthetic holdout (never on Test):
- free: S[f]=1 and each band has its own g[f] (then share uses sum_f g[f] A B-fit)
- vtuad: S is the mean VTUAD passage spectrum, one global g

Zero-ship decision: if the CPA fit does not beat a flat background by a margin
chosen on holdout (F-style residual ratio), predict 0.
"""
import json, sys, warnings
import numpy as np
import pandas as pd
try:
    import lightgbm  # noqa: F401  (kept out; this file is untrained)
except ImportError:
    lightgbm = None
warnings.filterwarnings("ignore")

import synth, synth_v5
import make_sub_v5 as v5mod
from make_sub_v5 import HOLD, pick, set_prior, build

T, B = 15, 25
TT = np.arange(T, dtype=float)


def load_test():
    te = pd.read_csv("data/Test.csv", dtype={"ID": str})
    X = te[[c for c in te.columns if c != "ID"]].to_numpy(float).reshape(-1, T, B)
    return te, X


def energy(X):
    W = np.isfinite(X)
    E = np.where(W, 10.0 ** (np.nan_to_num(X) / 10.0), 0.0)
    return E, W


def mean_vtuad_spec():
    P = synth_v5.load()
    acc = np.zeros(B)
    for p in P:
        e = 10.0 ** (p / 10.0)
        acc += e.mean(0)
    s = acc / acc.sum()
    return s


def cpa(t0, w, p):
    return (1.0 + ((TT - t0) / max(float(w), 0.25)) ** 2) ** (-p / 2.0)


def fit_two(y, A, w):
    """Weighted least squares y ≈ b + g A, then clip b,g >= 0. Returns b,g,resid_ss,null_ss."""
    m = w > 0
    if m.sum() < 3:
        return 0.0, 0.0, 0.0, 0.0
    yw, Aw, ww = y[m], A[m], w[m]
    sw = ww.sum()
    ybar = yw @ ww / sw
    Abar = Aw @ ww / sw
    Ac, yc = Aw - Abar, yw - ybar
    den = (ww * Ac * Ac).sum()
    g = (ww * Ac * yc).sum() / den if den > 1e-18 else 0.0
    b = ybar - g * Abar
    if g < 0:
        g = 0.0
        b = ybar
    if b < 0:
        # retry through origin: y ≈ g A, g>=0
        den2 = (ww * Aw * Aw).sum()
        g = max((ww * Aw * yw).sum() / den2 if den2 > 1e-18 else 0.0, 0.0)
        b = 0.0
    pred = b + g * A
    resid = ((y - pred) ** 2 * w).sum()
    null = ((y - ybar) ** 2 * w).sum() if g > 0 else ((y - ybar) ** 2 * w).sum()
    # if we forced g=0, null==resid
    return float(b), float(g), float(resid), float(((y - ybar) ** 2 * w).sum())


GRID = dict(
    t0=np.linspace(0, 14, 15),
    w=np.array([0.8, 1.2, 1.8, 2.5, 3.5, 5.0, 7.5]),
    p=np.array([1.5, 2.0, 2.5, 3.5]),
)


def fit_one(X, S=None, grid=GRID):
    """Return share, score (1 - resid/null), and param dict."""
    E, W = energy(X[None, ...])
    E, W = E[0], W[0]
    tot = E.sum()
    if tot <= 0:
        return 0.0, 0.0, {}
    # broadband weights: energy itself, but only minutes with at least 8 finite bands
    wm = (W.sum(1) >= 8).astype(float)
    yb = E.sum(1)
    best = None
    for t0 in grid["t0"]:
        for w in grid["w"]:
            for p in grid["p"]:
                A = cpa(t0, w, p)
                b, g, resid, null = fit_two(yb, A, wm)
                # modest complexity penalty so very sharp lobes need a real improvement
                key = resid / max(null, 1e-30)
                if best is None or key < best[0]:
                    best = (key, t0, w, p, b, g, resid, null, A)
    key, t0, w, p, b, g, resid, null, A = best
    if S is None:
        # free per-band gains, envelope locked
        ship = 0.0
        rsum = 0.0
        nsum = 0.0
        for f in range(B):
            wf = W[:, f].astype(float)
            _, gf, r, n = fit_two(E[:, f], A, wf)
            ship += (gf * A * wf).sum()
            rsum += r
            nsum += n
        share = float(np.clip(ship / tot, 0, 1))
        score = 1.0 - rsum / max(nsum, 1e-30)
    else:
        # one gain: project residual-from-band-baseline onto A * S
        # first estimate B[f] as the intercept of E[:,f] vs A
        num = 0.0
        den = 0.0
        ship = 0.0
        rsum = 0.0
        nsum = 0.0
        tmpl = A[:, None] * S[None, :]
        # global g against leftover after per-band intercept (no ship)
        Bf = []
        for f in range(B):
            wf = W[:, f].astype(float)
            sw = wf.sum()
            Bf.append((E[:, f] * wf).sum() / sw if sw else 0.0)
        Bf = np.array(Bf)
        # refine: E - B0 ≈ g * tmpl, but B0 overestimates if a ship is present.
        # Use minutes where A is in the bottom 40% as background anchors.
        anchor = A <= np.quantile(A, 0.4)
        Bf = []
        for f in range(B):
            wf = W[:, f] & anchor
            Bf.append(np.median(E[wf, f]) if wf.sum() else 0.0)
        Bf = np.array(Bf)
        R = np.clip(E - Bf[None, :], 0, None) * W
        den = (R * 0 + tmpl * tmpl * W).sum()
        num = (R * tmpl).sum()
        g = max(num / den if den > 1e-30 else 0.0, 0.0)
        ship = (g * tmpl * W).sum()
        pred = Bf[None, :] + g * tmpl
        rsum = ((E - pred) ** 2 * W).sum()
        nsum = ((E - E.mean()) ** 2 * W).sum()
        share = float(np.clip(ship / tot, 0, 1))
        score = 1.0 - rsum / max(nsum, 1e-30)
    return share, float(score), dict(t0=float(t0), w=float(w), p=float(p), resid_ratio=float(key))


def apply_zero(share, score, thr):
    return np.where(score >= thr, share, 0.0)


def rmse1(p, y):
    return round(1 - float(np.sqrt(np.mean((np.clip(p, 0, 1) - y) ** 2))), 4)


def shrink_grid(p, y):
    best = None
    for c in np.round(np.arange(0.05, 0.26, 0.02), 2):
        for a in np.round(np.arange(0, 1.21, 0.1), 2):
            sc = rmse1(c + a * (p - c), y)
            if best is None or sc > best[0]:
                best = (sc, float(c), float(a))
    return best


def infer_batch(X, S=None, grid=GRID):
    sh = np.zeros(len(X))
    sc = np.zeros(len(X))
    for i, x in enumerate(X):
        sh[i], sc[i], _ = fit_one(x, S=S, grid=grid)
        if (i + 1) % 500 == 0:
            print(f"  fitted {i+1}/{len(X)}", flush=True)
    return sh, sc


if __name__ == "__main__":
    P5 = synth_v5.load()
    cal = json.load(open("subs/v5_calib.json"))["best"]
    synth_v5.PAR.update({k: cal[k] for k in ("smin", "smax", "dmin", "dmax")})
    set_prior(cal["p0"])
    S = mean_vtuad_spec()
    print("vtuad clips", len(P5), "spec", np.round(S, 4).tolist(), flush=True)

    # modest holdout: unseen sites + unseen clips, plus parametric-vessel cross-generator
    rs = np.random.default_rng(7)
    perm = rs.permutation(len(P5))
    hc, tc = perm[: len(P5) // 4], perm[len(P5) // 4 :]
    Xva, yva = build(HOLD, 2000, 31, hc, "vtuad")
    Xx, yx = build(HOLD, 2000, 32, hc, "param")
    print("holdout built", Xva.shape, "zero_frac", float((yva == 0).mean()), flush=True)

    results = {}
    for name, Smode in (("free", None), ("vtuad", S)):
        print("fitting", name, "holdout", flush=True)
        sh, sc = infer_batch(Xva, Smode)
        sx, scx = infer_batch(Xx, Smode)
        # threshold on score for zeros, chosen on holdout
        best_t = None
        for thr in np.round(np.arange(0.0, 0.51, 0.05), 2):
            p = np.where(sc >= thr, sh, 0.0)
            s = rmse1(p, yva)
            if best_t is None or s > best_t[0]:
                best_t = (s, float(thr), float(p.mean()), float((p == 0).mean()))
        p_va = np.where(sc >= best_t[1], sh, 0.0)
        p_x = np.where(scx >= best_t[1], sx, 0.0)
        rec = dict(
            mode=name,
            holdout=rmse1(p_va, yva),
            holdout_raw=rmse1(sh, yva),
            holdout_const013=rmse1(0.13, yva),
            cross_param=rmse1(p_x, yx),
            cross_raw=rmse1(sx, yx),
            thr=best_t[1],
            shrink_holdout=shrink_grid(p_va, yva),
            shrink_cross=shrink_grid(p_x, yx),
            shrink_pooled=shrink_grid(np.r_[p_va, p_x], np.r_[yva, yx]),
            pred_mean=round(float(p_va.mean()), 4),
            pred_std=round(float(p_va.std()), 4),
            rho=round(float(np.corrcoef(p_va, yva)[0, 1]), 4),
        )
        print(json.dumps(rec), flush=True)
        results[name] = rec
        results[name]["_p_va"] = p_va
        results[name]["_sh"] = sh
        results[name]["_sc"] = sc

    # pick the mode with better pooled shrink score, fallback to holdout
    def score_of(r):
        return r["shrink_pooled"][0]

    winner = max(results, key=lambda k: score_of(results[k]))
    print("winner", winner, flush=True)

    te, Xte = load_test()
    Smode = None if winner == "free" else S
    thr = results[winner]["thr"]
    print("fitting test", len(Xte), flush=True)
    sh_t, sc_t = infer_batch(Xte, Smode)
    pt = np.clip(np.where(sc_t >= thr, sh_t, 0.0), 0, 1)
    _, c, a = results[winner]["shrink_pooled"]
    ps = np.clip(c + a * (pt - c), 0, 1)
    # also a prior-recentered version like v5_rc (mean 0.13, slope from cross shrink a)
    a_cross = results[winner]["shrink_cross"][2]
    pr = np.clip(0.13 + a_cross * (pt - pt.mean()), 0, 1)

    sub = pd.read_csv("data/sample_submission.csv", dtype={"ID": str})
    out = {
        "winner": winner,
        "holdout": {k: {kk: vv for kk, vv in rec.items() if not kk.startswith("_")} for k, rec in results.items()},
        "test_mean_raw": round(float(pt.mean()), 4),
        "test_std_raw": round(float(pt.std()), 4),
        "test_zero_frac": round(float((pt < 0.02).mean()), 3),
        "test_mean_shrunk": round(float(ps.mean()), 4),
        "test_mean_rc": round(float(pr.mean()), 4),
        "test_std_rc": round(float(pr.std()), 4),
        "thr": thr,
        "shrink_c": c,
        "shrink_a": a,
        "rc_a": a_cross,
    }
    for tag, q in (("", pt), ("_shrunk", ps), ("_rc", pr)):
        o = sub[["ID"]].merge(
            pd.DataFrame({"ID": te.ID, "share_added_vessel": q, "score_added_vessel": q}),
            on="ID",
            how="left",
        )
        assert o.notna().all().all() and len(o) == len(sub)
        o.to_csv(f"subs/v11_{winner}{tag}.csv", index=False)
    json.dump(out, open("subs/v11.json", "w"), indent=2)
    print(json.dumps(out), flush=True)
