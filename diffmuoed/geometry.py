"""Analytic and smooth DEM ray-tracing geometry with exact implicit-function
and chord gradients for differentiable muography OED.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

import numpy as np
from scipy.interpolate import RectBivariateSpline

from .transport import RHO_AIR, RHO_LIMESTONE


def _softplus(x: np.ndarray, eps: float) -> tuple[np.ndarray, np.ndarray]:
    """Smooth approximation to max(x, 0) with exact derivative (sigmoid)."""
    if eps <= 0.0:
        pos = x > 0.0
        return np.where(pos, x, 0.0), np.where(pos, 1.0, 0.0)
    z = np.clip(x / eps, -60.0, 60.0)
    sig = 1.0 / (1.0 + np.exp(-z))
    val = np.where(x / eps > 30.0, x, eps * np.log1p(np.exp(z)))
    return val, sig


def ray_sphere_chord_and_grads(
    origin: np.ndarray,
    directions: np.ndarray,
    centre: np.ndarray,
    radius: float,
    smooth_eps: float = 0.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact (or soft-smoothed) ray-sphere intersection chord length and gradients.

    Computes chord length L(o, d) = 2 * sqrt(max(R^2 - b^2, 0)) along forward ray
    t >= 0, together with exact dL/d(origin) and dL/d(direction).
    """
    o = np.asarray(origin, dtype=float)
    d = np.asarray(directions, dtype=float)
    c = np.asarray(centre, dtype=float)

    v = c - o  # vector from ray origin to sphere centre
    proj = np.sum(v * d, axis=-1)  # v . d
    v2 = float(np.dot(v, v))
    b2 = np.maximum(v2 - proj ** 2, 0.0)
    rad_sq = float(radius) ** 2 - b2

    if smooth_eps > 0.0:
        u_pos, du_pos = _softplus(rad_sq, smooth_eps)
        # Forward-hemisphere gate (smoothly 1 when centre is ahead of origin)
        fwd_gate, dfwd = _softplus(proj, 0.5)
        # Normalise gate onto [0, 1] via sigmoid directly for proj
        z_fwd = np.clip(proj / 0.5, -60.0, 60.0)
        gate = 1.0 / (1.0 + np.exp(-z_fwd))
        dgate_dproj = gate * (1.0 - gate) / 0.5
        root = np.sqrt(u_pos + 1.0e-12)
        chord = 2.0 * root * gate
        dchord_d_rad_sq = (gate / root) * du_pos
        dchord_d_proj_gate = 2.0 * root * dgate_dproj
    else:
        inside = (rad_sq > 0.0) & (proj > 0.0)
        root = np.sqrt(np.where(inside, rad_sq, 0.0))
        chord = np.where(inside, 2.0 * root, 0.0)
        dchord_d_rad_sq = np.where(inside & (root > 1.0e-8), 1.0 / np.maximum(root, 1.0e-8), 0.0)
        dchord_d_proj_gate = np.zeros_like(chord)

    # rad_sq = R^2 - ||v||^2 + (v . d)^2
    # d(rad_sq)/do = 2*v - 2*(v.d)*d
    # d(rad_sq)/dd = 2*(v.d)*v
    # d(proj)/do = -d, d(proj)/dd = v
    dL_do = (
        dchord_d_rad_sq[..., None] * (2.0 * v[None, :] - 2.0 * proj[..., None] * d)
        + dchord_d_proj_gate[..., None] * (-d)
    )
    dL_dd = (
        dchord_d_rad_sq[..., None] * (2.0 * proj[..., None] * v[None, :])
        + dchord_d_proj_gate[..., None] * v[None, :]
    )
    return chord, dL_do, dL_dd


