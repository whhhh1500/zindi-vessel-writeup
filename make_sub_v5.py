"""v5: real SA backgrounds + REAL VTUAD vessel passages (synth_v5) -> LightGBM (shallow, v4-D params).
Holdout = unseen sites (5 St Croix + 13 Saldhana) AND unseen VTUAD clips. Also a cross-generator
holdout (v3 parametric vessels) as a domain-shift proxy. Shrinkage pred' = c + a(pred - c) chosen on holdout."""
import numpy as np, pandas as pd, warnings, sys, json
try:
    import lightgbm as lgb
except ImportError:
    lgb = None
warnings.filterwarnings("ignore")
import synth, synth_v5
from features import feats
X = M = HOLD = None

def _load_windows():
    """Lazy-load official windows so importing this module does not require the challenge data."""
    global X, M, HOLD
    if X is None:
        X = np.load("data/real_windows.npy", mmap_mode="r")
        M = pd.read_csv("data/real_windows_meta.csv")
        HOLD = M.site.str.match(r"^(5|13) ").to_numpy()
    return X, M, HOLD

try:
    _load_windows()
except FileNotFoundError:
    pass

_param_ve = synth.vessel_energy

def pick(mask, n, rng, cap_frac=0.35):
    _load_windows()
    idx = np.flatnonzero(mask); s = M.site.to_numpy()[idx]
    cnt = pd.Series(s).value_counts(); cap = cnt.sum() * cap_frac
    w = pd.Series(s).map(lambda k: min(cnt[k], cap) / cnt[k]).to_numpy(dtype=float, copy=True); w /= w.sum()
    bg = np.asarray(X[np.sort(rng.choice(idx, n, p=w))], float)[rng.permutation(n)]
    bg += rng.normal(0, 3, (n, 1, 1)); bg += rng.normal(0, 1.5, (n, 1, 1)) * np.log10(synth.F / 500)[None, None, :]
    return bg

def set_prior(p0, b=1.65, mean=0.13):
    a = b * (mean / (1 - p0)) / (1 - mean / (1 - p0))        # keep overall share mean ~0.13
    synth.sample_shares = lambda n, rng: (lambda s: np.clip(np.where(rng.random(n) < p0, 0, s), 0, .98))(rng.beta(a, b, n))

def build(mask, n, seed, clips=None, gen="vtuad"):
    rng = np.random.default_rng(seed + 100)
    if gen == "vtuad": synth.vessel_energy = lambda n_, r_, bg: synth_v5.vessel_energy(n_, r_, bg, idx=clips)
    elif gen == "param": synth.vessel_energy = _param_ve
    else:  # mix: half/half
        synth.vessel_energy = lambda n_, r_, bg: np.where((r_.random(n_) < .5)[:, None, None],
                               synth_v5.vessel_energy(n_, r_, bg, idx=clips), _param_ve(n_, r_, bg))
    return synth.make(n, seed=seed, background=pick(mask, n, rng))

def shrink_grid(p, y):
    best = None; tab = {}
    for c in np.round(np.arange(0.05, 0.26, 0.02), 2):
        for a in np.round(np.arange(0, 1.21, 0.1), 2):
            sc = 1 - np.sqrt(np.mean((np.clip(c + a * (p - c), 0, 1) - y) ** 2))
            if best is None or sc > best[0]: best = (round(float(sc), 4), float(c), float(a))
    return best

if __name__ == "__main__":
    _load_windows()
    V = sys.argv[1]; NJ = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    P5 = synth_v5.load(); rs = np.random.default_rng(7); perm = rs.permutation(len(P5))
    hc, tc = perm[: len(P5) // 4], perm[len(P5) // 4:]          # held-out VTUAD clips
    cal = json.load(open("subs/v5_calib.json"))["best"]
    if V in ("C", "M"):
        synth_v5.PAR.update({k: cal[k] for k in ("smin", "smax", "dmin", "dmax")}); p0 = cal["p0"]
    else: p0 = 0.4
    set_prior(p0); gen = "mix" if V == "M" else "vtuad"
    Xtr, ytr = build(~HOLD, 24000, 11, tc, gen); Xva, yva = build(HOLD, 6000, 12, hc, gen)
    Xx, yx = build(HOLD, 6000, 13, hc, "param")                 # cross-generator holdout
    Ftr, Fva, Fx = feats(Xtr), feats(Xva), feats(Xx); del Xtr
    Pm = dict(n_estimators=2000, learning_rate=0.05, num_leaves=15, subsample=0.8, subsample_freq=1,
              colsample_bytree=0.5, min_child_samples=200, n_jobs=NJ, verbose=-1)
    m = lgb.LGBMRegressor(**Pm).fit(Ftr, ytr, eval_set=[(Fva, yva)], callbacks=[lgb.early_stopping(100, verbose=False)])
    pv, px = np.clip(m.predict(Fva), 0, 1), np.clip(m.predict(Fx), 0, 1)
    r = lambda p, y: round(1 - float(np.sqrt(np.mean((p - y) ** 2))), 4)
    res = dict(variant=V, p0=p0, PAR=dict(synth_v5.PAR), n_clips=len(P5), best_iter=int(m.best_iteration_),
               holdout=r(pv, yva), holdout_const013=r(0.13, yva), cross_param=r(px, yx), cross_const013=r(0.13, yx),
               shrink_holdout=shrink_grid(pv, yva), shrink_cross=shrink_grid(px, yx),
               shrink_pooled=shrink_grid(np.r_[pv, px], np.r_[yva, yx]))
    print(json.dumps(res), flush=True)
    Xa, ya = build(np.ones(len(X), bool), 30000, 21, np.arange(len(P5)), gen)
    Pm["n_estimators"] = max(50, int(m.best_iteration_ * 1.1))
    mf = lgb.LGBMRegressor(**Pm).fit(feats(Xa), ya); del Xa
    te = pd.read_csv("data/Test.csv", dtype={"ID": str}); sub = pd.read_csv("data/sample_submission.csv", dtype={"ID": str})
    Xte = te[[c for c in te.columns if c != "ID"]].to_numpy(float).reshape(-1, 15, 25)
    pt = np.clip(mf.predict(feats(Xte)), 0, 1)
    _, c, a = res["shrink_pooled"]; ps = np.clip(c + a * (pt - c), 0, 1)
    res.update(test_mean=round(float(pt.mean()), 4), test_std=round(float(pt.std()), 4), test_zero_frac=round(float((pt < .02).mean()), 3),
               shrunk_c=c, shrunk_a=a, test_mean_shrunk=round(float(ps.mean()), 4), test_std_shrunk=round(float(ps.std()), 4))
    for tag, q in (("", pt), ("_shrunk", ps)):
        o = sub[["ID"]].merge(pd.DataFrame({"ID": te.ID, "share_added_vessel": q, "score_added_vessel": q}), on="ID", how="left")
        assert o.notna().all().all() and len(o) == len(sub); o.to_csv(f"subs/v5_{V}{tag}.csv", index=False)
    json.dump(res, open(f"subs/v5_{V}.json", "w")); print(json.dumps(res), flush=True)
