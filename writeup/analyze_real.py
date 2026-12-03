#!/usr/bin/env python3
"""Apply the frozen v11 VTUAD-CPA model and a simple energy baseline to
unlabelled South African 15-minute windows. Writes tables and figures for
the research write-up. No parameter is tuned on these windows.

Run from the repo root:
    python3 writeup/analyze_real.py

Outputs (all under writeup/):
    results.json, site_summary.csv, monthly_summary.csv,
    predictions.npz, figures/*.png
"""
from __future__ import annotations

import json
import sys
import time
import zipfile
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import make_sub_v11 as v11

OUT = Path(__file__).resolve().parent
FIG = OUT / "figures"
FIG.mkdir(parents=True, exist_ok=True)

T, B = 15, 25
RNG = np.random.default_rng(7)


def load_stations():
    zpath = ROOT / "data" / "South_African_Real_Acoustics.zip"
    with zipfile.ZipFile(zpath) as z:
        st = pd.read_csv(z.open("stations.csv"))
    return st


def energy_baseline(X, q=0.40):
    """Per-band temporal quantile background; excess energy / total energy."""
    E, W = v11.energy(X)
    E_m = np.where(W, E, np.nan)
    with np.errstate(all="ignore"):
        bg = np.nanquantile(E_m, q, axis=1)
    bg = np.nan_to_num(bg, nan=0.0)
    excess = np.clip(E - bg[:, None, :], 0, None) * W
    tot = E.sum(axis=(1, 2))
    share = np.divide(excess.sum(axis=(1, 2)), tot, out=np.zeros(len(X)), where=tot > 0)
    return np.clip(share, 0, 1), tot


def _fit_two_vec(y, A, w):
    """Vectorized v11.fit_two. y,w: (N,T), A: (T,)."""
    sw = w.sum(1)
    valid = sw >= 3
    ybar = np.divide((y * w).sum(1), sw, out=np.zeros(len(y)), where=valid)
    Abar = np.divide((A * w).sum(1), sw, out=np.zeros(len(y)), where=valid)
    Ac = A[None, :] - Abar[:, None]
    yc = y - ybar[:, None]
    den = (w * Ac * Ac).sum(1)
    g = np.divide((w * Ac * yc).sum(1), den, out=np.zeros(len(y)), where=den > 1e-18)
    b = ybar - g * Abar
    badg = g < 0
    g = np.where(badg, 0.0, g)
    b = np.where(badg, ybar, b)
    badb = b < 0
    den2 = (w * (A[None, :] ** 2)).sum(1)
    g2 = np.divide((w * A[None, :] * y).sum(1), den2, out=np.zeros(len(y)), where=den2 > 1e-18)
    g2 = np.maximum(g2, 0.0)
    g = np.where(badb, g2, g)
    b = np.where(badb, 0.0, b)
    pred = b[:, None] + g[:, None] * A[None, :]
    resid = ((y - pred) ** 2 * w).sum(1)
    null = ((y - ybar[:, None]) ** 2 * w).sum(1)
    resid = np.where(valid, resid, np.inf)
    null = np.where(valid, null, 1.0)
    return b, g, resid, null


