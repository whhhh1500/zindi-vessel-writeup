"""Cut real South African minute data into non-overlapping 15-min x 25-band windows (backgrounds)."""
import numpy as np, pandas as pd, pyarrow.parquet as pq, glob, sys
BANDS = ["TOL_31.6","TOL_39.8","TOL_50.1","TOL_63.1","TOL_79.4","TOL_100","TOL_125.9","TOL_158.5","TOL_199.5","TOL_251.2",
 "TOL_316.2","TOL_398.1","TOL_501.2","TOL_631","TOL_794.3","TOL_1000","TOL_1258.9","TOL_1584.9","TOL_1995.3","TOL_2511.9",
 "TOL_3162.3","TOL_3981.1","TOL_5011.9","TOL_6309.6","TOL_7943.3"]
Xs, meta = [], []
for f in sorted(glob.glob("data/real/acoustics/*.parquet")):
    d = pq.read_table(f, columns=["site","recorder","t","dur"]+BANDS).to_pandas()
    d[BANDS] = d[BANDS].astype(np.float32)
    v = d[BANDS].to_numpy()
    ok = (d.dur.between(55, 65)) & np.isfinite(v).all(1) & (v > -50).all(1) & (v < 250).all(1)
    d = d[ok.values].copy(); d["m"] = d.t.dt.floor("min")
    d = d.drop_duplicates(["recorder","m"]).sort_values(["recorder","m"])
    for rec, g in d.groupby("recorder"):
        mins = g.m.to_numpy().astype("datetime64[m]").astype("int64")
        brk = np.r_[True, np.diff(mins) != 1]; run = np.cumsum(brk)
        pos = np.arange(len(g)) - np.r_[0, np.flatnonzero(brk)][run - 1] if False else None
        start_idx = np.flatnonzero(brk); run_start = np.repeat(start_idx, np.diff(np.r_[start_idx, len(g)]))
        pos = np.arange(len(g)) - run_start
        runlen = np.repeat(np.diff(np.r_[start_idx, len(g)]), np.diff(np.r_[start_idx, len(g)]))
        full = (pos // 15) < (runlen // 15)
        sel = np.flatnonzero(full & (pos % 15 == 0))
        A = g[BANDS].to_numpy()
        W = np.stack([A[i:i+15] for i in sel]) if len(sel) else np.empty((0,15,25), np.float32)
        Xs.append(W.astype(np.float32))
        meta.append(pd.DataFrame({"site": g.site.iloc[0], "recorder": rec, "t0": g.m.to_numpy()[sel]}))
        print(f.split("/")[-1], rec, len(g), "windows", len(sel), flush=True)
    del d
X = np.concatenate(Xs); M = pd.concat(meta, ignore_index=True)
np.save("data/real_windows.npy", X); M.to_csv("data/real_windows_meta.csv", index=False)
print("total windows", len(X), X.shape)
