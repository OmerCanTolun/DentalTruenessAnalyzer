"""Dental Trueness Analyzer — çekirdek (GUI'den bağımsız).

Akış:
    1. Referans (kontrol, ağız dışı tarayıcı) ve test STL'leri yüklenir.
    2. Test taraması referansa otomatik üst üste bindirilir:
       ana eksen hipotezleri + trimmed point-to-plane ICP (best-fit).
    3. Yüzey sapması: referans yüzeyinden hizalanmış test yüzeyine işaretli mesafe
       (+ = test dışarıda, − = test içeride) → ısı haritası ve RMS/ortalama/yüzde metrikleri.
    4. Nesne sapması: referansta tanımlanan her nesne (tarama gövdesi/abutment/analog
       için silindir, diş veya alan için serbest bölge) test yüzeyine ayrıca lokal ICP ile
       oturtulur. Bu lokal dönüşümden
         - lineer sapma: üst merkez noktasının ve taban noktasının yer değiştirmesi
           (dX, dY, dZ, 3B, eksenel, yanal),
         - açısal sapma: nesne ekseninin eğim açısı ve toplam dönme açısı
       hesaplanır.
    5. Nesneler arası mesafe ve açı farkları (hizalamadan bağımsız ölçütler).
"""
from __future__ import annotations

import csv
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import pyvista as pv
from scipy.spatial import cKDTree

from i18n import tr

ProgressFn = Optional[Callable[[str], None]]


def _log(progress: ProgressFn, msg: str):
    if progress:
        progress(msg)


# ----------------------------------------------------------------------------
# Mesh yardımcıları
# ----------------------------------------------------------------------------

def faces_of(mesh: pv.PolyData) -> np.ndarray:
    return mesh.faces.reshape(-1, 4)[:, 1:].astype(np.int64)


def cell_adjacency(faces: np.ndarray):
    """Kenar paylaşan hücre çiftleri ve sınır (kenar) hücreleri."""
    n = len(faces)
    e = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    e.sort(axis=1)
    cid = np.tile(np.arange(n), 3)
    key = e[:, 0] * (faces.max() + 1) + e[:, 1]
    order = np.argsort(key, kind="stable")
    key_s, cid_s = key[order], cid[order]
    same = key_s[1:] == key_s[:-1]
    pairs = np.c_[cid_s[:-1][same], cid_s[1:][same]]
    uniq, counts = np.unique(key, return_counts=True)
    border_cells = np.unique(cid[np.isin(key, uniq[counts == 1])])
    return pairs, border_cells


def neighbor_lists(n_cells: int, pairs: np.ndarray):
    idx = np.r_[pairs[:, 0], pairs[:, 1]]
    nb = np.r_[pairs[:, 1], pairs[:, 0]]
    order = np.argsort(idx, kind="stable")
    idx, nb = idx[order], nb[order]
    starts = np.searchsorted(idx, np.arange(n_cells + 1))
    return nb, starts


@dataclass
class Scan:
    path: str
    mesh: pv.PolyData
    centers: np.ndarray
    normals: np.ndarray
    areas: np.ndarray
    nb: np.ndarray
    starts: np.ndarray
    border: np.ndarray
    up: np.ndarray            # okluzal / insizal yön (yerleştirme ekseni tahmini)
    _tree: object = None

    @property
    def tree(self) -> cKDTree:
        if self._tree is None:
            self._tree = cKDTree(self.centers)
        return self._tree

    @property
    def n_cells(self) -> int:
        return self.mesh.n_cells


def load_scan(path, progress: ProgressFn = None) -> Scan:
    _log(progress, tr("log_loading", name=Path(path).name))
    mesh = pv.read(str(path))
    if not isinstance(mesh, pv.PolyData):
        mesh = mesh.extract_surface()
    mesh = mesh.triangulate().clean(tolerance=1e-6)
    if mesh.n_cells == 0:
        raise ValueError(tr("no_triangles", path=path))
    # Çok küçük kopuk parçaları at (tarama artıkları)
    conn = mesh.connectivity("all")
    rid = np.asarray(conn.cell_data["RegionId"])
    counts = np.bincount(rid)
    keep = np.flatnonzero(counts >= max(50, 0.002 * mesh.n_cells))
    if keep.size < counts.size:
        mesh = conn.extract_cells(np.flatnonzero(np.isin(rid, keep))).extract_surface(
            algorithm="dataset_surface").triangulate().clean()
        for k in ("RegionId", "vtkOriginalCellIds", "vtkOriginalPointIds"):
            mesh.cell_data.pop(k, None); mesh.point_data.pop(k, None)
    faces = faces_of(mesh)
    pairs, border = cell_adjacency(faces)
    closed = border.size == 0
    mesh = mesh.compute_normals(cell_normals=True, point_normals=True, consistent_normals=True,
                                auto_orient_normals=closed, inplace=False)
    centers = np.asarray(mesh.cell_centers().points, float)
    normals = np.asarray(mesh.cell_data["Normals"], float)
    areas = np.asarray(mesh.compute_cell_sizes(length=False, area=True, volume=False).cell_data["Area"], float)
    up = (normals * areas[:, None]).sum(0)
    up = up / (np.linalg.norm(up) + 1e-12)
    if not closed and border.size:
        # Açık taramada kesik kenar (taban) yukarı yönün tersinde kalmalıdır
        hb = (centers[border] - centers.mean(0)) @ up
        if np.median(hb) > 0:
            mesh = mesh.compute_normals(cell_normals=True, point_normals=True, consistent_normals=True,
                                        flip_normals=True, auto_orient_normals=False, inplace=False)
            normals = np.asarray(mesh.cell_data["Normals"], float)
            up = -up
    nb, starts = neighbor_lists(mesh.n_cells, pairs)
    return Scan(str(path), mesh, centers, normals, areas, nb, starts, border, up)


# ----------------------------------------------------------------------------
# Rijit dönüşüm yardımcıları
# ----------------------------------------------------------------------------

def apply_points(points: np.ndarray, M: np.ndarray) -> np.ndarray:
    return points @ M[:3, :3].T + M[:3, 3]


def apply_dirs(dirs: np.ndarray, M: np.ndarray) -> np.ndarray:
    return dirs @ M[:3, :3].T


def _rot_from_vec(w):
    th = np.linalg.norm(w)
    if th < 1e-12:
        return np.eye(3)
    k = w / th
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K


def rotation_angle_deg(R: np.ndarray) -> float:
    return float(np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))))


def angle_between_deg(a, b) -> float:
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b)
    return float(np.degrees(np.arccos(np.clip(a @ b, -1, 1))))


def transformed_mesh(mesh: pv.PolyData, M: np.ndarray) -> pv.PolyData:
    m = mesh.copy()
    m.points = apply_points(np.asarray(mesh.points), M)
    if "Normals" in m.cell_data:
        m.cell_data["Normals"] = apply_dirs(np.asarray(mesh.cell_data["Normals"]), M)
    if "Normals" in m.point_data:
        m.point_data["Normals"] = apply_dirs(np.asarray(mesh.point_data["Normals"]), M)
    return m