def infer_vtuad_vec(X, S, grid=v11.GRID):
    """Vectorized v11.fit_one(..., S=S) for a batch of windows."""
    E, W = v11.energy(X)
    N = len(X)
    tot = E.sum(axis=(1, 2))
    wm = (W.sum(2) >= 8).astype(float)
    yb = E.sum(2)

    t0s, ws, ps = grid["t0"], grid["w"], grid["p"]
    templates = [v11.cpa(t0, w, p) for t0 in t0s for w in ws for p in ps]
    params = [(float(t0), float(w), float(p)) for t0 in t0s for w in ws for p in ps]
    G = len(templates)

    best_key = np.full(N, np.inf)
    best_idx = np.zeros(N, dtype=int)
    best_resid = np.zeros(N)
    best_null = np.ones(N)
    for g, A in enumerate(templates):
        _, _, resid, null = _fit_two_vec(yb, A, wm)
        key = resid / np.maximum(null, 1e-30)
        better = key < best_key
        best_key = np.where(better, key, best_key)
        best_idx = np.where(better, g, best_idx)
        best_resid = np.where(better, resid, best_resid)
        best_null = np.where(better, null, best_null)

    A_best = np.stack([templates[i] for i in best_idx], axis=0)
    anchor = A_best <= np.quantile(A_best, 0.4, axis=1, keepdims=True)
    M = W & anchor[:, :, None]
    E_m = np.where(M, E, np.nan)
    with np.errstate(all="ignore"):
        Bf = np.nanmedian(E_m, axis=1)
    Bf = np.nan_to_num(Bf, nan=0.0)
    tmpl = A_best[:, :, None] * S[None, None, :]
    R = np.clip(E - Bf[:, None, :], 0, None) * W
    den = (tmpl * tmpl * W).sum(axis=(1, 2))
    num = (R * tmpl).sum(axis=(1, 2))
    g = np.maximum(np.divide(num, den, out=np.zeros(N), where=den > 1e-30), 0.0)
    ship = (g[:, None, None] * tmpl * W).sum(axis=(1, 2))
    pred = Bf[:, None, :] + g[:, None, None] * tmpl
    rsum = ((E - pred) ** 2 * W).sum(axis=(1, 2))
    emean = E.mean(axis=(1, 2), keepdims=True)
    nsum = ((E - emean) ** 2 * W).sum(axis=(1, 2))
    share = np.clip(np.divide(ship, tot, out=np.zeros(N), where=tot > 0), 0, 1)
    score = 1.0 - rsum / np.maximum(nsum, 1e-30)
    empty = tot <= 0
    share[empty] = 0.0
    score[empty] = 0.0
    t0 = np.array([params[i][0] for i in best_idx])
    w = np.array([params[i][1] for i in best_idx])
    p = np.array([params[i][2] for i in best_idx])
    t0[empty] = np.nan
    w[empty] = np.nan
    p[empty] = np.nan
    return dict(share=share, score=score, t0=t0, w=w, p=p, resid_ratio=best_key, tot=tot, empty=empty)


def bootstrap_mean_ci(x, n=1000, alpha=0.05):
    x = np.asarray(x, float)
    if len(x) == 0:
        return (np.nan, np.nan, np.nan)
    means = RNG.choice(x, size=(n, len(x)), replace=True).mean(axis=1)
    lo, hi = np.quantile(means, [alpha / 2, 1 - alpha / 2])
    return float(x.mean()), float(lo), float(hi)


def missing_frac(X):
    return (~np.isfinite(X)).mean(axis=(1, 2))


