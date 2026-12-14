# DiffMuOED

**Differentiable Optimal Experimental Design for Subsurface Transmission Muography Under Spatially Correlated Heterogeneity.**

`DiffMuOED` is an open-source Python framework for numerically optimizing multi-station transmission muography survey layouts under realistic two-plane hodoscope geometry, composition-dependent energy loss, Poisson counting noise, and three-dimensional Gaussian random field (GRF) rock heterogeneity.

## Repository Layout

- `diffmuoed/` — Installable Python package (`geometry.py`, `transport.py`, `detector.py`, `inference.py`, `rock_grf.py`, `oed.py`).
- `scripts/` — Deterministic reproduction scripts:
  - `scripts/run_all_analyses.py` — Full physics, statistical, GRF covariance, field-benchmark, and OED dataset generator.
  - `scripts/run_computational_benchmarks.py` — Flux/GRF discretization convergence, calibration-ray sensitivity, Vitells–Gross 1,000-resample bootstrap, $K = 1\text{--}5$ adjoint vs. central finite-difference gradient scaling, peak memory, and L-BFGS-B vs. Nelder–Mead/Powell ablation benchmarks.
- `tests/test_diffmuoed.py` — Automated `pytest` verification suite covering quadrature, Groom $\mathrm{CaCO}_3$ stopping power, exact solid angles, GRF Schur covariance positive-definiteness, 2D matched-filter GLRT invariance, Vitells–Gross trials calibration, and adjoint gradients vs. central finite differences.
- `data/` — Computed JSON benchmark summaries (`computed_results.json`, `computational_benchmarks.json`).
- `submission/` — Complete, flat *Computational Geosciences* (Springer Nature `sn-jnl.cls`, `[iicol]`, `sn-mathphys-num.bst`) submission package:
  - `submission/manuscript.pdf` & `submission/manuscript.tex` — Two-column main research manuscript.
  - `submission/manuscript_source_bundle.zip` — Ready-to-upload flat LaTeX archive (`manuscript.tex`, `sn-jnl.cls`, `sn-mathphys-num.bst`, `references.bib`, `Fig1.pdf`–`Fig6.pdf`).
  - `submission/ESM_1.pdf` — Online Resource 1 (Electronic Supplementary Material, Sections S1–S3).
  - `submission/Graphical_Abstract.pdf` — Pipeline graphical abstract.
  - `submission/Highlights.txt` & `submission/Submission_Checklist.md`.
- `manuscript/` — PGFPlots/TikZ figure sources (`manuscript/figures/`), BibTeX archive, and generated `.dat` tables (`manuscript/data/`).
- `extras/` — Non-submission materials archived separately (`extras/preprint_single_column/`, `extras/outreach/`, and `extras/initial_study/`).

## Quick Start

```bash
git clone https://github.com/Evan-Lim/DiffMuOED.git
cd DiffMuOED
pip install -e ".[dev]"
PYTHONPATH=. pytest -v
```

### Reproduce All Datasets and Computational Benchmarks

```bash
python3 scripts/run_all_analyses.py
python3 scripts/run_computational_benchmarks.py
```

## License

Released under the [MIT License](LICENSE).