def icp_p2plane(src: np.ndarray, tgt_tree: cKDTree, tgt: np.ndarray, tgt_n: np.ndarray,
                init: np.ndarray = None, trim: float = 0.9, iterations: int = 60,
                max_dist: float = 2.0, min_dist: float = 0.3):
    """Trimmed point-to-plane ICP (src → tgt). Dönüşüm, RMSE (mm), örtüşme oranı döner."""
    M = np.eye(4) if init is None else init.copy()
    prev = np.inf
    for _ in range(iterations):
        p = apply_points(src, M)
        d, j = tgt_tree.query(p, k=1, distance_upper_bound=max_dist)
        ok = np.isfinite(d)
        if ok.sum() < 30:
            d, j = tgt_tree.query(p, k=1)
            ok = np.ones(len(d), bool)
        idx = np.flatnonzero(ok)
        keep = idx[np.argsort(d[idx])[: max(30, int(trim * len(idx)))]]
        pk, qk, nk = p[keep], tgt[j[keep]], tgt_n[j[keep]]
        r = np.einsum("ij,ij->i", pk - qk, nk)
        A = np.c_[np.cross(pk, nk), nk]
        x, *_ = np.linalg.lstsq(A, -r, rcond=None)
        step = np.eye(4)
        step[:3, :3] = _rot_from_vec(x[:3])
        step[:3, 3] = x[3:]
        M = step @ M
        rmse = float(np.sqrt(np.mean(r ** 2)))
        if abs(prev - rmse) < 1e-7 and np.linalg.norm(x) < 1e-7:
            break
        prev = rmse
        max_dist = max(min_dist, min(max_dist, 6 * rmse + 0.1))
    p = apply_points(src, M)
    d, j = tgt_tree.query(p, k=1)
    pd_ = np.abs(np.einsum("ij,ij->i", p - tgt[j], tgt_n[j]))
    kept = np.sort(pd_)[: max(30, int(trim * len(pd_)))]
    rmse = float(np.sqrt(np.mean(kept ** 2)))
    overlap = float(np.mean((d <= 0.6) & (pd_ <= max(0.1, 3 * rmse))))
    return M, rmse, overlap


def _sample(n_total: int, n: int, seed=0, weights=None) -> np.ndarray:
    if n_total <= n:
        return np.arange(n_total)
    rng = np.random.default_rng(seed)
    p = None if weights is None else weights / weights.sum()
    return np.sort(rng.choice(n_total, n, replace=False, p=p))


def _pca_frame(pts: np.ndarray, w: np.ndarray):
    c = (pts * w[:, None]).sum(0) / w.sum()
    X = (pts - c) * np.sqrt(w[:, None])
    _, _, Vt = np.linalg.svd(X, full_matrices=False)
    E = Vt.T
    if np.linalg.det(E) < 0:
        E[:, 2] *= -1
    return c, E


def _skew_sign(pts, c, E, w):
    """Ana eksenlerdeki çarpıklık işareti: simetrik olmayan modelde eksen yönünü sabitler."""
    q = (pts - c) @ E
    return np.sign((w[:, None] * q ** 3).sum(0) + 1e-12)


# ----------------------------------------------------------------------------
# Global üst üste bindirme (best-fit)
# ----------------------------------------------------------------------------

@dataclass
class GlobalAlign:
    matrix: np.ndarray       # test → referans
    rmse: float
    overlap: float
    method: str
    n_hypotheses: int


def global_align(ref: Scan, test: Scan, exclude_ref_cells: np.ndarray = None,
                 progress: ProgressFn = None, initial: np.ndarray = None) -> GlobalAlign:
    """Test taramasını referansa oturtur. Önce kaba hizalama (ana eksen hipotezleri),
    ardından trimmed point-to-plane ICP."""
    ref_mask = np.ones(ref.n_cells, bool)
    if exclude_ref_cells is not None and len(exclude_ref_cells):
        ref_mask[exclude_ref_cells] = False
    ref_ids = np.flatnonzero(ref_mask)
    tgt_tree = cKDTree(ref.centers[ref_ids])
    tgt, tgt_n = ref.centers[ref_ids], ref.normals[ref_ids]

    s_small = _sample(test.n_cells, 1500, seed=1, weights=test.areas)
    s_big = _sample(test.n_cells, 25000, seed=2, weights=test.areas)

    candidates = []
    if initial is not None:
        candidates.append(("init", initial))
    # Aynı koordinat sistemi (aynı tarayıcı/yazılım) olasılığı
    candidates.append(("identity", np.eye(4)))
    # Ana eksen (PCA) hipotezleri
    cr, Er = _pca_frame(ref.centers, ref.areas)
    ct, Et = _pca_frame(test.centers, test.areas)
    sr = _skew_sign(ref.centers, cr, Er, ref.areas)
    st = _skew_sign(test.centers, ct, Et, test.areas)
    signs = [np.array(s) for s in ([1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1])]
    # Çarpıklık işaretlerinin önerdiği hipotez önce denenir
    pref = sr * st
    if np.prod(pref) < 0:
        pref[2] *= -1
    signs.sort(key=lambda s: -float(s @ pref))
    perms = [(0, 1, 2), (1, 0, 2), (0, 2, 1), (2, 1, 0), (1, 2, 0), (2, 0, 1)]
    for pi, perm in enumerate(perms):
        for s in signs:
            Etp = Et[:, perm] * s
            if np.linalg.det(Etp) < 0:
                continue
            R = Er @ Etp.T
            M = np.eye(4); M[:3, :3] = R; M[:3, 3] = cr - R @ ct
            candidates.append((f"pca{pi}", M))
    # Yukarı yönler eşleştirilerek dönme açısı taraması
    for ang in np.radians(np.arange(0, 360, 30)):
        v = np.cross(test.up, ref.up)
        s_, c_ = np.linalg.norm(v), test.up @ ref.up
        R0 = _rot_from_vec(v / s_ * np.arctan2(s_, c_)) if s_ > 1e-9 else (np.eye(3) if c_ > 0 else -np.eye(3))
        R = _rot_from_vec(ref.up * ang) @ R0
        M = np.eye(4); M[:3, :3] = R; M[:3, 3] = cr - R @ ct
        candidates.append(("up", M))

    _log(progress, tr("log_coarse", n=len(candidates)))
    src_small = test.centers[s_small]
    sub = _sample(len(ref_ids), 40000, seed=4)
    sub_tree = cKDTree(tgt[sub])
    scored = []
    for name, M0 in candidates:
        M, rmse, ov = icp_p2plane(src_small, sub_tree, tgt[sub], tgt_n[sub], init=M0, trim=0.8,
                                  iterations=25, max_dist=8.0, min_dist=0.5)
        scored.append((rmse / max(ov, 1e-3) ** 2, name, M))
    scored.sort(key=lambda x: x[0])
    _log(progress, tr("log_fine"))
    best = None
    for _, name, M0 in scored[:3]:
        M, rmse, ov = icp_p2plane(test.centers[s_big], tgt_tree, tgt, tgt_n, init=M0, trim=0.9,
                                  iterations=80, max_dist=2.0, min_dist=0.25)
        score = rmse / max(ov, 1e-3) ** 2
        if best is None or score < best[0]:
            best = (score, name, M, rmse, ov)
    _, name, M, rmse, ov = best
    rmse, ov = alignment_quality(ref, test, M)
    return GlobalAlign(M, rmse, ov, name, len(candidates))


