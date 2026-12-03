# Relative vessel-passage energy along the South African coast: a closest-point-of-approach template applied to unlabelled third-octave records

**Zindi username:** saierror  
**Challenge:** French Embassy Underwater Vessel Noise Challenge  
**Draft date:** 3 December 2026 (UTC+8)  
**Status:** page-limited final draft, ready for official-form submission on 3 December 2026 (UTC+8). Figures and tables count toward the 4–6 page limit (references excluded; maximum 10). Formatted to A4, one column, 10–11 pt serif, ~3 cm margins.

## 1. Purpose and scope

The scored test of this challenge uses controlled additions of a vessel-passage reference into real background measurements. That target does not describe all naturally occurring vessel sound, and it is not a calibrated acoustic pressure. The research write-up asks a separate question: what can a frozen, physically motivated estimator say about *relative* vessel-like activity in the unlabelled South African archive, and where does it fail?

This draft applies one such estimator — a closest-point-of-approach (CPA) energy decomposition with a fixed VTUAD mean spectrum (submission family v11) — to 88,119 complete 15-minute windows from eight of the ten released sites. No parameter is tuned on these windows. Results are energy-fraction proxies, not pascals, vessel counts or vessel sizes. Coordinates are the working site-level candidates in `stations.csv` and are not treated as verified recorder positions. Acoustic timestamps retain the export clock; UTC alignment has not been independently established. AIS is not used.

## 2. Data and coverage

The organiser archive contains 1,715,779 minute-resolution third-octave records from ten sites. A minute is kept only if its duration is 55–65 s, all 25 common bands (31.6–7943 Hz) are finite, and band levels lie in (−50, 250) dB in the source-export convention. Consecutive valid minutes from the same recorder are then cut into non-overlapping 15-minute windows (`build_real.py`). Every analysed window is therefore complete; incomplete minutes, short gaps and two entire sites are coverage issues, not within-window missing data.

Eight sites yield 88,119 windows. Two released sites, 3 Cape Recife (5,928 archive minutes) and 6 Riy Banks (4,121 minutes), produced *no* complete 15-minute block (open rings in Figure 1; Figure 8). Coverage of archive minutes by complete windows is 100% at Sea Point and Durban, 99.9% at Bird Island and St Croix Island, 98.7% at 13 Saldhana Bay and 78.7% at Richards Bay, but only 29.8% at St Francis and 8.3% at Fish Hoek. Fish Hoek windows come from a single recorder in September 2021; the longer 2016–2018 Fish Hoek recorder did not survive the window filter. St Francis windows stop on 4 February 2016, well before the archive end date of 28 February 2018. These holes are material: site means cannot be read as long-term station climatologies.

Richards Bay supplies 52,494 windows (59.6% of the sample). Leaving that site out drops the global mean proxy from 0.157 to 0.125. Sample size, not just activity, would otherwise dominate any unweighted map.

## 3. Methods

**CPA–VTUAD model (frozen v11).** Each window is treated as linear energy \(E[t,f]\) obtained by \(10^{L/10}\) from the source-export dB levels. The model is

\[E[t,f] \approx B[f] + g\,A(t;t_0,w,p)\,S[f],\]

where \(A(t)=(1+((t-t_0)/w)^2)^{-p/2}\) is a CPA lobe, \(B[f]\ge 0\) is a per-band background, \(g\ge 0\) is a single gain, and \(S[f]\) is the mean spectrum of 41 VTUAD (Ocean Networks Canada, CC BY 4.0) passage snippets already used in v11, normalised to sum to one. Lobe parameters are chosen on a fixed grid (\(t_0\in\{0,\ldots,14\}\), seven widths, four exponents; 420 templates) by a weighted broadband residual ratio; \(B[f]\) is then the median of minutes in the lower 40% of \(A\), and \(g\) is a non-negative projection onto \(A(t)S[f]\). The reported share is the fitted passage energy divided by total window energy, clipped to \([0,1]\). A unitless envelope-fit score \(1-\mathrm{resid}/\mathrm{null}\) is retained as a diagnostic, not as a probability. On the synthetic hold-out used to develop v11, the VTUAD mode was selected over a free per-band spectrum; the score threshold was 0 and is left at 0 here.

