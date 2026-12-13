# DiffMuOED

**Differentiable, Systematics-Aware Optimal Experimental Design and Spatially Correlated Discovery Theory for Cosmic-Ray Transmission Muography.**

`DiffMuOED` is an open-source Python framework for planning realistic cosmic-ray transmission muography campaigns over complex archaeological and geological targets—including steep tropical karst topography. Rather than evaluating fixed detector coordinates manually, `DiffMuOED` propagates exact analytic chord, smooth $C^2$ terrain, calcium carbonate stopping-power, and tilted two-plane hodoscope acceptance gradients directly through a spatially correlated discovery objective using bounded L-BFGS-B optimization.

## Repository Layout

- `diffmuoed/` — Installable Python package (`geometry.py`, `transport.py`, `detector.py`, `inference.py`, `rock_grf.py`, `oed.py`).
- `scripts/run_all_analyses.py` — Deterministic end-to-end computation script generating JSON summaries (`data/`) and PGFPlots tables (`manuscript/data/`).
- `tests/test_diffmuoed.py` — Automated `pytest` verification suite covering quadrature, Groom $\mathrm{CaCO}_3$ stopping power, exact solid angles, GRF Schur covariance positive-definiteness, 2D matched-filter GLRT invariance, Vitells–Gross trials calibration, and analytic OED gradients vs. finite differences.
- `manuscript/` — Publication-ready LaTeX sources and compiled PDFs:
  - `manuscript/main.pdf` (`main.tex`) — Full research paper with APA 7th edition bibliography (`references.bib`) and pure-LaTeX TikZ/PGFPlots figures.
  - `manuscript/news_feature.pdf` (`news_feature.tex`) — Plain-language feature article and beginner 4-step user guide.
- `data/computed_results.json` — Complete quantitative dataset backing all manuscript tables and figures.
- `archive_initial_study/` — Earlier exploratory project materials and notebooks archived separately from the standalone `DiffMuOED` release.

## Quick Start

```bash
git clone https://github.com/Evan-Lim/DiffMuOED.git
cd DiffMuOED
pip install -e ".[dev]"
PYTHONPATH=. pytest -v
```

### Example: Single-Station Differentiable Optimization

```python
from diffmuoed import (
    DiffMuOEDOptimizer,
    PyramidTarget,
    StationParam,
    TransportModel,
)

target = PyramidTarget(base=230.0, height=139.0, density=2.50)
transport = TransportModel()  # PDG/Groom CaCO3 limestone stopping power
prior_voids = [
    (0.0, 0.0, 70.0, 10.0),
    (-10.0, 5.0, 70.0, 10.0),
    (10.0, -5.0, 70.0, 10.0),
]

opt = DiffMuOEDOptimizer(
    target, transport, prior_voids, L_corr_m=10.0, global_z_threshold=6.24
)
init = [StationParam(0.0, -55.0, 3.0, 0.0, 0.0, 0.60)]
bounds = [[(-70, 70), (-70, -25), (-0.8, 0.8), (-0.8, 0.8), (0.30, 1.00)]]

res = opt.optimize(init, bounds, maxiter=35)
s = res.stations[0]
print(f"Initial -> Optimal global 5-sigma exposure: {res.initial_T5_global_days:.1f} -> {res.expected_T5_global_days:.2f} d")
print(f"Optimal station: ({s.x_m:.1f}, {s.y_m:.1f}) m, H = {s.plane_sep_m:.2f} m")
```

To regenerate all quantitative summaries and figure data tables:

```bash
python3 scripts/run_all_analyses.py
```

## License

Released under the [MIT License](LICENSE).