def alignment_quality(ref: Scan, test: Scan, M: np.ndarray, inlier: float = 0.2):
    """Hizalama kalitesi: test noktalarının referans yüzeyine nokta-düzlem uzaklığı.
    RMSE: 0,2 mm içindeki (eşleşen) noktalar; örtüşme: eşleşen nokta oranı."""
    s = _sample(test.n_cells, 30000, seed=7, weights=test.areas)
    p = apply_points(test.centers[s], M)
    d, j = ref.tree.query(p, k=1, distance_upper_bound=1.0)
    ok = np.isfinite(d)
    pd_ = np.full(len(p), np.inf)
    pd_[ok] = np.abs(np.einsum("ij,ij->i", p[ok] - ref.centers[j[ok]], ref.normals[j[ok]]))
    inl = pd_ <= inlier
    rmse = float(np.sqrt(np.mean(pd_[inl] ** 2))) if inl.any() else float("nan")
    return rmse, float(inl.mean())


# ----------------------------------------------------------------------------
# Yüzey sapması
# ----------------------------------------------------------------------------

def surface_deviation(ref: Scan, test_aligned: pv.PolyData, test_border: np.ndarray,
                      max_valid: float = 1.0) -> np.ndarray:
    """Her referans üçgeninden hizalanmış test yüzeyine işaretli mesafe (mm).
    + : test yüzeyi referansın dışında (fazla), − : içinde (eksik). Karşılığı yoksa NaN."""
    cell_ids, closest = test_aligned.find_closest_cell(ref.centers, return_closest_point=True)
    vec = closest - ref.centers
    dist = np.linalg.norm(vec, axis=1)
    sign = np.sign(np.einsum("ij,ij->i", vec, ref.normals))
    sign[sign == 0] = 1
    signed = sign * dist
    valid = dist <= max_valid
    if test_border is not None and test_border.size:
        valid &= ~np.isin(cell_ids, test_border)
    signed[~valid] = np.nan
    return signed


def deviation_stats(values: np.ndarray, areas: np.ndarray, tol: float) -> dict:
    ok = np.isfinite(values)
    v, a = values[ok], areas[ok]
    if v.size == 0:
        return {k: float("nan") for k in ("rms_mm", "mean_mm", "mean_abs_mm", "sd_mm", "mean_pos_mm",
                                          "mean_neg_mm", "max_pos_mm", "max_neg_mm", "p95_abs_mm",
                                          "within_tol_percent", "matched_area_percent")}
    w = a / a.sum()
    mean = float(w @ v)
    pos, neg = v > 0, v < 0
    return {
        "rms_mm": float(np.sqrt(w @ v ** 2)),
        "mean_mm": mean,
        "mean_abs_mm": float(w @ np.abs(v)),
        "sd_mm": float(np.sqrt(w @ (v - mean) ** 2)),
        "mean_pos_mm": float(np.average(v[pos], weights=a[pos])) if pos.any() else 0.0,
        "mean_neg_mm": float(np.average(v[neg], weights=a[neg])) if neg.any() else 0.0,
        "max_pos_mm": float(v.max()),
        "max_neg_mm": float(v.min()),
        "p95_abs_mm": float(np.percentile(np.abs(v), 95)),
        "within_tol_percent": float(100 * w[np.abs(v) <= tol].sum()),
        "matched_area_percent": float(100 * a.sum() / areas.sum()),
    }


# ----------------------------------------------------------------------------
# Ölçüm nesneleri (tarama gövdesi / abutment / analog / diş / bölge)
# ----------------------------------------------------------------------------

KINDS = ("cylinder", "region")


@dataclass
class ObjectDef:
    """Referans üzerinde tanımlanan ölçüm nesnesi. JSON'a yazılabilir."""
    name: str
    kind: str                 # "cylinder" | "region"
    seed: list                # referans üzerinde tıklanan nokta (x, y, z)
    radius: float = 4.0       # serbest bölge yarıçapı (mm)
    max_length: float = 14.0  # silindir için en fazla boy (mm)


@dataclass
class ObjectGeom:
    cells: np.ndarray
    axis: np.ndarray          # birim vektör, nesnenin üst (okluzal) ucuna doğru
    top: np.ndarray           # üst merkez noktası
    base: np.ndarray          # taban (servikal) merkez noktası
    centroid: np.ndarray
    radius_fit: float
    fit_residual: float
    length: float
    ok: bool
    note: str = ""
    top_area: float = float("nan")
    top_flatness: float = float("nan")
    channel: np.ndarray = None     # vida kanalı üçgenleri (cells alt kümesi)
    hole_radius: float = float("nan")

    def measured_cells(self, exclude_channel: bool) -> np.ndarray:
        """Ölçümde kullanılan üçgenler; istenirse vida kanalı çıkarılır."""
        if exclude_channel and self.channel is not None and self.channel.size:
            return np.setdiff1d(self.cells, self.channel, assume_unique=False)
        return self.cells


def _grow(scan: Scan, seed_cell: int, allow: np.ndarray) -> np.ndarray:
    sel = np.zeros(scan.n_cells, bool)
    if not allow[seed_cell]:
        allow = allow.copy(); allow[seed_cell] = True
    sel[seed_cell] = True
    front = np.array([seed_cell])
    nb, st = scan.nb, scan.starts
    while front.size:
        lo, hi = st[front], st[front + 1]
        cnt = hi - lo
        if cnt.sum() == 0:
            break
        idx = np.repeat(lo, cnt) + (np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt))
        cand = np.unique(nb[idx])
        cand = cand[allow[cand] & ~sel[cand]]
        sel[cand] = True
        front = cand
    return np.flatnonzero(sel)


def _fit_circle(xy: np.ndarray, w: np.ndarray = None):
    """Ağırlıklı, aykırı değere dayanıklı en küçük kareler çemberi (Kasa + yeniden ağırlıklandırma)."""
    w = np.ones(len(xy)) if w is None else w.copy()
    c, r = xy.mean(0), 1.0
    for _ in range(6):
        A = np.c_[2 * xy, np.ones(len(xy))]
        b = (xy ** 2).sum(1)
        sw = np.sqrt(w)
        sol, *_ = np.linalg.lstsq(A * sw[:, None], b * sw, rcond=None)
        c = sol[:2]
        r = float(np.sqrt(max(sol[2] + c @ c, 1e-9)))
        res = np.linalg.norm(xy - c, axis=1) - r
        s = 1.4826 * np.median(np.abs(res)) + 1e-4
        w = w * 0 + 1.0 / (1.0 + (res / (2.5 * s)) ** 2)
    return c, r, res