**Control.** A simple received-energy baseline estimates, independently in each band, a 40th-percentile background over the 15 minutes and takes clipped excess energy over total energy. This control has no CPA shape and no VTUAD spectrum. It responds to any departure from a quiet baseline, including wind, transients and calibration jumps.

**No South African training.** There are no verified vessel-noise labels in the archive. The grid, spectrum and threshold were frozen before this pass. Leave-one-site-out figures below only measure the influence of sample composition on the global mean; they are not a retraining experiment. A vectorized implementation of the v11 fitter agreed with the original scalar `fit_one` to machine precision on eight held-out indices (maximum absolute share difference of 0).

## 4. Site-level relative activity

Table 1 and Figures 1–2 summarise the CPA share and the q40 baseline at each windowed site. Bootstrap 95% intervals are on the *mean of windows* at that site (1,000 resamples) and do not include coordinate, clock or calibration uncertainty.

**Table 1.** Site means of the CPA energy-fraction proxy and the q40 excess-energy baseline.

| Site | n | CPA mean (95% CI) | q40 mean | Clock |
|---|---:|---:|---:|---|
| 1 Richards Bay | 52,494 | 0.180 (0.178–0.181) | 0.524 | 2017.05–2024.05 |
| 7 St Francis (all) | 3,371 | 0.352 (0.342–0.363) | 0.611 | 2015.04–2016.02 |
| 7 St Francis excl. shift | 2,006 | 0.185 | — | 2015.04–2015.11 |
| 13 Saldhana Bay | 8,868 | 0.125 (0.122–0.128) | 0.387 | 2022.03–2023.05 |
| 4 Bird Island | 3,168 | 0.110 (0.107–0.113) | 0.541 | 2022.03–2024.06 |
| 2 Durban | 2,976 | 0.099 (0.095–0.102) | 0.325 | 2025.10–2025.12 |
| 10 Sea Point | 244 | 0.094 (0.084–0.105) | 0.324 | 2018.10–2018.10 |
| 5 St Croix Island | 16,701 | 0.087 (0.086–0.089) | 0.262 | 2022.04–2025.09 |
| 9 Fish Hoek | 297 | 0.081 (0.072–0.090) | 0.367 | 2021.09–2021.09 |
| 3 Cape Recife | 0 | — | — | unwindowed |
| 6 Riy Banks | 0 | — | — | unwindowed |

**Figure 1.** `figures/fig_map_sites.png` — mean CPA share at working site-level coordinates. Marker area scales with \(\sqrt{n}\). Open rings: no complete 15-minute window.

**Figure 2.** `figures/fig_site_bars.png` — site means of the CPA proxy and the q40 baseline, with bootstrap 95% intervals on the mean.

Richards Bay, a major port, has a higher CPA mean (0.180) than the Algoa Bay island sites (Bird Island 0.110; St Croix 0.087). That direction is consistent with more frequent CPA-shaped energy near a port, but it is *not* a vessel count, and the deployments are not contemporaneous. Durban, also a port, has a CPA mean of only 0.099 over a short 2025 deployment; the comparison with Richards Bay confounds place, year and recorder.

The q40 baseline lies well above the CPA share at every site (global means 0.457 versus 0.157; correlation 0.736). Bird Island is a clear example: the baseline mean is 0.541 while the CPA mean is 0.110. Most excess energy relative to a quiet quantile is therefore *not* attributed to a CPA-shaped, VTUAD-coloured passage. The correlation between CPA share and \(\log_{10}\) of total linear energy is only 0.287 (Figure 4). Total received sound and inferred vessel contribution must be mapped separately.

St Francis is the exception in Table 1 and is treated as a failure mode in Section 6, not as evidence of uniquely high vessel activity. Sea Point (\(n=244\), 2.5 days) and Fish Hoek (\(n=297\), about 19 days) are too short for temporal generalisation; their intervals describe those deployments only. Station 13 is plotted at the primary candidate coordinate; an alternative Bay/offshore coordinate is marked and remains unresolved in the organiser metadata.

