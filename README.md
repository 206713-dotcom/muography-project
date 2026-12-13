# DiffMuOED

**Differentiable Optimal Experimental Design for Subsurface Transmission Muography Under Spatially Correlated Heterogeneity.**

`DiffMuOED` is an open-source Python framework for numerically optimizing multi-station transmission muography survey layouts under realistic two-plane hodoscope geometry, composition-dependent energy loss, Poisson counting noise, and three-dimensional Gaussian random field (GRF) rock heterogeneity.

## Repository Layout

- `diffmuoed/` — Installable Python package (`geometry.py`, `transport.py`, `detector.py`, `inference.py`, `rock_grf.py`, `oed.py`).
- `scripts/` — Deterministic reproduction scripts:
  - `scripts/run_all_analyses.py` — Full physics, statistical, GRF covariance, field-benchmark, and OED dataset generator.
  - `scripts/run_computational_benchmarks.py` — Flux/GRF discretization convergence, calibration-ray sensitivity, wall-clock/memory scaling, analytic-vs-finite-difference gradient timing, and L-BFGS-B vs. Nelder–Mead/Powell ablation benchmarks.
- `tests/test_diffmuoed.py` — Automated `pytest` verification suite covering quadrature, Groom $\mathrm{CaCO}_3$ stopping power, exact solid angles, GRF Schur covariance positive-definiteness, 2D matched-filter GLRT invariance, Vitells–Gross trials calibration, and analytic gradients vs. central finite differences.
- `data/` — Computed JSON benchmark summaries (`computed_results.json`, `computational_benchmarks.json`).
- `manuscript/` — Publication-ready LaTeX sources and compiled PDFs:
  - `manuscript/main.pdf` (`main.tex`) — Main research manuscript.
  - `manuscript/supplementary.pdf` (`supplementary.tex`) — Supplementary Material (Sections S1–S3).
  - `manuscript/graphical_abstract.pdf` (`graphical_abstract.tex`) — Pipeline graphical abstract.
  - `manuscript/highlights.md` — Submission highlights.
  - `manuscript/references.bib`, `manuscript/figures/`, `manuscript/data/`.
- `extras/` — Non-review supplementary materials archived separately (`extras/outreach/` plain-language user guide and `extras/initial_study/` earlier exploratory notebooks).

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