def _perp_basis(a):
    t = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 1.0, 0])
    u = np.cross(a, t); u /= np.linalg.norm(u)
    v = np.cross(a, u)
    return u, v


def _axis_from_normals(normals, areas, a0, iters=6):
    a = a0 / np.linalg.norm(a0)
    for _ in range(iters):
        side = np.abs(normals @ a) < 0.45
        if side.sum() < 20:
            break
        n, w = normals[side], areas[side]
        Cm = (n * w[:, None]).T @ n
        evals, evecs = np.linalg.eigh(Cm)
        a_new = evecs[:, 0]
        if a_new @ a < 0:
            a_new = -a_new
        if angle_between_deg(a_new, a) < 0.01:
            a = a_new
            break
        a = a_new
    return a


def segment_cylinder(scan: Scan, seed_point, max_length: float = 14.0) -> ObjectGeom:
    """Modelden çıkıntı yapan, üst yüzeyi düz nesne (tarama gövdesi, abutment, analog).

    1. Tohum çevresindeki yan yüzey normallerinden eksen (normallere en dik yön).
    2. Eksen yönünde en yüksek düz üst yüzey → üst merkez noktası.
    3. Üst yüzey ve yan duvarların yanal genişliğinden nesne yarıçapı.
    4. Bu silindir hacmi içinde tohuma bağlı üçgenler = nesne yüzeyi."""
    seed_point = np.asarray(seed_point, float)
    seed_cell = int(scan.tree.query(seed_point)[1])
    C, Nn, A = scan.centers, scan.normals, scan.areas
    near = np.linalg.norm(C - C[seed_cell], axis=1) < 4.0
    patch = _grow(scan, seed_cell, near)
    a = _axis_from_normals(Nn[patch], A[patch], scan.up)
    if a @ scan.up < 0:
        a = -a
    result = None
    for it in range(4):
        h = C @ a
        lat_vec = C - np.outer(h, a)
        p0 = lat_vec[seed_cell]
        lat_seed = np.linalg.norm(lat_vec - p0, axis=1)
        # Üst yüzey: tohumun 3,5 mm yanal çevresindeki en yüksek, eksene bakan düz bölge
        zone = _grow(scan, seed_cell, (lat_seed < 3.5) & (h > h[seed_cell] - max_length))
        h_top = float(np.percentile(h[zone], 99.7))
        top_cand = zone[(h[zone] > h_top - 0.35) & (Nn[zone] @ a > 0.85)]
        if top_cand.size < 10:
            top_cand = zone[np.argsort(-h[zone])[:50]]
        # Yalnız en büyük bağlı üst yüzey parçası
        mask = np.zeros(scan.n_cells, bool); mask[top_cand] = True
        start_c = top_cand[np.argmax(h[top_cand])]
        top_cells = _grow(scan, start_c, mask)
        if A[top_cells].sum() < 0.5 * A[top_cand].sum():
            top_cells = top_cand
        c_lat = (lat_vec[top_cells] * A[top_cells, None]).sum(0) / A[top_cells].sum()
        h_top = float(np.average(h[top_cells], weights=A[top_cells]))
        u, v = _perp_basis(a)
        fit_res = float("nan")
        r_wall = None
        for _k in range(2):
            lat = np.linalg.norm(lat_vec - c_lat, axis=1)
            radial = (lat_vec - c_lat) / (lat[:, None] + 1e-9)
            # Dış yan duvar: eksene dik ve dışa bakan normaller (vida kanalı içi içe bakar)
            wall = zone[(np.abs(Nn[zone] @ a) < 0.35) & (np.einsum("ij,ij->i", Nn[zone], radial[zone]) > 0.5)
                        & (h[zone] < h_top - 0.4) & (h[zone] > h_top - 6.0) & (lat[zone] < 4.5)]
            if wall.size < 40:
                break
            xy = np.c_[lat_vec[wall] @ u, lat_vec[wall] @ v]
            c2, r_fit, res = _fit_circle(xy, A[wall])
            fr = float(1.4826 * np.median(np.abs(res)))
            if not (0.8 <= r_fit <= 6.0) or fr > 0.15:
                break
            c_lat = c2[0] * u + c2[1] * v
            r_wall, fit_res = r_fit, fr
        lat = np.linalg.norm(lat_vec - c_lat, axis=1)
        radial = (lat_vec - c_lat) / (lat[:, None] + 1e-9)
        r_top = float(np.percentile(lat[top_cells], 98))
        r_obj = r_wall if r_wall is not None else r_top
        R = max(r_obj, r_top) + 0.2
        outward = np.einsum("ij,ij->i", Nn, radial)
        allow = (lat <= R) & (h <= h_top + 0.5) & (h >= h_top - max_length)
        # Dış kabukta yalnız dışa bakan yan yüzeyler (dişeti / model tabanı / dişeti kanalı hariç);
        # üst kenardaki pah bölgesi serbest
        shell = lat > 0.8 * r_obj
        allow &= ~(shell & (h < h_top - 1.0) & ~((outward > 0.3) & (np.abs(Nn @ a) < 0.6)))
        cells = _grow(scan, start_c, allow)
        a_new = _axis_from_normals(Nn[cells], A[cells], a)
        result = (cells, top_cells, c_lat, h_top, r_obj, fit_res)
        if angle_between_deg(a_new, a) < 0.05:
            break
        a = a_new
    cells, top_cells, c_lat, h_top, r_obj, fit_res = result
    h = C[cells] @ a
    base_h = float(np.percentile(h, 1.0))
    top = c_lat + a * h_top
    base = c_lat + a * base_h
    flat = float(np.sqrt(np.average((C[top_cells] @ a - h_top) ** 2, weights=A[top_cells])))
    length = h_top - base_h
    top_area = float(A[top_cells].sum())
    ok = bool(0.8 <= r_obj <= 6.0 and length >= 2.0 and len(cells) >= 200 and top_area >= 1.0)
    note = "" if ok else tr("cyl_weak")
    geom = ObjectGeom(cells, a, top, base, C[cells].mean(0), float(r_obj), fit_res, float(length), ok, note)
    geom.top_area = top_area
    geom.top_flatness = flat
    # --- Vida kanalı (screw access channel): üst yüzeydeki deliğin içi
    rel = C[cells] - c_lat
    hh = rel @ a
    latv = rel - np.outer(hh, a)
    lat = np.linalg.norm(latv, axis=1)
    lat_top = np.linalg.norm((C[top_cells] - c_lat) - np.outer((C[top_cells] - c_lat) @ a, a), axis=1)
    r_hole = float(np.percentile(lat_top, 1.0)) if top_cells.size else 0.0
    if 0.3 <= r_hole <= 0.8 * r_obj:
        outward = np.einsum("ij,ij->i", Nn[cells], latv / (lat[:, None] + 1e-9))
        below = hh < h_top - 0.03
        ch = below & ((lat < r_hole + 0.12) | ((outward < -0.3) & (lat < 0.9 * r_obj)))
        geom.channel = cells[ch]
        geom.hole_radius = r_hole
    return geom


