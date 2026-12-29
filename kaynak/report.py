"""Rapor görselleri (PNG): sapma ısı haritası, üst üste bindirme ve nesne görünümleri."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pyvista as pv
from matplotlib.colors import LinearSegmentedColormap

import trueness_core as tc
from i18n import tr

SCALAR = "Test - Ref (mm)"
REF_COLOR = "#ece6da"
NEUTRAL_COLOR = "#d8d3c8"
TEST_COLOR = "#4f8fe8"
OBJ_COLORS = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#46f0f0", "#f032e6",
              "#bcf60c", "#008080", "#9a6324", "#800000", "#000075"]


def deviation_cmap(scale: float, tol: float):
    """Mavi (−) → yeşil (± tolerans) → kırmızı (+). Tolerans bandı tamamen yeşildir."""
    t = min(max(tol / scale, 0.0), 0.95) if scale > 0 else 0.1
    lo, hi = 0.5 - t / 2, 0.5 + t / 2
    stops = [(0.0, "#1a237e"), (lo * 0.45, "#1e63ff"), (lo * 0.85, "#22c3e6"), (lo, "#2ecc40"),
             (hi, "#2ecc40"), (hi + (1 - hi) * 0.15, "#ffe31a"), (hi + (1 - hi) * 0.55, "#ff8c1a"),
             (1.0, "#b71c1c")]
    clean = []
    for p, c in stops:
        if clean and p <= clean[-1][0]:
            p = clean[-1][0] + 1e-6
        clean.append((min(p, 1.0), c))
    clean[-1] = (1.0, clean[-1][1])
    return LinearSegmentedColormap.from_list("dev", clean, N=512)


def auto_scale(values: np.ndarray) -> float:
    v = np.abs(values[np.isfinite(values)])
    if v.size == 0:
        return 0.1
    s = float(np.percentile(v, 98))
    for step in (0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.75, 1.0):
        if s <= step:
            return step
    return 1.0


def auto_scale_for(results, tol: float) -> float:
    """Tüm testler için ortak, otomatik ısı haritası ölçeği.
    Isı haritası kapsamındaki (ör. yalnız implantlar, vida kanalı hariç) sapmaların %98'ini kapsayan,
    yuvarlak bir değer seçilir; tolerans bandının renk skalasında görünür kalması için en az 2 × tolerans."""
    vals = []
    for r in results:
        m = r.heat_mask if getattr(r, "heat_mask", None) is not None else np.ones(len(r.surf_dev), bool)
        vals.append(r.surf_dev[m])
    v = np.concatenate(vals) if vals else np.array([])
    return max(auto_scale(v), 2 * tol)


def view_frame(ref: tc.Scan):
    """Okluzal görünüm için yön ve ekranda 'yukarı' vektörü."""
    S = ref.up
    P = ref.centers - ref.centers.mean(0)
    P = P - np.outer(P @ S, S)
    _, _, Vt = np.linalg.svd(P[::7], full_matrices=False)
    e1 = Vt[0] - (Vt[0] @ S) * S
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(S, e1)
    # Ark açıklığı aşağıda kalsın: kütlenin büyük kısmı ekranın üst yarısında olsun
    if np.median(P @ e2) < 0:
        e2 = -e2
    return S, e1, e2


def heat_mesh(ref: tc.Scan, res: tc.TestResult) -> pv.PolyData:
    m = ref.mesh.copy()
    m.cell_data[SCALAR] = res.surf_dev
    return m


def heat_parts(ref: tc.Scan, res: tc.TestResult):
    """(renkli kısım, nötr kısım). Kapsam 'objects' ise yalnız implant/tarama gövdeleri renklenir."""
    mask = res.heat_mask if res.heat_mask is not None else np.ones(ref.n_cells, bool)
    m = heat_mesh(ref, res)
    if mask.all():
        return m, None
    col = m.extract_cells(np.flatnonzero(mask)).extract_surface(algorithm="dataset_surface")
    rest = ref.mesh.extract_cells(np.flatnonzero(~mask)).extract_surface(algorithm="dataset_surface")
    return col, rest


def add_scoped_heat(pl, ref, res, scale, tol, show_bar=True, bar_color="black"):
    col, rest = heat_parts(ref, res)
    add_heat(pl, col, scale, tol, show_bar=show_bar, bar_color=bar_color)
    if rest is not None and rest.n_cells:
        pl.add_mesh(rest, color=NEUTRAL_COLOR, smooth_shading=True, opacity=0.55, ambient=0.3)


def add_heat(pl, m, scale, tol, show_bar=True, edges=False, bar_color="black"):
    pl.add_mesh(
        m, scalars=SCALAR, preference="cell", cmap=deviation_cmap(2 * scale, tol), clim=[-scale, scale],
        nan_color="#bdbdbd", smooth_shading=True, show_edges=edges, edge_color="#3f3f3f", line_width=0.2,
        ambient=0.28, diffuse=0.72, specular=0.1, show_scalar_bar=show_bar,
        scalar_bar_args={"title": SCALAR, "vertical": True, "fmt": "%.3f" if scale < 0.2 else "%.2f", "n_labels": 9,
                         "position_x": 0.86, "position_y": 0.08, "height": 0.84, "width": 0.07,
                         "title_font_size": 14, "label_font_size": 12, "color": bar_color},
    )


def add_object_marks(pl, ref, res: tc.TestResult = None, geoms=None, names=None, font=16, text_color="black",
                     arrows=True, sel=None):
    """Nesne etiketleri; sonuç varsa referans (yeşil) ve test (kırmızı) eksenleri."""
    if res is not None:
        objs = res.objects
        pts = [o.ref_top + o.ref_axis * 3.5 for o in objs]
        labels = [f"{o.name}\n{o.d3d_top * 1000:.0f} µm / {o.axis_angle_deg:.2f}°" for o in objs]
        if pts:
            pl.add_point_labels(pts, labels, font_size=font, point_size=1, shape_opacity=0.75,
                                text_color=text_color, always_visible=True)
        if arrows:
            for o in objs:
                L = 9.0
                pl.add_mesh(pv.Line(o.ref_top - o.ref_axis * L, o.ref_top + o.ref_axis * 2.5), color="#1db954",
                            line_width=4)
                pl.add_mesh(pv.Line(o.test_top - o.test_axis * L, o.test_top + o.test_axis * 2.5),
                            color="#e53935", line_width=4)
    elif geoms is not None:
        pts = [g.top + g.axis * 3.0 for g in geoms]
        labels = list(names)
        if pts:
            pl.add_point_labels(pts, labels, font_size=font, point_size=1, shape_opacity=0.75,
                                text_color=text_color, always_visible=True)
        for g in geoms:
            pl.add_mesh(pv.Line(g.base - g.axis * 1.0, g.top + g.axis * 2.5), color="#ffd400", line_width=4)
        add_anat_frames(pl, [g.top for g in geoms], tc.anatomical_frames(ref, geoms))


ANAT_COLORS = {"md": "#d62728", "bl": "#2ca02c", "ca": "#1f5fd6"}


def add_anat_frames(pl, tops, frames, length=4.0, labels=True):
    """Her implantın üst merkezinde anatomik eksen okları: kırmızı M-D (+ distal),
    yeşil B-L (+ bukkal), mavi C-A (+ koronal)."""
    pts, txt = [], []
    for t, f in zip(tops, frames):
        if f is None:
            continue
        for key, vec, lab in (("md", f.md, "D"), ("bl", f.bl, "B"), ("ca", f.ca, "C")):
            pl.add_mesh(pv.Arrow(start=t, direction=vec, scale=length, tip_length=0.25, tip_radius=0.12,
                                 shaft_radius=0.04), color=ANAT_COLORS[key])
            if labels:
                pts.append(t + vec * (length + 0.8)); txt.append(lab)
    if pts:
        pl.add_point_labels(pts, txt, font_size=11, point_size=1, shape_opacity=0.0, text_color="black",
                            always_visible=True, bold=True)


def _place(pl, focus, direction, up, dist=None):
    pl.camera.focal_point = focus
    pl.camera.position = focus + direction * (dist or 150)
    pl.camera.up = up
    if dist is None:
        pl.reset_camera()


def _closeup_dir(ref: tc.Scan, o):
    """Nesneyi yanaktan (arkın dışından) gören, ekseni dik duran kamera yönü."""
    c = ref.centers.mean(0)
    out = o.ref_top - c
    out = out - (out @ o.ref_axis) * o.ref_axis
    n = np.linalg.norm(out)
    if n < 1e-6:
        out = np.cross(o.ref_axis, [1.0, 0, 0])
        n = np.linalg.norm(out)
    return out / n


def render_heatmap_png(path, ref: tc.Scan, res: tc.TestResult, scale: float, tol: float, size=None,
                       geoms=None):
    S, e1, e2 = view_frame(ref)
    c = np.asarray(ref.mesh.center)
    scoped = res.scope == "objects" and res.objects
    s = res.surface
    caption = tr("rep_heat_caption", scope=tr("scope_name_" + res.scope), rms=s["rms_mm"] * 1000,
                 mean=s["mean_mm"] * 1000, tol=tol * 1000, pct=s["within_tol_percent"])
    if not scoped:
        m = heat_mesh(ref, res)
        pl = pv.Plotter(shape=(2, 2), off_screen=True, window_size=size or (2400, 1800), border=False)
        pl.set_background("white")
        views = [(tr("view_occ"), S, e2), (tr("view_front"), -e2 * 0.8 + S * 0.6, S),
                 (tr("view_side_r"), e1 * 0.9 + S * 0.45, S), (tr("view_side_l"), -e1 * 0.9 + S * 0.45, S)]
        for k, (name, d, up) in enumerate(views):
            pl.subplot(k // 2, k % 2)
            add_heat(pl, m, scale, tol, show_bar=(k == 0))
            if k == 0:
                add_object_marks(pl, ref, res, font=14, arrows=False)
            pl.add_text(name, position="upper_left", font_size=12, color="black")
            _place(pl, c, d / np.linalg.norm(d), up)
        pl.subplot(1, 0)
        pl.add_text(caption, position="lower_left", font_size=10, color="black")
        pl.screenshot(str(path))
        pl.close()
        return
    # Kapsam: yalnız implant / tarama gövdeleri.
    # Üst sıra: okluzal ve önden genel görünüm; alt sıra(lar): her gövdenin yakın görünümü (yanak ve damak yönü)
    objs = res.objects
    if getattr(res, "geoms_used", None) is not None:
        geoms_full, geoms = geoms, res.geoms_used
    else:
        geoms_full = geoms
    n = len(objs)
    ncol = max(2, min(n, 4))
    nrow_obj = 2 * int(np.ceil(n / ncol))
    shape = (1 + nrow_obj, 2 * ncol)
    groups = [(0, np.s_[:ncol]), (0, np.s_[ncol:])]
    W = 2600
    H = int(W / (2 * ncol) * 1.25 * nrow_obj + W * 0.42)
    pl = pv.Plotter(shape=shape, groups=groups, off_screen=True, window_size=size or (W, H), border=True,
                    border_color="#dddddd", row_weights=[2.2] + [1] * nrow_obj)
    pl.set_background("white")
    col, rest = heat_parts(ref, res)
    for k, (name, d, up) in enumerate([(tr("view_occ"), S, e2), (tr("view_front"), -e2 * 0.8 + S * 0.6, S)]):
        pl.subplot(0, 0 if k == 0 else ncol)
        add_scoped_heat(pl, ref, res, scale, tol, show_bar=(k == 1))
        if k == 0:
            add_object_marks(pl, ref, res, font=13, arrows=False)
            pl.add_text(caption, position="lower_left", font_size=9, color="black")
        pl.add_text(name, position="upper_left", font_size=11, color="black")
        _place(pl, c, d / np.linalg.norm(d), up)
    full = heat_mesh(ref, res)
    for i, o in enumerate(objs):
        r0 = 1 + 2 * (i // ncol)
        c0 = 2 * (i % ncol)
        # nesnenin kendi üçgenleri: üst merkez çevresindeki maskeli üçgenler
        if geoms is not None and i < len(geoms):
            sel = geoms[i].cells
        else:
            dist = np.linalg.norm(ref.centers - (o.ref_top + o.ref_base) / 2, axis=1)
            sel = np.flatnonzero(res.heat_mask & (dist < 6.0))
        part = full.extract_cells(sel).extract_surface(algorithm="dataset_surface")
        chan = None
        if geoms_full is not None and i < len(geoms_full) and getattr(geoms_full[i], "channel", None) is not None \
                and getattr(res, "channel_excluded", False) and geoms_full[i].channel.size:
            chan = ref.mesh.extract_cells(geoms_full[i].channel).extract_surface(algorithm="dataset_surface")
        out = _closeup_dir(ref, o)
        bounds = part.bounds
        ctr = np.array([(bounds[0] + bounds[1]) / 2, (bounds[2] + bounds[3]) / 2, (bounds[4] + bounds[5]) / 2])
        for j, (lab, dvec) in enumerate([(tr("view_buccal"), out), (tr("view_palatal"), -out)]):
            pl.subplot(r0, c0 + j)
            add_heat(pl, part, scale, tol, show_bar=False)
            if chan is not None:
                pl.add_mesh(chan, color=NEUTRAL_COLOR, smooth_shading=True)
            pl.add_text(f"{o.name} · {lab}", position="upper_left", font_size=10, color="black")
            if j == 0:
                pl.add_text(tr("rep_obj_caption", d=o.d3d_top * 1000, a=o.axis_angle_deg,
                               rms=o.surface_rms * 1000 if np.isfinite(o.surface_rms) else float("nan")),
                            position="lower_left", font_size=9, color="black")
            pl.camera.focal_point = ctr
            pl.camera.position = ctr + dvec * 60
            pl.camera.up = o.ref_axis
            pl.reset_camera(bounds=bounds)
            pl.camera.zoom(1.15)
        # ikinci satır: okluzal (üstten) ve çapraz görünüm
        for j, (lab, dvec, up) in enumerate([(tr("view_occ"), o.ref_axis, out),
                                             (tr("view_mesial"), np.cross(o.ref_axis, out), o.ref_axis)]):
            pl.subplot(r0 + 1, c0 + j)
            add_heat(pl, part, scale, tol, show_bar=False)
            if chan is not None:
                pl.add_mesh(chan, color=NEUTRAL_COLOR, smooth_shading=True)
            pl.add_text(f"{o.name} · {lab}", position="upper_left", font_size=10, color="black")
            pl.camera.focal_point = ctr
            pl.camera.position = ctr + dvec / np.linalg.norm(dvec) * 60
            pl.camera.up = up
            pl.reset_camera(bounds=bounds)
            pl.camera.zoom(1.15)
    pl.screenshot(str(path))
    pl.close()


def render_overlay_png(path, ref: tc.Scan, res: tc.TestResult, size=(2400, 1200)):
    S, e1, e2 = view_frame(ref)
    c = np.asarray(ref.mesh.center)
    pl = pv.Plotter(shape=(1, 2), off_screen=True, window_size=size, border=False)
    pl.set_background("white")
    for k, (name, d, up) in enumerate([(tr("view_occ"), S, e2), (tr("view_front"), -e2 * 0.8 + S * 0.6, S)]):
        pl.subplot(0, k)
        pl.add_mesh(ref.mesh, color=REF_COLOR, smooth_shading=True)
        pl.add_mesh(res.test_mesh_aligned, color=TEST_COLOR, opacity=0.45, smooth_shading=True)
        pl.add_text(f"{name} — {tr('overlay_legend')}", position="upper_left", font_size=11, color="black")
        _place(pl, c, d / np.linalg.norm(d), up)
    pl.screenshot(str(path))
    pl.close()


def render_objects_png(path, ref: tc.Scan, res: tc.TestResult, geoms, size=(2400, 1200)):
    """Sol: nesneler ve eksenler (yeşil: referans, kırmızı: test). Sağ: önden görünüm."""
    S, e1, e2 = view_frame(ref)
    c = np.asarray(ref.mesh.center)
    m = ref.mesh.copy()
    rgb = np.tile(np.array([225, 220, 210], np.uint8), (m.n_cells, 1))
    for k, g in enumerate(geoms):
        col = OBJ_COLORS[k % len(OBJ_COLORS)].lstrip("#")
        rgb[g.cells] = [int(col[i:i + 2], 16) for i in (0, 2, 4)]
    m.cell_data["rgb"] = rgb
    pl = pv.Plotter(shape=(1, 2), off_screen=True, window_size=size, border=False)
    pl.set_background("white")
    for k, (name, d, up) in enumerate([(tr("view_occ"), S, e2), (tr("view_front"), -e2 * 0.8 + S * 0.6, S)]):
        pl.subplot(0, k)
        pl.add_mesh(m, scalars="rgb", rgb=True, smooth_shading=True, opacity=0.9)
        add_object_marks(pl, ref, res, font=14)
        add_anat_frames(pl, [o.ref_top for o in res.objects], [o.frame for o in res.objects], labels=(k == 0))
        pl.add_text(f"{name} — {tr('axes_legend')}\n{tr('anat_legend')}", position="upper_left", font_size=11,
                    color="black")
        _place(pl, c, d / np.linalg.norm(d), up)
    pl.screenshot(str(path))
    pl.close()


def render_definition_png(path, ref: tc.Scan, objects, geoms, size=(1800, 1400)):
    """Nesne tanımlarının kontrol görseli (referans üzerinde)."""
    S, e1, e2 = view_frame(ref)
    c = np.asarray(ref.mesh.center)
    m = ref.mesh.copy()
    rgb = np.tile(np.array([225, 220, 210], np.uint8), (m.n_cells, 1))
    for k, g in enumerate(geoms):
        col = OBJ_COLORS[k % len(OBJ_COLORS)].lstrip("#")
        rgb[g.cells] = [int(col[i:i + 2], 16) for i in (0, 2, 4)]
    m.cell_data["rgb"] = rgb
    pl = pv.Plotter(off_screen=True, window_size=size)
    pl.set_background("white")
    pl.add_mesh(m, scalars="rgb", rgb=True, smooth_shading=True)
    add_object_marks(pl, ref, geoms=geoms, names=[o.name for o in objects], font=18)
    pl.add_text(tr("def_caption") + "\n" + tr("anat_legend"), position="upper_left", font_size=12, color="black")
    _place(pl, c, S, e2)
    pl.screenshot(str(path))
    pl.close()


# ----------------------------------------------------------------------------
# İmplantlar arası görsel (mesafe ve açı sapmaları, ΔD ve Δθ)
# ----------------------------------------------------------------------------

def pair_cmap():
    return LinearSegmentedColormap.from_list("pairs", ["#1e63ff", "#22c3e6", "#2ecc40", "#ffe31a", "#e53935"])


def pair_scale(res: tc.TestResult) -> float:
    m = max([abs(p["distance_diff_mm"]) * 1000 for p in res.pairs] + [0.0])
    for s in (25, 50, 100, 150, 200, 300, 500, 1000):
        if m <= s:
            return float(s)
    return float(np.ceil(m / 500) * 500)


def render_pairs_png(path, ref: tc.Scan, res: tc.TestResult, dpi=200):
    """Okluzal şema: implantları birleştiren çizgiler üzerinde ΔD (µm) ve Δθ (°), yanında tablo."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import Normalize

    S, e1, e2 = view_frame(ref)
    c0 = ref.centers.mean(0)
    proj = lambda p: np.array([(p - c0) @ e1, (p - c0) @ e2])  # noqa: E731
    objs = {o.name: o for o in res.objects}
    sc = pair_scale(res)
    norm = Normalize(-sc, sc)
    cmap = pair_cmap()

    fig = plt.figure(figsize=(16, 8.6))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.25, 1])
    ax = fig.add_subplot(gs[0])
    idx = np.random.default_rng(0).choice(ref.n_cells, min(60000, ref.n_cells), replace=False)
    P = (ref.centers[idx] - c0) @ np.c_[e1, e2]
    ax.scatter(P[:, 0], P[:, 1], s=0.3, c="#d9d4ca", rasterized=True, zorder=0)
    tops2d = np.array([proj(o.ref_top) for o in res.objects]) if res.objects else np.zeros((0, 2))
    span = float(np.ptp(tops2d, axis=0).max()) if len(tops2d) > 1 else 40.0
    rb = 0.035 * span                     # numara rozeti yarıçapı
    obstacles = [q for tp in tops2d for q in (tp, tp + [0, 5.0], tp - [0, 5.5])]
    placed = []
    for num, p in enumerate(res.pairs, 1):
        a, b = proj(objs[p["object_a"]].ref_top), proj(objs[p["object_b"]].ref_top)
        d_um = p["distance_diff_mm"] * 1000
        col = cmap(norm(d_um))
        ax.plot([a[0], b[0]], [a[1], b[1]], color=col, lw=3.4, zorder=2, solid_capstyle="round")
        v = b - a
        best, best_sc = a + 0.5 * v, -1e9
        for t in np.linspace(0.2, 0.8, 25):
            q = a + t * v
            dmin = min([np.linalg.norm(q - r) / (2.4 * rb) for r in placed] +
                       [np.linalg.norm(q - o) / (rb + 3.0) for o in obstacles] + [9.0])
            sc_ = min(dmin, 1.5) - 0.05 * abs(t - 0.5)
            if sc_ > best_sc:
                best, best_sc = q, sc_
        placed.append(best)
        ax.add_patch(plt.Circle(best, rb, fc="white", ec=col, lw=2.2, zorder=4))
        ax.text(best[0], best[1], str(num), ha="center", va="center", fontsize=11, weight="bold", zorder=5)
    for o in res.objects:
        q = proj(o.ref_top)
        ax.add_patch(plt.Circle(q, 2.5, fc="#2f6bff", ec="black", lw=1.2, zorder=5))
        ax.text(q[0], q[1] + 4.0, o.name, ha="center", va="bottom", fontsize=12, weight="bold", zorder=6,
                bbox=dict(boxstyle="round,pad=0.2", fc="#ffffffdd", ec="none"))
        ax.text(q[0], q[1] - 4.0, f"{o.d3d_top * 1000:.0f} µm / {o.axis_angle_deg:.2f}°", ha="center",
                va="top", fontsize=8.5, color="#333333", zorder=6)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.margins(0.08)
    ax.set_title(tr("pairs_title"), fontsize=14, weight="bold")
    sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    cb = fig.colorbar(sm, ax=ax, orientation="horizontal", fraction=0.04, pad=0.02, shrink=0.7)
    cb.set_label("ΔD = D_test − D_ref (µm)")

    ax2 = fig.add_subplot(gs[1])
    ax2.axis("off")
    head = ["#", tr("col_pair"), "D_ref (mm)", "D_test (mm)", "ΔD (µm)", "θ_ref (°)", "θ_test (°)", "Δθ (°)"]
    rows = [[str(i + 1), f"{p['object_a']}–{p['object_b']}", f"{p['ref_distance_mm']:.3f}", f"{p['test_distance_mm']:.3f}",
             f"{p['distance_diff_mm'] * 1000:+.1f}", f"{p['ref_angle_deg']:.2f}", f"{p['test_angle_deg']:.2f}",
             f"{p['angle_diff_deg']:+.3f}"] for i, p in enumerate(res.pairs)]
    if rows:
        dd = np.array([p["distance_diff_mm"] * 1000 for p in res.pairs])
        da = np.array([p["angle_diff_deg"] for p in res.pairs])
        rows.append(["", tr("pairs_mean_abs"), "", "", f"{np.mean(np.abs(dd)):.1f}", "", "", f"{np.mean(np.abs(da)):.3f}"])
        t = ax2.table(cellText=rows, colLabels=head, loc="upper center", cellLoc="center")
        t.auto_set_font_size(False)
        t.set_fontsize(10)
        t.scale(1, 1.75)
        t.auto_set_column_width(list(range(len(head))))
        for (r, cidx), cell in t.get_celld().items():
            if r == 0:
                cell.set_facecolor("#2f6bff"); cell.set_text_props(color="white", weight="bold")
            elif r == len(rows):
                cell.set_facecolor("#eef2ff"); cell.set_text_props(weight="bold")
            elif cidx in (0, 4):
                cell.set_facecolor(cmap(norm(dd[r - 1]))[:3] + (0.35,))
    ax2.text(0.0, 0.02, tr("pairs_note"), transform=ax2.transAxes, fontsize=9, color="#444444", va="bottom",
             wrap=True)
    fig.suptitle(f"{tr('pairs_suptitle')}: {Path(res.test_path).name}", fontsize=12, color="#444444", y=0.995)
    fig.tight_layout()
    fig.savefig(str(path), dpi=dpi, facecolor="white")
    plt.close(fig)