class PyramidTarget:
    """Square-based pyramid with optional spherical void and exact ray-face chords.

    Retains compatibility with the baseline pyramid benchmark (base=230 m,
    height=139 m, density=2.5 g/cm^3, void=(0,0,70) m, radius=10 m) while
    providing exact analytic ray-surface chords and gradients.
    """

    def __init__(
        self,
        base: float = 230.0,
        height: float = 139.0,
        density: float = RHO_LIMESTONE,
        void_centre: tuple[float, float, float] = (0.0, 0.0, 70.0),
        void_radius: float = 10.0,
        has_void: bool = True,
        smooth_eps: float = 0.0,
    ):
        self.base = float(base)
        self.height = float(height)
        self.density = float(density)
        self.void_centre = np.asarray(void_centre, dtype=float)
        self.void_radius = float(void_radius)
        self.has_void = bool(has_void)
        self.smooth_eps = float(smooth_eps)

        # Six linear half-spaces a_k . r <= c_k defining the pyramid volume
        h = 0.5 * self.base
        slope = h / self.height
        self._normals = np.array(
            [
                [1.0, 0.0, slope],
                [-1.0, 0.0, slope],
                [0.0, 1.0, slope],
                [0.0, -1.0, slope],
                [0.0, 0.0, -1.0],  # z >= 0
                [0.0, 0.0, 1.0],   # z <= H
            ],
            dtype=float,
        )
        self._offsets = np.array([h, h, h, h, 0.0, self.height], dtype=float)

    def without_void(self) -> "PyramidTarget":
        return PyramidTarget(
            base=self.base,
            height=self.height,
            density=self.density,
            void_centre=tuple(self.void_centre),
            void_radius=self.void_radius,
            has_void=False,
            smooth_eps=self.smooth_eps,
        )

    def density_at(self, x: np.ndarray, y: np.ndarray, z: np.ndarray) -> np.ndarray:
        """Pointwise density (g/cm^3) for validation against legacy ray marching."""
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        z = np.asarray(z, dtype=float)
        half = 0.5 * self.base
        half_at_z = half * (1.0 - np.clip(z, 0.0, self.height) / self.height)
        inside = (z >= 0.0) & (z <= self.height) & (np.abs(x) <= half_at_z) & (np.abs(y) <= half_at_z)
        rho = np.where(inside, self.density, RHO_AIR)
        if self.has_void:
            cx, cy, cz = self.void_centre
            r2 = (x - cx) ** 2 + (y - cy) ** 2 + (z - cz) ** 2
            rho = np.where(r2 <= self.void_radius ** 2, RHO_AIR, rho)
        return rho

    def _pyramid_chord_and_grads(
        self, origin: np.ndarray, directions: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Exact analytic ray-pyramid entry/exit parameters and gradients."""
        o = np.asarray(origin, dtype=float)
        d = np.asarray(directions, dtype=float)
        flat_d = d.reshape(-1, 3)
        n_rays = flat_d.shape[0]

        # numer = c_k - a_k . o  (6,)
        numer = self._offsets - self._normals @ o
        # denom = a_k . d        (n_rays, 6)
        denom = flat_d @ self._normals.T

        t_enter = np.zeros(n_rays, dtype=float)
        d_ten_do = np.zeros((n_rays, 3), dtype=float)
        d_ten_dd = np.zeros((n_rays, 3), dtype=float)

        t_exit = np.full(n_rays, 1.0e9, dtype=float)
        d_tex_do = np.zeros((n_rays, 3), dtype=float)
        d_tex_dd = np.zeros((n_rays, 3), dtype=float)

        for k in range(6):
            ak = self._normals[k]
            den = denom[:, k]
            num = numer[k]
            # Handle parallel rays safely
            is_upper = den > 1.0e-12
            is_lower = den < -1.0e-12
            is_para_out = (~is_upper) & (~is_lower) & (num < 0.0)

            t_k = np.where(np.abs(den) > 1.0e-12, num / np.where(np.abs(den) > 1.0e-12, den, 1.0), 0.0)
            dt_do = -ak[None, :] / np.where(np.abs(den) > 1.0e-12, den, 1.0)[:, None]
            dt_dd = -(num / np.where(np.abs(den) > 1.0e-12, den ** 2, 1.0))[:, None] * ak[None, :]

            # Lower bound update: t_enter = max(t_enter, t_k)
            upd_lo = is_lower & (t_k > t_enter)
            t_enter = np.where(upd_lo, t_k, t_enter)
            d_ten_do = np.where(upd_lo[:, None], dt_do, d_ten_do)
            d_ten_dd = np.where(upd_lo[:, None], dt_dd, d_ten_dd)

            # Upper bound update: t_exit = min(t_exit, t_k)
            upd_hi = is_upper & (t_k < t_exit)
            t_exit = np.where(upd_hi, t_k, t_exit)
            d_tex_do = np.where(upd_hi[:, None], dt_do, d_tex_do)
            d_tex_dd = np.where(upd_hi[:, None], dt_dd, d_tex_dd)

            # Parallel outside ray gives zero chord
            t_exit = np.where(is_para_out, -1.0, t_exit)

        hit = t_exit > t_enter
        chord = np.where(hit, t_exit - t_enter, 0.0)
        dL_do = np.where(hit[:, None], d_tex_do - d_ten_do, 0.0)
        dL_dd = np.where(hit[:, None], d_tex_dd - d_ten_dd, 0.0)

        shape = d.shape[:-1]
        return (
            chord.reshape(shape),
            dL_do.reshape(shape + (3,)),
            dL_dd.reshape(shape + (3,)),
            t_enter.reshape(shape),
            np.where(hit, t_exit, t_enter).reshape(shape),
        )

    def opacity_and_grads(
        self,
        origin: np.ndarray,
        directions: np.ndarray,
        include_void: bool = True,
        ambient_air_length: float = 0.0,
    ) -> dict[str, np.ndarray]:
        """Compute exact column opacity (g/cm^2) and analytic gradients wrt origin & direction."""
        d = np.asarray(directions, dtype=float)
        flat_d = d.reshape(-1, 3)
        L_pyr, dpyr_do, dpyr_dd, t_en, t_ex = self._pyramid_chord_and_grads(origin, flat_d)

        if self.has_void and include_void:
            L_void, dvoid_do, dvoid_dd = ray_sphere_chord_and_grads(
                origin, flat_d, self.void_centre, self.void_radius, smooth_eps=self.smooth_eps
            )
            # Void lies completely inside pyramid in standard configurations
            L_void = np.minimum(L_void, L_pyr)
        else:
            L_void = np.zeros_like(L_pyr)
            dvoid_do = np.zeros_like(dpyr_do)
            dvoid_dd = np.zeros_like(dpyr_dd)

        L_rock = np.maximum(L_pyr - L_void, 0.0)
        # Convert metres -> cm (factor 100) and multiply by rock density minus air in void
        delta_rho = self.density - RHO_AIR
        # Solid rock chord + air inside void + optional ambient air column
        opacity = (
            L_rock * self.density * 100.0
            + L_void * RHO_AIR * 100.0
            + np.maximum(ambient_air_length - L_pyr, 0.0) * RHO_AIR * 100.0
        )
        # Note: ambient_air_length = 0 in physically clean mode (only rock + void air)
        if ambient_air_length <= 0.0:
            dop_do = (dpyr_do * self.density - dvoid_do * delta_rho) * 100.0
            dop_dd = (dpyr_dd * self.density - dvoid_dd * delta_rho) * 100.0
        else:
            dop_do = ((dpyr_do * (self.density - RHO_AIR)) - dvoid_do * delta_rho) * 100.0
            dop_dd = ((dpyr_dd * (self.density - RHO_AIR)) - dvoid_dd * delta_rho) * 100.0

        shape = d.shape[:-1]
        return {
            "opacity": opacity.reshape(shape),
            "d_op_d_origin": dop_do.reshape(shape + (3,)),
            "d_op_d_dir": dop_dd.reshape(shape + (3,)),
            "rock_chord_m": L_rock.reshape(shape),
            "void_chord_m": L_void.reshape(shape),
            "t_enter_m": t_en.reshape(shape),
            "t_exit_m": t_ex.reshape(shape),
        }

    def opacity(self, origin: np.ndarray, directions: np.ndarray, include_void: bool = True) -> np.ndarray:
        return self.opacity_and_grads(origin, directions, include_void=include_void)["opacity"]


class KarstMassifTarget:
    """Smooth C^2 bicubic terrain heightfield target for tropical karst towers.

    Supports differentiable ray-surface root-finding via Newton-Raphson with
    implicit-function-theorem gradients for end-to-end OED, plus optional
    monsoon-saturated epikarst zones and target voids.
    """

    def __init__(
        self,
        x_grid: np.ndarray,
        y_grid: np.ndarray,
        elev_m: np.ndarray,
        density: float = RHO_LIMESTONE,
        void_centre: tuple[float, float, float] = (0.0, 0.0, 58.0),
        void_radius: float = 8.0,
        has_void: bool = True,
        smooth_eps: float = 0.25,
        epikarst_thickness_m: float = 0.0,
        epikarst_density: float = RHO_LIMESTONE,
        _precomputed_spline: RectBivariateSpline | None = None,
    ):
        self.x_grid = np.asarray(x_grid, dtype=float)
        self.y_grid = np.asarray(y_grid, dtype=float)
        self.elev_m = np.asarray(elev_m, dtype=float)
        self.density = float(density)
        self.void_centre = np.asarray(void_centre, dtype=float)
        self.void_radius = float(void_radius)
        self.has_void = bool(has_void)
        self.smooth_eps = float(smooth_eps)
        self.epikarst_thickness_m = float(epikarst_thickness_m)
        self.epikarst_density = float(epikarst_density)
        self._spline = (
            _precomputed_spline
            if _precomputed_spline is not None
            else RectBivariateSpline(self.x_grid, self.y_grid, self.elev_m, kx=3, ky=3)
        )

    def without_void(self) -> "KarstMassifTarget":
        return KarstMassifTarget(
            self.x_grid,
            self.y_grid,
            self.elev_m,
            density=self.density,
            void_centre=tuple(self.void_centre),
            void_radius=self.void_radius,
            has_void=False,
            smooth_eps=self.smooth_eps,
            epikarst_thickness_m=self.epikarst_thickness_m,
            epikarst_density=self.epikarst_density,
            _precomputed_spline=self._spline,
        )

    def height_and_grad(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Evaluate bicubic height h(x, y) and partial derivatives dh/dx, dh/dy."""
        x_c = np.clip(x, self.x_grid[0], self.x_grid[-1])
        y_c = np.clip(y, self.y_grid[0], self.y_grid[-1])
        h = self._spline.ev(x_c, y_c)
        hx = self._spline.ev(x_c, y_c, dx=1, dy=0)
        hy = self._spline.ev(x_c, y_c, dx=0, dy=1)
        return h, hx, hy

    def _trace_exit_surface(
        self,
        origin: np.ndarray,
        flat_d: np.ndarray,
        height_offset: float = 0.0,
        t_max: float = 650.0,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Find ray entry/exit through terrain surface z = h(x,y) - height_offset
        and return (chord_m, dchord_do, dchord_dd, t_enter, t_exit) fully vectorized.
        """
        o = np.asarray(origin, dtype=float)
        n_rays = flat_d.shape[0]
        t_scan = np.linspace(0.0, t_max, 260)
        xs = o[0] + t_scan[None, :] * flat_d[:, 0:1]
        ys = o[1] + t_scan[None, :] * flat_d[:, 1:2]
        zs = o[2] + t_scan[None, :] * flat_d[:, 2:3]
        hs = (
            self._spline.ev(
                np.clip(xs, self.x_grid[0], self.x_grid[-1]).ravel(),
                np.clip(ys, self.y_grid[0], self.y_grid[-1]).ravel(),
            ).reshape(xs.shape)
            - height_offset
        )

        inside = (zs <= hs) & (zs >= 0.0)
        has_hit = np.any(inside, axis=1)

        t_enter = np.zeros(n_rays, dtype=float)
        t_exit = np.zeros(n_rays, dtype=float)
        dten_do = np.zeros((n_rays, 3), dtype=float)
        dten_dd = np.zeros((n_rays, 3), dtype=float)
        dtex_do = np.zeros((n_rays, 3), dtype=float)
        dtex_dd = np.zeros((n_rays, 3), dtype=float)

        if not np.any(has_hit):
            return np.zeros(n_rays), dtex_do, dtex_dd, t_enter, t_exit

        idx_hits = np.flatnonzero(has_hit)
        inside_h = inside[idx_hits]
        n_h = len(idx_hits)
        i_first = np.argmax(inside_h, axis=1)
        i_last = inside_h.shape[1] - 1 - np.argmax(inside_h[:, ::-1], axis=1)
        dh = flat_d[idx_hits]

        # Vectorized entry root for rays starting outside terrain (i_first > 0 and z0 > h0)
        need_entry = (i_first > 0) & (zs[idx_hits, 0] > hs[idx_hits, 0])
        if np.any(need_entry):
            e_idx = np.flatnonzero(need_entry)
            t_a = t_scan[i_first[e_idx] - 1]
            t_b = t_scan[i_first[e_idx]]
            t_en = 0.5 * (t_a + t_b)
            de = dh[e_idx]
            for _ in range(8):
                px = o[0] + t_en * de[:, 0]
                py = o[1] + t_en * de[:, 1]
                pz = o[2] + t_en * de[:, 2]
                hv, hx, hy = self.height_and_grad(px, py)
                f_val = pz - (hv - height_offset)
                df_dt = de[:, 2] - hx * de[:, 0] - hy * de[:, 1]
                safe = np.abs(df_dt) > 1.0e-9
                step = np.where(safe, f_val / np.where(safe, df_dt, 1.0), 0.0)
                t_en = np.clip(t_en - step, t_a - 2.0, t_b + 2.0)

            t_en = np.maximum(t_en, 0.0)
            px = o[0] + t_en * de[:, 0]
            py = o[1] + t_en * de[:, 1]
            _, hx, hy = self.height_and_grad(px, py)
            grad_s = np.column_stack([-hx, -hy, np.ones_like(hx)])
            df_dt = np.sum(grad_s * de, axis=1)
            safe = np.abs(df_dt) > 1.0e-8
            inv_df = np.where(safe, 1.0 / np.where(safe, df_dt, 1.0), 0.0)

            global_e = idx_hits[e_idx]
            t_enter[global_e] = t_en
            dten_do[global_e] = -grad_s * inv_df[:, None]
            dten_dd[global_e] = -(t_en * inv_df)[:, None] * grad_s

        # Vectorized exit root for rays exiting z = h(x, y) - height_offset before t_max
        need_exit = i_last < (len(t_scan) - 1)
        if np.any(need_exit):
            x_idx = np.flatnonzero(need_exit)
            t_a = t_scan[i_last[x_idx]]
            t_b = t_scan[i_last[x_idx] + 1]
            t_ex = 0.5 * (t_a + t_b)
            dx_dir = dh[x_idx]
            for _ in range(8):
                px = o[0] + t_ex * dx_dir[:, 0]
                py = o[1] + t_ex * dx_dir[:, 1]
                pz = o[2] + t_ex * dx_dir[:, 2]
                hv, hx, hy = self.height_and_grad(px, py)
                f_val = pz - (hv - height_offset)
                df_dt = dx_dir[:, 2] - hx * dx_dir[:, 0] - hy * dx_dir[:, 1]
                safe = np.abs(df_dt) > 1.0e-9
                step = np.where(safe, f_val / np.where(safe, df_dt, 1.0), 0.0)
                t_ex = np.clip(t_ex - step, t_a - 2.0, t_b + 2.0)

            global_x = idx_hits[x_idx]
            t_ex = np.maximum(t_ex, t_enter[global_x])
            px = o[0] + t_ex * dx_dir[:, 0]
            py = o[1] + t_ex * dx_dir[:, 1]
            _, hx, hy = self.height_and_grad(px, py)
            grad_s = np.column_stack([-hx, -hy, np.ones_like(hx)])
            df_dt = np.sum(grad_s * dx_dir, axis=1)
            safe = np.abs(df_dt) > 1.0e-8
            inv_df = np.where(safe, 1.0 / np.where(safe, df_dt, 1.0), 0.0)

            t_exit[global_x] = t_ex
            dtex_do[global_x] = -grad_s * inv_df[:, None]
            dtex_dd[global_x] = -(t_ex * inv_df)[:, None] * grad_s

        chord = np.maximum(t_exit - t_enter, 0.0)
        return chord, dtex_do - dten_do, dtex_dd - dten_dd, t_enter, t_exit

    def opacity_and_grads(
        self,
        origin: np.ndarray,
        directions: np.ndarray,
        include_void: bool = True,
    ) -> dict[str, np.ndarray]:
        """Compute column opacity (g/cm^2) and analytic implicit-function gradients."""
        d = np.asarray(directions, dtype=float)
        flat_d = d.reshape(-1, 3)

        L_total, dtot_do, dtot_dd, t_en, t_ex = self._trace_exit_surface(origin, flat_d, 0.0)
        if self.epikarst_thickness_m > 0.0 and abs(self.epikarst_density - self.density) > 1.0e-9:
            L_core, dcore_do, dcore_dd, _, _ = self._trace_exit_surface(
                origin, flat_d, height_offset=self.epikarst_thickness_m
            )
            L_core = np.minimum(L_core, L_total)
            L_epi = L_total - L_core
            op_rock = (L_core * self.density + L_epi * self.epikarst_density) * 100.0
            dop_do = (dcore_do * self.density + (dtot_do - dcore_do) * self.epikarst_density) * 100.0
            dop_dd = (dcore_dd * self.density + (dtot_dd - dcore_dd) * self.epikarst_density) * 100.0
        else:
            op_rock = L_total * self.density * 100.0
            dop_do = dtot_do * self.density * 100.0
            dop_dd = dtot_dd * self.density * 100.0

        if self.has_void and include_void:
            L_void, dvoid_do, dvoid_dd = ray_sphere_chord_and_grads(
                origin, flat_d, self.void_centre, self.void_radius, smooth_eps=self.smooth_eps
            )
            L_void = np.minimum(L_void, L_total)
        else:
            L_void = np.zeros_like(L_total)
            dvoid_do = np.zeros_like(dop_do)
            dvoid_dd = np.zeros_like(dop_dd)

        delta_rho = self.density - RHO_AIR
        opacity = np.maximum(op_rock - L_void * delta_rho * 100.0, 0.0)
        dop_do = dop_do - dvoid_do * delta_rho * 100.0
        dop_dd = dop_dd - dvoid_dd * delta_rho * 100.0

        shape = d.shape[:-1]
        return {
            "opacity": opacity.reshape(shape),
            "d_op_d_origin": dop_do.reshape(shape + (3,)),
            "d_op_d_dir": dop_dd.reshape(shape + (3,)),
            "rock_chord_m": np.maximum(L_total - L_void, 0.0).reshape(shape),
            "void_chord_m": L_void.reshape(shape),
            "t_enter_m": t_en.reshape(shape),
            "t_exit_m": t_ex.reshape(shape),
        }

    def opacity(self, origin: np.ndarray, directions: np.ndarray, include_void: bool = True) -> np.ndarray:
        return self.opacity_and_grads(origin, directions, include_void=include_void)["opacity"]


def make_batu_caves_proxy_target(
    density: float = RHO_LIMESTONE,
    void_centre: tuple[float, float, float] = (0.0, -14.0, 56.0),
    void_radius: float = 8.0,
    has_void: bool = True,
    smooth_eps: float = 0.25,
    epikarst_thickness_m: float = 0.0,
    epikarst_density: float = RHO_LIMESTONE,
    vertical_perturbation_m: float = 0.0,
) -> KarstMassifTarget:
    """Construct a smooth C^2 Batu Caves-inspired tropical tower-karst elevation model.

    Captures steep cliff walls (~60 deg flanks rising to ~118 m over a ~210 m x 165 m
    elongated footprint oriented along the dominant N57W fracture strike) with
    asymmetric mogote ridges, yielding ~80-95 m rock overburden behind the steep
    southern cliff face rather than an idealized symmetric cone.
    """
    x_grid = np.linspace(-220.0, 220.0, 111)
    y_grid = np.linspace(-200.0, 200.0, 101)
    X, Y = np.meshgrid(x_grid, y_grid, indexing="ij")

    phi = np.radians(33.0)
    u = X * np.cos(phi) + Y * np.sin(phi)
    v = -X * np.sin(phi) + Y * np.cos(phi)

    r_ell = np.sqrt((u / 108.0) ** 2 + (v / 80.0) ** 2 + 1.0e-4)
    main_tower = 118.0 * np.exp(-(r_ell ** 2.6))
    east_pinnacle = 36.0 * np.exp(-(((X - 42.0) / 42.0) ** 2 + ((Y - 16.0) / 36.0) ** 2) ** 1.4)
    west_shoulder = 30.0 * np.exp(-(((X + 46.0) / 46.0) ** 2 + ((Y + 12.0) / 38.0) ** 2) ** 1.4)
    rough = 4.0 * np.sin(0.07 * u) * np.cos(0.08 * v) * np.exp(-0.5 * r_ell ** 2)

    elev = np.maximum(main_tower + east_pinnacle + west_shoulder + rough + vertical_perturbation_m, 0.0)
    return KarstMassifTarget(
        x_grid=x_grid,
        y_grid=y_grid,
        elev_m=elev,
        density=density,
        void_centre=void_centre,
        void_radius=void_radius,
        has_void=has_void,
        smooth_eps=smooth_eps,
        epikarst_thickness_m=epikarst_thickness_m,
        epikarst_density=epikarst_density,
    )