def segment_region(scan: Scan, seed_point, radius: float = 4.0) -> ObjectGeom:
    seed_point = np.asarray(seed_point, float)
    seed_cell = int(scan.tree.query(seed_point)[1])
    allow = np.linalg.norm(scan.centers - seed_point, axis=1) <= radius
    cells = _grow(scan, seed_cell, allow)
    a = scan.up.copy()
    pts = scan.centers[cells]
    h = pts @ a
    cen = (pts * scan.areas[cells, None]).sum(0) / scan.areas[cells].sum()
    top = cen + a * (np.percentile(h, 99) - cen @ a)
    base = cen + a * (np.percentile(h, 1) - cen @ a)
    ok = len(cells) >= 100
    return ObjectGeom(cells, a, top, base, cen, float(radius), float("nan"),
                      float(np.percentile(h, 99) - np.percentile(h, 1)), ok, "" if ok else tr("region_small"))


def segment_object(scan: Scan, obj: ObjectDef) -> ObjectGeom:
    if obj.kind == "cylinder":
        return segment_cylinder(scan, obj.seed, obj.max_length)
    return segment_region(scan, obj.seed, obj.radius)


def auto_detect_cylinders(scan: Scan, progress: ProgressFn = None, max_objects: int = 12,
                          r_range=(1.2, 3.8), max_residual: float = 0.08, min_length: float = 3.0):
    """Modelden çıkıntı yapan silindirik nesneleri (tarama gövdesi, analog, abutment) bulur."""
    _log(progress, tr("log_autodetect"))
    h = scan.centers @ scan.up
    order = np.argsort(-h)
    blocked = np.zeros(scan.n_cells, bool)
    found = []
    tried = 0
    h_floor = np.percentile(h, 40)
    for i in order:
        if blocked[i] or h[i] < h_floor:
            continue
        tried += 1
        if tried > 60 or len(found) >= max_objects:
            break
        g = segment_cylinder(scan, scan.centers[i])
        # Çevreyi engelle (aynı nesneyi tekrar denememek için)
        rel = scan.centers - scan.centers[i]
        lateral = np.linalg.norm(rel - np.outer(rel @ scan.up, scan.up), axis=1)
        blocked |= lateral < max(3.0, (g.radius_fit if np.isfinite(g.radius_fit) else 2.0) + 1.0)
        blocked[g.cells] = True
        good = (g.ok and r_range[0] <= g.radius_fit <= r_range[1] and np.isfinite(g.fit_residual)
                and g.fit_residual <= max_residual and g.top_flatness <= max_residual
                and g.top_area >= 2.0 and g.length >= min_length)
        if good and any(np.linalg.norm(g.top - g2.top) < 2.0 for _, g2 in found):
            good = False
        if good:
            # Tohumu üst yüzeyin merkezine yakın, nesnenin üzerinde bir noktaya taşı
            cells_top = g.cells[np.argsort(-(scan.centers[g.cells] @ g.axis))[:30]]
            seed = scan.centers[cells_top].mean(0)
            seed = scan.centers[g.cells[np.argmin(np.linalg.norm(scan.centers[g.cells] - seed, axis=1))]]
            g = segment_cylinder(scan, seed)
            found.append((seed, g))
    # Ark boyunca sıralama: referans yukarı yönüne dik düzlemde açısal sıra
    if found:
        c = scan.centers.mean(0)
        u, v = _perp_basis(scan.up)
        ang = [np.arctan2((s - c) @ v, (s - c) @ u) for s, _ in found]
        found = [found[k] for k in np.argsort(ang)]
    return found


# ----------------------------------------------------------------------------
# Anatomik koordinat sistemi (M-D, B-L, C-A)
# ----------------------------------------------------------------------------

@dataclass
class AnatFrame:
    """Bir implant için anatomik eksenler (referans STL koordinatlarında birim vektörler).
    md: mezio-distal, + = distal (ark ortasından uzağa)
    bl: bukko-lingual, + = bukkal/vestibül (ark dışına)
    ca: servikal-apikal = implant ekseni, + = koronal/okluzal"""
    md: np.ndarray
    bl: np.ndarray
    ca: np.ndarray
    method: str
    sign_reliable: bool


