# Research write-up materials (Zindi Underwater Vessel Noise)

This folder contains a first draft of the optional research write-up and the
code that produced its figures and tables.

## Reproduce the analysis

From the repository root, with the official `South_African_Real_Acoustics.zip`
already extracted to `data/real/` and windowed as `data/real_windows.npy`
(see `build_real.py`):

```bash
python3 writeup/analyze_real.py
```

Runtime was about 87 s on the development machine (vectorized CPA fit over
88,119 windows, of which 80.8 s was inference). The vectorized fitter was
checked against `make_sub_v11.fit_one` on eight windows; the maximum absolute
difference in share was 0.

### Dependencies (this run)

- Python 3.13.5
- numpy 2.5.5
- pandas 3.0.6
- matplotlib 3.11.2
- scipy and lightgbm are imported by sibling modules but are not required
  for the frozen v11 inference path used here

No parameter is tuned on the South African windows. The CPA grid, VTUAD mean
spectrum and zero-threshold (`thr = 0` for the VTUAD mode) are taken from the
synthetic hold-out recorded in `subs/v11.json`.

### Outputs

- `results.json`, `site_summary.csv`, `monthly_summary.csv`, `predictions.npz`
- `figures/*.png`
- `WRITEUP.md` — English source of the research write-up
- `WRITEUP.pdf` — official-format A4 PDF (one column, ~2.9 cm margins,
  10.5 pt Liberation/Nimbus/Times serif, near-single spacing). The current
  build is 6 pages, within the 4–6 (max 10) target. Figures and tables
  count; References start on page 6 and are excluded from the page-limit
  count, so the body is about 5 pages plus a short remainder. Figures 1–2,
  3–4 and 7–8 are paired side by side.
- `build_pdf.py` — Markdown → HTML → LibreOffice (`soffice --headless`)
  PDF builder used to produce `WRITEUP.pdf`

## Build the PDF

Requires LibreOffice (`soffice`) and, for typography checks, Poppler
(`pdfinfo`, `pdftoppm`, `pdftotext`). Chrome headless is not used
(it hangs on this box).

```bash
python3 writeup/build_pdf.py
```

This writes `writeup/WRITEUP.html` and `writeup/WRITEUP.pdf`. The PDF
is the file intended for the official research write-up form. The VTUAD
CC BY 4.0 licence note was posted on the challenge discussion board
(https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge/discussions/36933)
before form submission.

The South African source measurements are not redistributed. VTUAD passage
references were obtained separately under CC BY 4.0 (Ocean Networks Canada);
see the write-up for source and licence notes.