**Figure 3.** `figures/fig_monthly.png` — monthly means for sites with at least 200 windows. Gaps are real (no window), not interpolated.

**Figure 4.** `figures/fig_total_vs_vessel.png` — hexbin of \(\log_{10}\) total linear energy against CPA share (12,000-window sample). High received energy does not imply a high vessel-fraction proxy.

## 5. Acoustic evidence

Figure 5 shows six real windows. They are examples, not a random sample; the full 88,119-window distribution is in Figure 6 and Table 1. Across all windows, 67.8% have CPA share \(\ge 0.05\) and 29.1% have share \(\ge 0.20\). The median share is 0.091, below the mean (0.157), so the distribution is right-skewed.

**Figure 5.** `figures/fig_cases.png` — band-level spectrogram-like views (source-export dB, not pascals) with the fitted CPA envelope overlaid.

1. **Richards Bay, 16 June 2019 13:15 (export clock).** CPA share 0.850, score 0.604, baseline 0.708. A mid-window lobe (\(t_0=5\), \(w=2.5\) min) aligns with a broadband rise and fall: a passage-like burst, not merely a high level.
2. **Bird Island, 21 April 2022 10:00.** Total linear energy is about \(2.3\times 10^{17}\) relative units, yet the CPA share is only 0.014 (score 0.871, baseline 0.184). A loud window is not automatically vessel-dominated; a single minute-band export can also contain extreme unlabelled values.
3. **St Croix Island, 15 July 2025 06:15.** CPA share 0.073 but score \(-0.454\): the CPA-plus-spectrum fit is worse than a constant mean, while the q40 baseline is 0.730. Excess energy is present and is not CPA-shaped.
4. **St Croix Island, 20 September 2025 00:15.** CPA share 0.837, score 0.600, baseline 0.474, \(t_0=4\), \(w=5\) min. A second site can also show a passage-like envelope. We do not identify a ship.
5. **St Francis, 24 December 2015 08:00 (level-shift period).** CPA share 0.968, baseline 0.959, but score only 0.223 and total energy about \(1.1\times 10^{15}\). Both estimators saturate; the envelope fit is weak. This is a failure, discussed next.
6. **St Croix Island, 3 May 2023 06:15.** CPA share 0.018, score 0.881, baseline 0.192. A quiet-looking window in which both the CPA model and the baseline are low to moderate, with a good envelope score on a small gain.

**Figure 6.** `figures/fig_uncertainty.png` — CPA share against envelope-fit score, and the marginal distributions of the CPA share and the baseline. Higher shares tend to have stronger CPA fits, but poor scores still occur, including the St Francis shift period.

## 6. A documented failure: the St Francis level shift

At St Francis, monthly median total linear energy is of order \(10^{11}\) from April to November 2015, then rises by a factor of **26.8** in December 2015–February 2016 (median \(1.30\times 10^{13}\) versus \(4.85\times 10^{11}\)). In the same period the mean CPA share jumps from **0.185** (2,006 pre-shift windows) to **0.598** (1,365 shift windows). The all-window St Francis mean of 0.352 is largely this jump: excluding the shift period brings the site into the same range as Richards Bay (0.185 versus 0.180). Monthly CPA and baseline means rise together (Figure 7).

A sudden, sustained, order-of-magnitude change in received energy, coincident with a collapse of the CPA-versus-baseline distinction, is not credible evidence of a three-fold increase in vessel-passage fraction. More plausible explanations — a recorder or export-level change, a different gain convention, or a persistent non-passage source — cannot be decided from these summaries alone. Until that is resolved, St Francis after 1 December 2015 should not be used in a pressure map of relative vessel activity. The earlier St Francis months remain usable as a relative proxy, with the same caveats as other sites.

This is the kind of failure the write-up guidance asks for: the synthetic test cannot reveal it, AIS proximity would not have explained it (AIS was not used), and a simple received-energy control is what makes the shift visible.

**Figure 7.** `figures/fig_stfrancis_shift.png` — monthly CPA share, q40 baseline, and median total energy at St Francis. The shaded interval is the level-shift period.