def anatomical_frames(ref: Scan, geoms: list) -> list:
    """Her nesne için M-D / B-L / C-A eksenlerini belirler.

    Okluzal düzlem: implant eksenlerinin ortalamasına dik düzlem.
    Ark eğrisi: ≥3 implantta, üst merkez noktalarının düzlemdeki izdüşümlerine en küçük kareler ile
    uydurulan ikinci derece eğri t = a·s² + b·s + c (s, t: noktaların ana eksen çerçevesi).
    M-D: eğrinin implant noktasındaki teğeti (implant eksenine dik); distal = eğri tepe noktasından
    (ark ortası) uzaklaşan yön. B-L: C-A × M-D'ye dik yön; bukkal = eğrinin dış (dışbükey) tarafı.
    <3 implantta teğet, implant çevresindeki ark sırtının yerel ana doğrultusundan bulunur ve
    lingual = model ağırlık merkezine doğru yön alınır (M-D işareti bu durumda anatomik değildir)."""
    if not geoms:
        return []
    axes = np.array([g.axis for g in geoms], float)
    nrm = axes.mean(0)
    if nrm @ ref.up < 0:
        nrm = -nrm
    nrm = nrm / (np.linalg.norm(nrm) + 1e-12)
    u, v = _perp_basis(nrm)
    tops = np.array([g.top for g in geoms], float)
    o = tops.mean(0)
    to2 = lambda P: np.c_[(P - o) @ u, (P - o) @ v]  # noqa: E731
    to3 = lambda d: d[0] * u + d[1] * v              # noqa: E731
    T = to2(tops)
    w_all = ref.areas / ref.areas.sum()
    cen2 = (to2(ref.centers) * w_all[:, None]).sum(0)
    n = len(geoms)
    tang2, inward2, rel, method = [], [], [], ""
    a = b = 0.0
    if n >= 3:
        m = T.mean(0)
        _, _, Vt = np.linalg.svd(T - m)
        e1, e2 = Vt[0], Vt[1]
        s_ = (T - m) @ e1
        t_ = (T - m) @ e2
        a, b, _c = np.polyfit(s_, t_, 2) if n >= 3 else (0.0, 0.0, 0.0)
        span = max(np.ptp(s_), 1e-6)
        curved = abs(a) * span ** 2 > 0.5          # en az ~0,5 mm sapma: gerçek bir eğri
        s_v = -b / (2 * a) if abs(a) > 1e-9 else np.nan
        method = "arch_curve"
        for k in range(n):
            d = e1 + (2 * a * s_[k] + b) * e2
            d = d / np.linalg.norm(d)
            if curved:
                inn = np.array([-d[1], d[0]])
                # içbükey (ark içi) taraf: eğrilik merkezi tarafı
                if (inn @ e2) * np.sign(a) < 0:
                    inn = -inn
            else:
                inn = np.array([-d[1], d[0]])
                if (cen2 - T[k]) @ inn < 0:
                    inn = -inn
            if curved and np.isfinite(s_v):
                sg = np.sign(s_[k] - s_v) or 1.0
                # ark ortasına 3 mm'den yakın implantta distal yön belirsizdir
                rel.append(bool(abs(s_[k] - s_v) >= 3.0))
            else:
                sg = 1.0
                rel.append(False)
            tang2.append(d * sg)
            inward2.append(inn)
    else:
        method = "local_ridge"
        h = ref.centers @ nrm
        P2 = to2(ref.centers)
        for k in range(n):
            near = np.linalg.norm(P2 - T[k], axis=1) < 10.0
            near &= np.linalg.norm(P2 - T[k], axis=1) > 3.5
            idx = np.flatnonzero(near)
            if idx.size > 50:
                crest = idx[h[idx] >= np.percentile(h[idx], 60)]
                Q = P2[crest] - P2[crest].mean(0)
                _, _, Vt = np.linalg.svd(Q, full_matrices=False)
                d = Vt[0]
            else:
                d = np.array([1.0, 0.0])
            inn = np.array([-d[1], d[0]])
            if (cen2 - T[k]) @ inn < 0:
                inn = -inn
            if n == 2:
                other = T[1 - k]
                if (T[k] - other) @ d < 0:
                    d = -d
            tang2.append(d)
            inward2.append(inn)
            rel.append(False)
    frames = []
    for k, g in enumerate(geoms):
        ca = g.axis / np.linalg.norm(g.axis)
        md = to3(tang2[k])
        md = md - (md @ ca) * ca
        md /= np.linalg.norm(md) + 1e-12
        bl = -to3(inward2[k])                     # bukkal = ark dışı
        bl = bl - (bl @ ca) * ca - (bl @ md) * md
        bl /= np.linalg.norm(bl) + 1e-12
        frames.append(AnatFrame(md, bl, ca, method, rel[k]))
    return frames


# ----------------------------------------------------------------------------
# Nesne sapması
# ----------------------------------------------------------------------------

@dataclass
class ObjectResult:
    name: str
    kind: str
    ok: bool
    d3d_top: float
    dx_top: float
    dy_top: float
    dz_top: float
    axial_top: float
    lateral_top: float
    d3d_base: float
    d3d_centroid: float
    axis_angle_deg: float
    rotation_deg: float
    twist_deg: float
    local_rmse: float
    local_overlap: float
    surface_rms: float
    surface_mean: float
    matrix: np.ndarray
    ref_top: np.ndarray
    test_top: np.ndarray
    ref_axis: np.ndarray
    test_axis: np.ndarray
    ref_base: np.ndarray
    test_base: np.ndarray
    warning: str = ""
    # Anatomik bileşenler (M-D: + distal, B-L: + bukkal, C-A: + koronal)
    md_top: float = float("nan")
    bl_top: float = float("nan")
    ca_top: float = float("nan")
    md_base: float = float("nan")
    bl_base: float = float("nan")
    ca_base: float = float("nan")
    tilt_md_deg: float = float("nan")
    tilt_bl_deg: float = float("nan")
    frame: object = None


def object_deviation(ref: Scan, geom: ObjectGeom, obj: ObjectDef, tgt_tree: cKDTree, tgt: np.ndarray,
                     tgt_n: np.ndarray, surf_dev: np.ndarray, frame: AnatFrame = None) -> ObjectResult:
    """Referans nesne yüzeyini hizalanmış test yüzeyine lokal olarak oturtur.
    Elde edilen lokal dönüşüm, test nesnesinin referansa göre konum ve eğim farkıdır."""
    cells = geom.cells
    s = cells[_sample(len(cells), 6000, seed=3, weights=ref.areas[cells])]
    M, rmse, ov = icp_p2plane(ref.centers[s], tgt_tree, tgt, tgt_n, init=np.eye(4), trim=0.9,
                              iterations=80, max_dist=0.8, min_dist=0.15)
    R = M[:3, :3]
    t_top = apply_points(geom.top[None], M)[0]
    t_base = apply_points(geom.base[None], M)[0]
    t_cen = apply_points(geom.centroid[None], M)[0]
    t_axis = R @ geom.axis
    d = t_top - geom.top
    axial = float(d @ geom.axis)
    lateral = float(np.linalg.norm(d - axial * geom.axis))
    rot = rotation_angle_deg(R)
    # Eksen etrafındaki dönme (twist): dönmeyi swing–twist olarak ayır
    w = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / 2
    q_w = np.sqrt(max(1 + np.trace(R), 0)) / 2
    q_v = w / (2 * q_w) if q_w > 1e-9 else w
    proj = (q_v @ geom.axis) * geom.axis
    tw = np.r_[q_w, proj]
    tw = tw / (np.linalg.norm(tw) + 1e-15)
    twist = float(np.degrees(2 * np.arctan2(np.linalg.norm(tw[1:]), abs(tw[0]))))
    sd = surf_dev[cells]
    okv = np.isfinite(sd)
    srms = float(np.sqrt(np.average(sd[okv] ** 2, weights=ref.areas[cells][okv]))) if okv.any() else float("nan")
    smean = float(np.average(sd[okv], weights=ref.areas[cells][okv])) if okv.any() else float("nan")
    warn = []
    if not geom.ok:
        warn.append(geom.note or tr("obj_geom_weak"))
    if ov < 0.8:
        warn.append(tr("obj_low_overlap", pct=100 * ov))
    if rmse > 0.08:
        warn.append(tr("obj_high_rmse", rmse=rmse))
    res = ObjectResult(
        name=obj.name, kind=obj.kind, ok=not warn,
        d3d_top=float(np.linalg.norm(d)), dx_top=float(d[0]), dy_top=float(d[1]), dz_top=float(d[2]),
        axial_top=axial, lateral_top=lateral,
        d3d_base=float(np.linalg.norm(t_base - geom.base)),
        d3d_centroid=float(np.linalg.norm(t_cen - geom.centroid)),
        axis_angle_deg=angle_between_deg(geom.axis, t_axis), rotation_deg=rot,
        twist_deg=twist if obj.kind == "cylinder" else float("nan"),
        local_rmse=rmse, local_overlap=ov, surface_rms=srms, surface_mean=smean, matrix=M,
        ref_top=geom.top, test_top=t_top, ref_axis=geom.axis, test_axis=t_axis,
        ref_base=geom.base, test_base=t_base, warning="; ".join(warn))
    if frame is not None:
        db = t_base - geom.base
        res.md_top, res.bl_top, res.ca_top = float(d @ frame.md), float(d @ frame.bl), float(d @ frame.ca)
        res.md_base, res.bl_base, res.ca_base = float(db @ frame.md), float(db @ frame.bl), float(db @ frame.ca)
        res.tilt_md_deg = float(np.degrees(np.arctan2(t_axis @ frame.md, t_axis @ frame.ca)))
        res.tilt_bl_deg = float(np.degrees(np.arctan2(t_axis @ frame.bl, t_axis @ frame.ca)))
        res.frame = frame
    return res