def style_axes(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def savefig(name):
    path = FIG / name
    plt.savefig(path, dpi=200, bbox_inches="tight")
    plt.close()
    return path


def pick_cases(meta, pred, X, n_each=1):
    """Select illustrative windows. Returns list of dicts."""
    df = meta.copy()
    df["share"] = pred["share"]
    df["score"] = pred["score"]
    df["base"] = pred["base"]
    df["miss"] = pred["miss"]
    df["tot"] = pred["tot"]
    df["idx"] = np.arange(len(df))
    # require at least 10 finite minutes
    ok = df["miss"] < 0.4
    cases = []

    def take(mask, label, prefer="share"):
        sub = df[ok & mask]
        if sub.empty:
            sub = df[mask]
        if sub.empty:
            return
        row = sub.sort_values(prefer, ascending=False).iloc[0]
        cases.append((label, int(row["idx"]), row))

    take(df["share"] >= np.nanquantile(df["share"], 0.99), "high CPA share (99th pct.)", "share")
    # high total energy but low CPA share
    hi_e = df["tot"] >= np.nanquantile(df["tot"], 0.9)
    take(hi_e & (df["share"] <= np.nanquantile(df["share"], 0.3)), "high received energy, low CPA share", "tot")
    # uncertain: mid share, low score
    mid = (df["share"] > 0.05) & (df["share"] < 0.25)
    # weaker fit = lower score
    sub = df[ok & mid]
    if not sub.empty:
        row = sub.sort_values("score", ascending=True).iloc[0]
        cases.append(("mid share, weaker envelope fit", int(row["idx"]), row))
    # a second site high-share example different from the first
    if cases:
        first_site = cases[0][2]["site"]
        take((df["site"] != first_site) & (df["share"] >= np.nanquantile(df["share"], 0.95)), "high CPA share, other site", "share")
    # low everything
    take(df["share"] <= np.nanquantile(df["share"], 0.1), "low CPA share", "share")
    # unique labels, max 6
    seen = set()
    out = []
    for lab, idx, row in cases:
        if lab in seen:
            continue
        seen.add(lab)
        out.append((lab, idx, row))
        if len(out) >= 6:
            break
    return out


def plot_cases(X, pred, cases, S):
    n = len(cases)
    if n == 0:
        return None
    fig, axes = plt.subplots(2, 3, figsize=(10.5, 6.2), sharex=True, sharey=True)
    axes = axes.ravel()
    vmin, vmax = 50, 110
    for ax, (lab, idx, row) in zip(axes, cases):
        x = X[idx]
        img = np.ma.masked_invalid(x)
        im = ax.imshow(img.T, origin="lower", aspect="auto", cmap="magma", vmin=vmin, vmax=vmax)
        A = v11.cpa(pred["t0"][idx], pred["w"][idx], pred["p"][idx])
        # overlay envelope as a line in minute axis, scaled to axes
        a_n = (A - A.min()) / max(A.max() - A.min(), 1e-12)
        ax.plot(np.arange(T), 1 + a_n * (B - 2), color="cyan", lw=1.4, label="CPA envelope")
        ax.set_title(
            f"{lab}\n{row['site']}  {str(row['t0'])[:16]}\n"
            f"share={pred['share'][idx]:.3f}  score={pred['score'][idx]:.2f}  miss={pred['miss'][idx]:.0%}",
            fontsize=7.5,
        )
        style_axes(ax)
        ax.set_xticks([0, 7, 14])
        ax.set_xticklabels(["1", "8", "15"])
        ax.set_yticks([0, 12, 24])
        ax.set_yticklabels(["31.6", "500", "7943"])
    for ax in axes[n:]:
        ax.axis("off")
    axes[0].set_ylabel("Band centre (Hz)")
    axes[3].set_ylabel("Band centre (Hz)")
    for ax in axes[3:]:
        ax.set_xlabel("Minute in window")
    cax = fig.add_axes([0.92, 0.15, 0.015, 0.7])
    fig.colorbar(im, cax=cax, label="Band level (source-export dB)")
    fig.suptitle("Selected real South African windows (relative dB; no pressure calibration)", fontsize=10)
    fig.subplots_adjust(left=0.07, right=0.90, top=0.86, bottom=0.08, hspace=0.55, wspace=0.15)
    return savefig("fig_cases.png")


def main():
    t0 = time.time()
    meta = pd.read_csv(ROOT / "data" / "real_windows_meta.csv")
    X = np.load(ROOT / "data" / "real_windows.npy")
    assert len(meta) == len(X) == 88119 or len(meta) == len(X)
    st = load_stations()
    S = v11.mean_vtuad_spec()

    print("windows", X.shape, "sites", meta.site.nunique(), flush=True)

    # --- sanity vs scalar fit_one ---
    chk = [0, 17, 100, 500, 2000, 10000, 50000, len(X) - 1]
    chk = [i for i in chk if 0 <= i < len(X)]
    vec = infer_vtuad_vec(X[chk], S)
    max_ds = 0.0
    for j, i in enumerate(chk):
        sh, sc, rec = v11.fit_one(X[i], S=S)
        ds = abs(sh - vec["share"][j])
        max_ds = max(max_ds, ds)
        print(f"  sanity i={i}: fit_one={sh:.6f}/{sc:.4f} vec={vec['share'][j]:.6f}/{vec['score'][j]:.4f} dshare={ds:.2e}", flush=True)
    if max_ds > 1e-6:
        raise SystemExit(f"vectorized fitter disagrees with fit_one (max |dshare|={max_ds})")
    print("sanity ok, max |dshare|", max_ds, flush=True)

    # --- full pass ---
    t1 = time.time()
    pred = infer_vtuad_vec(X, S)
    base, tot = energy_baseline(X, q=0.40)
    pred["base"] = base
    pred["tot"] = tot
    pred["miss"] = missing_frac(X)
    print(f"fitted {len(X)} windows in {time.time()-t1:.1f}s", flush=True)

    # --- site summary ---
    rows = []
    for site, g in meta.groupby("site", sort=True):
        ix = g.index.to_numpy()
        m, lo, hi = bootstrap_mean_ci(pred["share"][ix])
        bm, blo, bhi = bootstrap_mean_ci(pred["base"][ix])
        # relative received energy: median linear total, as dB re: median of all
        med_tot = float(np.median(pred["tot"][ix]))
        rec = dict(
            site=site,
            n=int(len(ix)),
            n_recorders=int(g.recorder.nunique()),
            t_first=str(g.t0.min()),
            t_last=str(g.t0.max()),
            mean_share=m,
            share_ci95_lo=lo,
            share_ci95_hi=hi,
            median_share=float(np.median(pred["share"][ix])),
            p90_share=float(np.quantile(pred["share"][ix], 0.9)),
            frac_share_ge_0_05=float((pred["share"][ix] >= 0.05).mean()),
            frac_share_ge_0_20=float((pred["share"][ix] >= 0.20).mean()),
            mean_score=float(pred["score"][ix].mean()),
            mean_baseline=bm,
            baseline_ci95_lo=blo,
            baseline_ci95_hi=bhi,
            median_total_energy=med_tot,
            mean_missing=float(pred["miss"][ix].mean()),
        )
        rows.append(rec)
    site_df = pd.DataFrame(rows)

    # join coordinates
    st2 = st.copy()
    st2["site_key"] = st2["site"].astype(str)
    # meta sites already like '1 Richards Bay'
    site_df = site_df.merge(
        st2[["site", "site_name", "latitude_candidate", "longitude_candidate",
             "latitude_alternative", "longitude_alternative", "coordinate_status", "minutes"]],
        left_on="site", right_on="site", how="left",
    )
    # sites in stations.csv with no 15-min windows
    missing_sites = st2[~st2["site"].isin(site_df["site"])]
    site_df.to_csv(OUT / "site_summary.csv", index=False)

    # monthly
    md = meta.copy()
    md["share"] = pred["share"]
    md["base"] = pred["base"]
    md["tot"] = pred["tot"]
    md["t0"] = pd.to_datetime(md["t0"])
    md["month"] = md["t0"].dt.to_period("M").astype(str)
    monthly = (
        md.groupby(["site", "month"], sort=True)
        .agg(
            n=("share", "size"),
            mean_share=("share", "mean"),
            median_share=("share", "median"),
            mean_baseline=("base", "mean"),
            median_total_energy=("tot", "median"),
        )
        .reset_index()
    )
    monthly.to_csv(OUT / "monthly_summary.csv", index=False)

    # global stats
    overall = dict(
        n_windows=int(len(X)),
        n_sites_windowed=int(meta.site.nunique()),
        n_sites_in_archive=int(len(st)),
        sites_without_15min_windows=missing_sites["site"].tolist(),
        mean_share=float(pred["share"].mean()),
        median_share=float(np.median(pred["share"])),
        p90_share=float(np.quantile(pred["share"], 0.9)),
        frac_share_ge_0_05=float((pred["share"] >= 0.05).mean()),
        frac_share_ge_0_20=float((pred["share"] >= 0.20).mean()),
        mean_baseline=float(pred["base"].mean()),
        mean_score=float(pred["score"].mean()),
        mean_missing=float(pred["miss"].mean()),
        corr_share_baseline=float(np.corrcoef(pred["share"], pred["base"])[0, 1]),
        corr_share_logtot=float(np.corrcoef(pred["share"], np.log10(np.maximum(pred["tot"], 1e-30)))[0, 1]),
        runtime_s=round(time.time() - t0, 1),
        fit_s=round(time.time() - t1, 1),
        v11_thr=0.0,
        baseline_q=0.40,
        model="v11 VTUAD-CPA (frozen; thresholds from synthetic holdout only)",
        units="share is a relative energy-fraction proxy, not calibrated pressure or vessel count",
    )
    print(json.dumps(overall, indent=2, default=str), flush=True)

    # predictions (compact)
    np.savez_compressed(
        OUT / "predictions.npz",
        share=pred["share"].astype(np.float32),
        score=pred["score"].astype(np.float32),
        baseline=pred["base"].astype(np.float32),
        tot=pred["tot"].astype(np.float32),
        miss=pred["miss"].astype(np.float32),
        t0=pred["t0"].astype(np.float32),
        w=pred["w"].astype(np.float32),
        p=pred["p"].astype(np.float32),
    )

    # ========== figures ==========
    plt.rcParams.update({
        "font.family": "DejaVu Serif",
        "font.size": 9,
        "axes.labelsize": 9,
        "axes.titlesize": 10,
        "figure.dpi": 120,
    })

    # Fig 1: spatial scatter (schematic; working coordinates)
    fig, ax = plt.subplots(figsize=(7.2, 6.0))
    # jitter-free
    sizes = 80 + 420 * np.sqrt(site_df["n"] / site_df["n"].max())
    sc = ax.scatter(
        site_df["longitude_candidate"],
        site_df["latitude_candidate"],
        c=site_df["mean_share"],
        s=sizes,
        cmap="viridis",
        vmin=0,
        vmax=max(0.12, float(site_df["mean_share"].max())),
        edgecolors="k",
        linewidths=0.5,
        zorder=3,
    )
    for _, r in site_df.iterrows():
        ax.annotate(
            f"{r['site_name']}\n{r['mean_share']:.3f} [{r['share_ci95_lo']:.3f},{r['share_ci95_hi']:.3f}]\nn={r['n']:,}",
            (r["longitude_candidate"], r["latitude_candidate"]),
            textcoords="offset points",
            xytext=(6, 6),
            fontsize=7,
        )
        if pd.notna(r.get("latitude_alternative")):
            ax.scatter(r["longitude_alternative"], r["latitude_alternative"], marker="x", c="0.3", s=40, zorder=4)
            ax.annotate("alt. coord.", (r["longitude_alternative"], r["latitude_alternative"]),
                        textcoords="offset points", xytext=(4, -10), fontsize=6, color="0.3")
    # unwindowed sites as open rings
    if len(missing_sites):
        ax.scatter(
            missing_sites["longitude_candidate"],
            missing_sites["latitude_candidate"],
            facecolors="none",
            edgecolors="0.4",
            s=80,
            linewidths=1.0,
            label="in archive, no complete 15-min window",
            zorder=2,
        )
        for _, r in missing_sites.iterrows():
            ax.annotate(r["site_name"], (r["longitude_candidate"], r["latitude_candidate"]),
                        textcoords="offset points", xytext=(6, -8), fontsize=7, color="0.3")
    ax.set_xlabel("Longitude (working site-level candidate, °E)")
    ax.set_ylabel("Latitude (working site-level candidate, °N)")
    ax.set_title("Relative CPA vessel-energy proxy by site\n(colour = mean share; area \propto \sqrt n windows; no coastline basemap)")
    fig.colorbar(sc, ax=ax, shrink=0.7, label="Mean CPA energy-fraction proxy")
    ax.legend(loc="lower right", frameon=False, fontsize=7)
    # South African coastal extent with a little padding
    ax.set_xlim(16.5, 33.5)
    ax.set_ylim(-35.2, -27.8)
    ax.set_aspect("equal", adjustable="box")
    style_axes(ax)
    savefig("fig_map_sites.png")

    # Fig 2: site bars — CPA vs baseline
    fig, ax = plt.subplots(figsize=(8.0, 4.2))
    order = site_df.sort_values("mean_share", ascending=False)
    y = np.arange(len(order))
    ax.barh(y + 0.18, order["mean_share"], height=0.34, color="#1b9e77", label="v11 CPA–VTUAD share")
    ax.barh(y - 0.18, order["mean_baseline"], height=0.34, color="#d95f02", label="q40 excess-energy baseline")
    ax.errorbar(order["mean_share"], y + 0.18,
                xerr=[order["mean_share"] - order["share_ci95_lo"], order["share_ci95_hi"] - order["mean_share"]],
                fmt="none", ecolor="k", capsize=2, lw=0.8)
    ax.errorbar(order["mean_baseline"], y - 0.18,
                xerr=[order["mean_baseline"] - order["baseline_ci95_lo"], order["baseline_ci95_hi"] - order["mean_baseline"]],
                fmt="none", ecolor="k", capsize=2, lw=0.8)
    ax.set_yticks(y)
    ax.set_yticklabels(order["site"])
    ax.set_xlabel("Mean energy-fraction proxy (bootstrap 95% CI on the mean)")
    ax.set_title("Site means: CPA model vs received-energy baseline")
    ax.legend(frameon=False, loc="lower right")
    style_axes(ax)
    savefig("fig_site_bars.png")

    # Fig 3: monthly facets (sites with >= 200 windows)
    sites_ts = [s for s, n in meta.site.value_counts().items() if n >= 200]
    n = len(sites_ts)
    ncols = 2
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(9.5, 2.15 * nrows), sharex=False, sharey=True)
    axes = np.atleast_1d(axes).ravel()
    for ax, site in zip(axes, sites_ts):
        sub = monthly[monthly.site == site].copy()
        sub["t"] = pd.to_datetime(sub["month"] + "-01")
        ax.plot(sub["t"], sub["mean_share"], color="#1b9e77", lw=1.1, label="CPA mean")
        ax.plot(sub["t"], sub["mean_baseline"], color="#d95f02", lw=0.9, alpha=0.85, label="baseline mean")
        ax.set_title(f"{site}  (n={int(sub.n.sum()):,})", fontsize=8)
        style_axes(ax)
        ax.set_ylabel("Mean share")
    for ax in axes[n:]:
        ax.axis("off")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", frameon=False)
    fig.suptitle("Monthly mean relative activity (export clock; UTC alignment not verified)", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    savefig("fig_monthly.png")

    # Fig 4: total energy vs vessel proxy (log tot vs share), sample
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    samp = RNG.choice(len(X), size=min(12000, len(X)), replace=False)
    hb = ax.hexbin(
        np.log10(np.maximum(pred["tot"][samp], 1e-30)),
        pred["share"][samp],
        gridsize=50,
        cmap="Blues",
        mincnt=1,
        bins="log",
    )
    ax.set_xlabel("log10 total linear band energy (relative units)")
    ax.set_ylabel("CPA energy-fraction proxy")
    ax.set_title("Total received energy is not the same as inferred vessel contribution")
    fig.colorbar(hb, ax=ax, label="window count (log)")
    style_axes(ax)
    savefig("fig_total_vs_vessel.png")

    # Fig 5: uncertainty — share vs score
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.8))
    ax = axes[0]
    hb = ax.hexbin(pred["score"][samp], pred["share"][samp], gridsize=50, cmap="Purples", mincnt=1, bins="log")
    ax.set_xlabel("Envelope-fit score (1 − resid/null)")
    ax.set_ylabel("CPA energy-fraction proxy")
    ax.set_title("Higher shares tend to have stronger CPA fits")
    fig.colorbar(hb, ax=ax, label="count (log)")
    style_axes(ax)
    ax = axes[1]
    ax.hist(pred["share"], bins=60, color="#1b9e77", alpha=0.7, label="CPA share")
    ax.hist(pred["base"], bins=60, color="#d95f02", alpha=0.45, label="q40 baseline")
    ax.set_xlabel("Energy-fraction proxy")
    ax.set_ylabel("Windows")
    ax.set_title("Distribution over all windowed sites")
    ax.legend(frameon=False)
    style_axes(ax)
    fig.tight_layout()
    savefig("fig_uncertainty.png")

    cases = pick_cases(meta, pred, X)
    plot_cases(X, pred, cases, S)
    case_rec = []
    for lab, idx, row in cases:
        case_rec.append(dict(
            label=lab,
            index=int(idx),
            site=str(row["site"]),
            recorder=str(row["recorder"]),
            t0=str(row["t0"]),
            share=float(pred["share"][idx]),
            score=float(pred["score"][idx]),
            baseline=float(pred["base"][idx]),
            missing=float(pred["miss"][idx]),
            t0_param=float(pred["t0"][idx]),
            w=float(pred["w"][idx]),
            p=float(pred["p"][idx]),
        ))

    # leave-one-site-out stability of the global mean (no refitting; just influence)
    loso = []
    for site in site_df.site:
        mask = meta.site.to_numpy() != site
        loso.append(dict(held_out=site, mean_share_remaining=float(pred["share"][mask].mean()), n_remaining=int(mask.sum())))

    out = dict(
        overall=overall,
        sites=site_df.to_dict(orient="records"),
        missing_sites=missing_sites[["site", "site_name", "minutes", "coordinate_status"]].to_dict(orient="records"),
        cases=case_rec,
        leave_one_site_out=loso,
        sanity_max_abs_dshare=max_ds,
        software={
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "matplotlib": plt.matplotlib.__version__,
        },
    )
    # make JSON safe
    def conv(o):
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if pd.isna(o):
            return None
        return str(o)
    (OUT / "results.json").write_text(json.dumps(out, indent=2, default=conv))
    print("wrote", OUT, "in", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