**Figure 8.** `figures/fig_coverage.png` — archive minutes versus minutes that entered complete 15-minute windows (log axis). Cape Recife and Riy Banks are present in the archive and absent from the map of means.

## 7. Uncertainty, limitations and what would establish more

Uncertainty in Table 1 is only binomial/bootstrap sampling of windows. It does not include:

- **Coordinate uncertainty.** Status in `stations.csv` is “working site-level coordinate; verify deployment assignment.” Station 13 has two unresolved candidates. No spatial interpolation is performed or validated.
- **Clock uncertainty.** Export timestamps are used as recorded. Diurnal or AIS-aligned claims are not made.
- **Calibration.** Band levels use the source-export dB convention. Absolute pressure calibration “has not been independently verified” (starter notebook). Maps are relative; we do not report pascals, source levels, or ship-only energy.
- **Label uncertainty.** Unlabelled records are not confirmed negatives. A low CPA share can be a quiet window, a non-CPA vessel, or a vessel whose spectrum differs from the VTUAD mean.
- **Model limitation.** The template can describe at most one CPA lobe per 15-minute window. Multiple ships, edge-of-window passages, or non-CPA behaviours (idling, slower level changes, impulsive pile-driving, rain, wind) are out of scope. Shares of 1.0 should be read as saturation, not as a precise fraction.
- **Spectrum transfer.** \(S[f]\) is a mean VTUAD passage spectrum, not a South African ship library. On the synthetic development set used to freeze v11, same-generator hold-out 1−RMSE was 0.824 after thresholding (raw 0.835; a constant 0.13 scored 0.802). Cross-generator 1−RMSE was 0.800, essentially no better than a constant. Transfer to natural South African passages is unproven; this write-up treats v11 as a *structured relative proxy*, not as a validated detector.

Validated vessel identity, count or size would need time-aligned, licence-cleared AIS or field observations and a demonstrated clock and coordinate match; those data are not in this archive. Further evidence that would change the interpretation includes a documented St Francis gain or export change in December 2015; complete-window reconstructions for Cape Recife, Riy Banks, and the missing Fish Hoek / late St Francis periods; and a South African passage-spectrum library to test sensitivity to \(S[f]\).

## 8. Reproducibility and closing

Runnable code is `writeup/analyze_real.py`, which calls the frozen fitter in `make_sub_v11.py` and writes `results.json`, `site_summary.csv`, `monthly_summary.csv`, `predictions.npz` and the figures referenced above. Execution instructions and dependency versions are in `writeup/README.md`. Window construction is `build_real.py`. Hardware for this run was a CPU-only machine; inference over 88,119 windows took 80.8 s. The South African source files are not included in the write-up bundle and must be obtained under the challenge terms. VTUAD snippets were used only as a mean spectrum already computed for v11. Source, version (v1.3.3) and the CC BY 4.0 licence are declared on the challenge discussion board (https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge/discussions/36933) and in the References.

On complete 15-minute windows, a frozen CPA–VTUAD decomposition yields a relative activity map in which a major port (Richards Bay) sits above nearby island deployments, while a simple excess-energy baseline remains higher everywhere and tracks phenomena the CPA model does not. The same pipeline flags a December 2015 level shift at St Francis as unsafe to interpret as vessel activity. That combination — a physically structured proxy, a dumber control, a coverage map, and a documented failure — is the claim of this write-up. It is not a claim of calibrated pressure, of ship counts, or of accuracy on the synthetic leaderboard.

## References

- Challenge data and documentation: SAEON / SANBI / SA URN Consortium, *South African Real Acoustics* package, including `DATA_DICTIONARY.md`, `stations.csv` and the starter notebook (source-export dB convention; unverified absolute calibration).
- VTUAD vessel-passage snippets: Ocean Networks Canada, VTUAD v1.3.3, Creative Commons Attribution 4.0, https://doi.org/10.5281/zenodo.23773305. Used here only as the mean spectrum already fixed in v11.
- Method implementation: `make_sub_v11.py` and `writeup/analyze_real.py` in this repository (saierror / this challenge entry).