def pairwise(results: list) -> list:
    rows = []
    for i in range(len(results)):
        for j in range(i + 1, len(results)):
            a, b = results[i], results[j]
            dr = float(np.linalg.norm(a.ref_top - b.ref_top))
            dt = float(np.linalg.norm(a.test_top - b.test_top))
            ar = angle_between_deg(a.ref_axis, b.ref_axis)
            at = angle_between_deg(a.test_axis, b.test_axis)
            rows.append({"object_a": a.name, "object_b": b.name,
                         "ref_distance_mm": dr, "test_distance_mm": dt, "distance_diff_mm": dt - dr,
                         "ref_angle_deg": ar, "test_angle_deg": at, "angle_diff_deg": at - ar})
    return rows


# ----------------------------------------------------------------------------
# Tam analiz
# ----------------------------------------------------------------------------

@dataclass
class TestResult:
    test_path: str
    align: GlobalAlign
    surf_dev: np.ndarray         # referans üçgenleri üzerinde (mm)
    surface: dict                # ısı haritası kapsamındaki yüzey (varsayılan: yalnız nesneler)
    objects: list                # ObjectResult
    pairs: list
    test_mesh_aligned: pv.PolyData
    processing_time_s: float
    warning: str = ""
    surface_all: dict = None     # tüm model yüzeyi (bilgi amaçlı)
    heat_mask: np.ndarray = None # ısı haritasında renklendirilecek referans üçgenleri
    scope: str = "objects"


@dataclass
class Settings:
    align_mode: str = "all"      # "all" | "exclude_objects"
    tolerance: float = 0.05      # ± mm, "tolerans içi yüzde" için
    max_valid: float = 1.0       # bu mesafeden uzak noktalar eşleşmemiş sayılır
    scale_mm: float = 0.0        # ısı haritası ölçeği (0 = otomatik)
    heat_scope: str = "objects"  # "objects" (yalnız implant/tarama gövdeleri) | "all" (tüm model)
    exclude_screw_channel: bool = True  # vida kanalı içi ısı haritası ve hesaplamalara katılmaz


def analyze_test(ref: Scan, objects: list, geoms: list, test_path: str, settings: Settings,
                 progress: ProgressFn = None, test: Scan = None) -> TestResult:
    t_start = time.time()
    test = test or load_scan(test_path, progress)
    if settings.exclude_screw_channel:
        geoms = [_without_channel(g) for g in geoms]
    excl = None
    if settings.align_mode == "exclude_objects" and geoms:
        excl = np.unique(np.concatenate([g.cells for g in geoms]))
    _log(progress, tr("log_align", name=Path(test_path).name))
    ga = global_align(ref, test, exclude_ref_cells=excl, progress=progress)
    aligned = transformed_mesh(test.mesh, ga.matrix)
    _log(progress, tr("log_surface"))
    sd = surface_deviation(ref, aligned, test.border, settings.max_valid)
    surface_all = deviation_stats(sd, ref.areas, settings.tolerance)
    scope = settings.heat_scope if geoms else "all"
    mask = heat_mask(ref, geoms, scope)
    if scope == "objects":
        sdm = np.where(mask, sd, np.nan)
        surface = deviation_stats(sdm, np.where(mask, ref.areas, 0.0), settings.tolerance)
        a_obj = ref.areas[mask].sum()
        ok = mask & np.isfinite(sd)
        surface["matched_area_percent"] = float(100 * ref.areas[ok].sum() / a_obj) if a_obj > 0 else float("nan")
    else:
        surface = surface_all
    tgt = apply_points(test.centers, ga.matrix)
    tgt_n = apply_dirs(test.normals, ga.matrix)
    tree = cKDTree(tgt)
    _log(progress, tr("log_objects", n=len(objects)))
    frames = anatomical_frames(ref, geoms)
    obj_res = [object_deviation(ref, g, o, tree, tgt, tgt_n, sd, frame=f)
               for o, g, f in zip(objects, geoms, frames)]
    warn = ""
    if ga.rmse > 0.1 or ga.overlap < 0.7:
        warn = tr("align_warning", rmse=ga.rmse, ov=100 * ga.overlap)
    res = TestResult(str(test_path), ga, sd, surface, obj_res, pairwise(obj_res), aligned,
                     time.time() - t_start, warn, surface_all, mask, scope)
    res.channel_excluded = bool(settings.exclude_screw_channel)
    res.geoms_used = geoms
    return res


def _without_channel(g: ObjectGeom) -> ObjectGeom:
    """Vida kanalı çıkarılmış nesne kopyası (eksen ve noktalar aynı kalır)."""
    if g.channel is None or not g.channel.size:
        return g
    import copy
    g2 = copy.copy(g)
    g2.cells = g.measured_cells(True)
    return g2


def heat_mask(ref: Scan, geoms: list, scope: str) -> np.ndarray:
    """Isı haritasında gösterilecek ve yüzey istatistiğine katılacak referans üçgenleri."""
    if scope != "objects" or not geoms:
        return np.ones(ref.n_cells, bool)
    m = np.zeros(ref.n_cells, bool)
    for g in geoms:
        m[g.cells] = True
    return m


# ----------------------------------------------------------------------------
# Çıktılar
# ----------------------------------------------------------------------------

OBJ_COLUMNS = [
    ("d3d_top", "d3D_top_mm"), ("dx_top", "dX_top_mm"), ("dy_top", "dY_top_mm"), ("dz_top", "dZ_top_mm"),
    ("axial_top", "axial_top_mm"), ("lateral_top", "lateral_top_mm"), ("d3d_base", "d3D_base_mm"),
    ("d3d_centroid", "d3D_centroid_mm"), ("axis_angle_deg", "angular_dev_deg"),
    ("rotation_deg", "total_rotation_deg"), ("twist_deg", "twist_about_axis_deg"),
    ("surface_rms", "surface_rms_mm"), ("surface_mean", "surface_mean_mm"),
    ("local_rmse", "local_fit_rmse_mm"), ("local_overlap", "local_fit_overlap"),
]

SURF_COLUMNS = ["rms_mm", "mean_mm", "mean_abs_mm", "sd_mm", "mean_pos_mm", "mean_neg_mm",
                "max_pos_mm", "max_neg_mm", "p95_abs_mm", "within_tol_percent", "matched_area_percent"]


