# Research write-up code — Underwater Vessel Noise Challenge

Zindi username: **saierror**  
Write-up: *Relative vessel-passage energy along the South African coast: a closest-point-of-approach template applied to unlabelled third-octave records*

This bundle reproduces the analysis, figures and tables in `WRITEUP.pdf`. It does **not** redistribute the official South African challenge measurements; those must be obtained from the Zindi challenge page under the challenge terms.

## Contents

- `WRITEUP.pdf` / `WRITEUP.md` — the research write-up (A4, 6 pages)
- `writeup/analyze_real.py` — frozen inference over complete 15-minute windows
- `make_sub_v11.py` — CPA–VTUAD fitter used by the analysis (submission family v11)
- `build_real.py` — builds complete 15-minute windows from the official acoustics archive
- `writeup/figures/`, `writeup/results.json`, `writeup/site_summary.csv`, `writeup/monthly_summary.csv`, `writeup/predictions.npz` — outputs of the reported run
- `writeup/vtuad_mean_spec.json` — frozen 25-band mean VTUAD passage spectrum
- `data/vtuad/passages.npz` — 41 precomputed VTUAD band matrices used only to form that mean spectrum (CC BY 4.0; see `data/vtuad/dataset_card.md`)
- `subs/v11.json` — recorded synthetic hold-out diagnostics for v11 (no South African tuning)

## How to reproduce

Dependencies used for the reported run: Python 3.13.5, numpy 2.5.5, pandas 3.0.6, matplotlib 3.11.2, scipy and lightgbm are imported by sibling modules but are not required for the frozen v11 inference path.

1. Place the official `South_African_Real_Acoustics.zip` at `data/South_African_Real_Acoustics.zip` and extract it to `data/real/` (so that `data/real/acoustics/*.parquet` and `stations.csv` in the zip are available).
2. From the repository root:

```bash
python3 build_real.py
python3 writeup/analyze_real.py
```

Window construction writes `data/real_windows.npy` and `data/real_windows_meta.csv`. The analysis run took about 87 s on a CPU-only machine (80.8 s of inference over 88,119 windows). No parameter is tuned on the South African windows. The CPA grid, VTUAD mean spectrum and zero-threshold (`thr = 0` for the VTUAD mode) are taken from the synthetic hold-out recorded in `subs/v11.json`.

See `writeup/README.md` for more detail. Rebuild the PDF with `python3 writeup/build_pdf.py` (LibreOffice + Poppler).

## External data and licence

VTUAD v1.3.3, Ocean Networks Canada, CC BY 4.0, https://doi.org/10.5281/zenodo.23773305.  
Challenge discussion declaration: https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge/discussions/36933