def add_pair_lines(pl, res: tc.TestResult, font=13, text_color="black"):
    """3B görünümde implantları birleştiren, ΔD ile renklendirilmiş çizgiler ve etiketler."""
    objs = {o.name: o for o in res.objects}
    sc = pair_scale(res)
    cmap = pair_cmap()
    pts, labels = [], []
    for p in res.pairs:
        a = objs[p["object_a"]].ref_top
        b = objs[p["object_b"]].ref_top
        d_um = p["distance_diff_mm"] * 1000
        col = cmap((d_um + sc) / (2 * sc))[:3]
        pl.add_mesh(pv.Tube(pointa=a, pointb=b, radius=0.35, n_sides=12), color=col)
        pts.append((a + b) / 2)
        # VTK yazı tipinde θ karakteri yok; 3B görünümde "Δaçı" kullanılır
        labels.append(f"ΔD {d_um:+.0f} µm\n{tr('delta_angle')} {p['angle_diff_deg']:+.2f}°")
    if pts:
        pl.add_point_labels(pts, labels, font_size=font, point_size=1, shape_opacity=0.8, text_color=text_color,
                            always_visible=True)
    tops = [o.ref_top for o in res.objects]
    if tops:
        pl.add_point_labels([t + o.ref_axis * 3.0 for t, o in zip(tops, res.objects)],
                            [o.name for o in res.objects], font_size=font + 2, point_size=1, shape_opacity=0.9,
                            text_color=text_color, always_visible=True, shape_color="#9fc0ff")