def _r(v, n=5):
    if isinstance(v, (float, np.floating)):
        return "" if not np.isfinite(v) else round(float(v), n)
    return v


def object_rows(ref_path, res: TestResult) -> list:
    rows = []
    for o in res.objects:
        row = {"reference": Path(ref_path).name, "test": Path(res.test_path).name, "object": o.name,
               "type": o.kind}
        for attr, col in OBJ_COLUMNS:
            row[col] = _r(getattr(o, attr))
        row.update({
            "ref_top_x": _r(o.ref_top[0], 4), "ref_top_y": _r(o.ref_top[1], 4), "ref_top_z": _r(o.ref_top[2], 4),
            "ref_axis_x": _r(o.ref_axis[0], 5), "ref_axis_y": _r(o.ref_axis[1], 5), "ref_axis_z": _r(o.ref_axis[2], 5),
            "test_top_x": _r(o.test_top[0], 4), "test_top_y": _r(o.test_top[1], 4), "test_top_z": _r(o.test_top[2], 4),
            "test_axis_x": _r(o.test_axis[0], 5), "test_axis_y": _r(o.test_axis[1], 5),
            "test_axis_z": _r(o.test_axis[2], 5),
            "warning": o.warning})
        f = o.frame
        row.update({
            "dMD_top_mm": _r(o.md_top), "dBL_top_mm": _r(o.bl_top), "dCA_top_mm": _r(o.ca_top),
            "abs_dMD_top_mm": _r(abs(o.md_top)), "abs_dBL_top_mm": _r(abs(o.bl_top)),
            "abs_dCA_top_mm": _r(abs(o.ca_top)),
            "dMD_base_mm": _r(o.md_base), "dBL_base_mm": _r(o.bl_base), "dCA_base_mm": _r(o.ca_base),
            "tilt_MD_deg": _r(o.tilt_md_deg), "tilt_BL_deg": _r(o.tilt_bl_deg),
            "MD_axis_x": _r(f.md[0], 5) if f else "", "MD_axis_y": _r(f.md[1], 5) if f else "",
            "MD_axis_z": _r(f.md[2], 5) if f else "",
            "BL_axis_x": _r(f.bl[0], 5) if f else "", "BL_axis_y": _r(f.bl[1], 5) if f else "",
            "BL_axis_z": _r(f.bl[2], 5) if f else "",
            "anat_frame_method": f.method if f else "",
            "MD_sign_anatomical": (bool(f.sign_reliable) if f else ""),
        })
        rows.append(row)
    return rows


def surface_row(ref_path, res: TestResult, settings: Settings) -> dict:
    row = {"reference": Path(ref_path).name, "test": Path(res.test_path).name}
    for k in SURF_COLUMNS:
        row["surface_" + k] = _r(res.surface[k])
    row["heat_scope"] = res.scope
    row["screw_channel_excluded"] = getattr(res, "channel_excluded", "")
    if res.surface_all is not None and res.scope != "all":
        for k in ("rms_mm", "mean_mm", "mean_abs_mm", "within_tol_percent", "matched_area_percent"):
            row["model_surface_" + k] = _r(res.surface_all[k])
    row.update({"tolerance_mm": settings.tolerance, "alignment_mode": settings.align_mode,
                "alignment_rmse_mm": _r(res.align.rmse), "alignment_overlap": _r(res.align.overlap),
                "n_objects": len(res.objects),
                "mean_d3D_top_mm": _r(float(np.mean([o.d3d_top for o in res.objects]))) if res.objects else "",
                "mean_angular_dev_deg": _r(float(np.mean([o.axis_angle_deg for o in res.objects]))) if res.objects else "",
                "processing_time_s": round(res.processing_time_s, 1), "warning": res.warning})
    return row


def write_rows(path, rows: list):
    if not rows:
        return
    keys = list(rows[0].keys())
    for r in rows[1:]:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: _r(v) for k, v in r.items()})


def write_matrix(path, res: TestResult):
    np.savetxt(path, res.align.matrix, fmt="%.8f",
               header="test -> reference 4x4 rigid transform (mm)", comments="# ")


def write_cell_csv(path, ref: Scan, res: TestResult):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["cell_id", "x", "y", "z", "area_mm2", "test_minus_ref_mm"])
        for cid in range(ref.n_cells):
            s = res.surf_dev[cid]
            w.writerow([cid, *np.round(ref.centers[cid], 4), round(float(ref.areas[cid]), 6),
                        "" if not np.isfinite(s) else round(float(s), 5)])


def save_objects_json(path, objects: list):
    Path(path).write_text(json.dumps({"version": 1, "objects": [asdict(o) for o in objects]},
                                     indent=2, ensure_ascii=False), encoding="utf-8")


def load_objects_json(path) -> list:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for d in data.get("objects", []):
        out.append(ObjectDef(name=str(d["name"]), kind=d.get("kind", "cylinder"),
                             seed=[float(x) for x in d["seed"]], radius=float(d.get("radius", 4.0)),
                             max_length=float(d.get("max_length", 14.0))))
    return out


STAT_METRICS = ["d3D_top_mm", "dX_top_mm", "dY_top_mm", "dZ_top_mm", "axial_top_mm", "lateral_top_mm",
                "d3D_base_mm", "angular_dev_deg", "total_rotation_deg",
                "dMD_top_mm", "dBL_top_mm", "dCA_top_mm", "abs_dMD_top_mm", "abs_dBL_top_mm", "abs_dCA_top_mm",
                "tilt_MD_deg", "tilt_BL_deg"]


def _desc(name, metric, vals):
    v = np.array([float(x) for x in vals if x != "" and x is not None], float)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return None
    return {"object": name, "metric": metric, "n": int(v.size), "mean": float(v.mean()),
            "sd": float(v.std(ddof=1)) if v.size > 1 else "", "median": float(np.median(v)),
            "min": float(v.min()), "max": float(v.max())}


def descriptive_stats(obj_rows: list, surf_rows: list) -> list:
    """Nesne ve ölçüt başına testler arası tanımlayıcı istatistik (n, ortalama, SS, ortanca, min, maks).
    'ALL' satırları tüm nesnelerin birlikte değerlendirmesidir."""
    out = []
    names = []
    for r in obj_rows:
        if r["object"] not in names:
            names.append(r["object"])
    for name in names + ["ALL"]:
        rows = [r for r in obj_rows if name == "ALL" or r["object"] == name]
        for m in STAT_METRICS:
            d = _desc(name, m, [r.get(m, "") for r in rows])
            if d:
                out.append(d)
    for m in ["surface_rms_mm", "surface_mean_mm", "surface_mean_abs_mm", "surface_within_tol_percent",
              "alignment_rmse_mm"]:
        d = _desc("SURFACE", m, [r.get(m, "") for r in surf_rows])
        if d:
            out.append(d)
    return out
