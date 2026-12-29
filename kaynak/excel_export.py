"""Çalışma (çoklu cihaz / çoklu test) sonuçlarının tek bir Excel dosyasına yazılması.

Sayfalar:
  NESNE VERİLERİ  : 1 satır = 1 cihaz (group no) × 1 test taraması (SpecimenNo) × 1 implant
  NESNELER ARASI  : 1 satır = 1 cihaz × 1 test taraması × 1 implant çifti
  GRUP ÖZETİ      : cihaz başına ortalama ± SS (Excel formülleri; veri değişirse güncellenir)
  BİLGİ           : cihaz adları, dosya eşleşmesi, hizalama kalitesi, ayarlar ve sütun açıklamaları

İlk iki sayfanın sütunları kullanıcının şablonuyla (TOİD STATİSTİK) birebir aynıdır.
DX, DY, DZ: anatomik eksenlerde işaretli sapma (M-D, B-L, C-A), mm.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FONT = "Arial"
F_HEAD = Font(name=FONT, bold=True)
F_BODY = Font(name=FONT)
F_NOTE = Font(name=FONT, italic=True, color="555555", size=9)
FILL_HEAD = PatternFill("solid", fgColor="DDE7FF")
FILL_SEC = PatternFill("solid", fgColor="F2F2F2")
THIN = Side(style="thin", color="BFBFBF")
B_HEAD = Border(bottom=Side(style="thin", color="7F7F7F"))
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)

FMT_MM = "0.00000"
FMT_DEG = "0.0000"
FMT_FR = "0.000"
FMT_UM = "0.00"

OBJ_HEADERS = ["sıra no", "group no", "SpecimenNo", None, "angular_dev_deg", "d3D_top_mm", "local_fit_overlap",
               "DX", "DY", "DZ", "surface_rms_mm", "surface_mean_mm"]
OBJ_WIDTHS = [6.66, 8.33, 11.5, 9.0, 13.83, 12.33, 12.83, 11.0, 11.0, 11.0, 14.0, 14.5]
OBJ_FMTS = [None, None, None, None, FMT_DEG, FMT_MM, FMT_FR, FMT_MM, FMT_MM, FMT_MM, FMT_MM, FMT_MM]

PAIR_HEADERS = ["sıra no", "group no", "SpecimenNo", None, "ref_distance_mm", "test_distance_mm",
                "distance_diff_mm", "ref_angle_deg", "test_angle_deg", "angle_diff_deg"]
PAIR_WIDTHS = [6.66, 8.33, 11.5, 10.0, 13.83, 14.66, 14.33, 11.5, 12.33, 12.0]
PAIR_FMTS = [None, None, None, None, FMT_MM, FMT_MM, FMT_MM, FMT_DEG, FMT_DEG, FMT_DEG]


def _num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if np.isfinite(v) else None


def _header(ws, headers, widths):
    for j, (h, w) in enumerate(zip(headers, widths), 1):
        c = ws.cell(1, j, h)
        c.font = F_HEAD
        c.fill = FILL_HEAD
        c.alignment = CENTER
        c.border = B_HEAD
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = "A2"


def _ordered(results):
    """Sonuçları cihaz no, SpecimenNo sırasına göre dizer."""
    return sorted(results, key=lambda r: (getattr(r, "group_no", 1), getattr(r, "specimen_no", 1)))


def write_study_xlsx(path, ref_path, results, settings, lang="tr"):
    path = Path(path)
    res = _ordered(results)
    wb = Workbook()

    # ------------------------------------------------------------ NESNE VERİLERİ
    ws = wb.active
    ws.title = "NESNE VERİLERİ"
    _header(ws, OBJ_HEADERS, OBJ_WIDTHS)
    ws["H1"].comment = Comment("DX = M-D (mezio-distal), + distal; anatomik eksen. mm, test − referans.", "DTA")
    ws["I1"].comment = Comment("DY = B-L (bukko-lingual), + bukkal; anatomik eksen. mm, test − referans.", "DTA")
    ws["J1"].comment = Comment("DZ = C-A (implant ekseni), + koronal; anatomik eksen. mm, test − referans.", "DTA")
    row = 2
    for r in res:
        for o in r.objects:
            vals = [row - 1, r.group_no, r.specimen_no, o.name, _num(o.axis_angle_deg), _num(o.d3d_top),
                    _num(o.local_overlap), _num(o.md_top), _num(o.bl_top), _num(o.ca_top),
                    _num(o.surface_rms), _num(o.surface_mean)]
            for j, (v, f) in enumerate(zip(vals, OBJ_FMTS), 1):
                c = ws.cell(row, j, v)
                c.font = F_BODY
                if f:
                    c.number_format = f
            row += 1
    n_obj = row - 1          # son veri satırı

    # ------------------------------------------------------------ NESNELER ARASI
    wp = wb.create_sheet("NESNELER ARASI")
    _header(wp, PAIR_HEADERS, PAIR_WIDTHS)
    row = 2
    for r in res:
        for p in r.pairs:
            vals = [row - 1, r.group_no, r.specimen_no, f"{p['object_a']}-{p['object_b']}",
                    _num(p["ref_distance_mm"]), _num(p["test_distance_mm"]), _num(p["distance_diff_mm"]),
                    _num(p["ref_angle_deg"]), _num(p["test_angle_deg"]), _num(p["angle_diff_deg"])]
            for j, (v, f) in enumerate(zip(vals, PAIR_FMTS), 1):
                c = wp.cell(row, j, v)
                c.font = F_BODY
                if f:
                    c.number_format = f
            row += 1
    n_pair = row - 1

    # ------------------------------------------------------------ GRUP ÖZETİ (formüller)
    groups = []
    for r in res:
        if r.group_no not in [g for g, _ in groups]:
            groups.append((r.group_no, r.group_name))
    wsum = wb.create_sheet("GRUP ÖZETİ")
    wsum.column_dimensions["A"].width = 34
    wsum.column_dimensions["B"].width = 10
    hdr = ["Ölçüt", "Birim"]
    for g, name in groups:
        hdr += [f"G{g} {name}\nOrtalama", "SS", "n"]
    for j, h in enumerate(hdr, 1):
        c = wsum.cell(1, j, h)
        c.font = F_HEAD
        c.fill = FILL_HEAD
        c.alignment = CENTER
        c.border = B_HEAD
        if j > 2:
            wsum.column_dimensions[get_column_letter(j)].width = 14 if (j - 3) % 3 == 0 else (11 if (j - 3) % 3 == 1 else 6)
    wsum.row_dimensions[1].height = 32
    wsum.freeze_panes = "C2"

    def rng(sheet, col, last):
        return f"'{sheet}'!${col}$2:${col}${max(last, 2)}"

    # (etiket, birim, sayfa, sütun, son satır, ölçek, mutlak değer mi)
    metrics = [
        ("İMPLANT BAŞINA (NESNE VERİLERİ)", None, None, None, None, None, None),
        ("ΔD — 3B doğrusal sapma (d3D_top)", "µm", "NESNE VERİLERİ", "F", n_obj, 1000, False),
        ("α — açısal sapma (angular_dev)", "°", "NESNE VERİLERİ", "E", n_obj, 1, False),
        ("|ΔX| (M-D)", "µm", "NESNE VERİLERİ", "H", n_obj, 1000, True),
        ("|ΔY| (B-L)", "µm", "NESNE VERİLERİ", "I", n_obj, 1000, True),
        ("|ΔZ| (C-A)", "µm", "NESNE VERİLERİ", "J", n_obj, 1000, True),
        ("ΔX (M-D), işaretli", "µm", "NESNE VERİLERİ", "H", n_obj, 1000, False),
        ("ΔY (B-L), işaretli", "µm", "NESNE VERİLERİ", "I", n_obj, 1000, False),
        ("ΔZ (C-A), işaretli", "µm", "NESNE VERİLERİ", "J", n_obj, 1000, False),
        ("Yüzey RMS (surface_rms)", "µm", "NESNE VERİLERİ", "K", n_obj, 1000, False),
        ("Yüzey ortalama (surface_mean)", "µm", "NESNE VERİLERİ", "L", n_obj, 1000, False),
        ("Lokal oturma örtüşmesi (local_fit_overlap)", "0–1", "NESNE VERİLERİ", "G", n_obj, 1, False),
        ("İMPLANTLAR ARASI (NESNELER ARASI)", None, None, None, None, None, None),
        ("|ΔD| implantlar arası mesafe farkı", "µm", "NESNELER ARASI", "G", n_pair, 1000, True),
        ("ΔD implantlar arası mesafe farkı, işaretli", "µm", "NESNELER ARASI", "G", n_pair, 1000, False),
        ("|Δθ| implantlar arası açı farkı", "°", "NESNELER ARASI", "J", n_pair, 1, True),
        ("Δθ implantlar arası açı farkı, işaretli", "°", "NESNELER ARASI", "J", n_pair, 1, False),
    ]
    row = 2
    for lab, unit, sheet, col, last, scale, absval in metrics:
        if unit is None:
            c = wsum.cell(row, 1, lab)
            c.font = F_HEAD
            for j in range(1, len(hdr) + 1):
                wsum.cell(row, j).fill = FILL_SEC
            row += 1
            continue
        wsum.cell(row, 1, lab).font = F_BODY
        wsum.cell(row, 2, unit).font = F_BODY
        G = rng(sheet, "B", last)
        X = rng(sheet, col, last)
        fmt = FMT_UM if unit == "µm" else (FMT_DEG if unit == "°" else FMT_FR)
        for k, (g, _) in enumerate(groups):
            cm, cs, cn = 3 + 3 * k, 4 + 3 * k, 5 + 3 * k
            L_m = f"{get_column_letter(cm)}{row}"
            L_n = f"{get_column_letter(cn)}{row}"
            val = f"ABS({X})" if absval else X
            n_f = f"=SUMPRODUCT(({G}={g})*ISNUMBER({X}))"
            m_f = f"=IF({L_n}>0,SUMPRODUCT(({G}={g})*ISNUMBER({X}),{val})/{L_n}*{scale},\"\")"
            s_f = (f"=IF({L_n}>1,SQRT(SUMPRODUCT(({G}={g})*ISNUMBER({X}),({val}*{scale}-{L_m})^2)"
                   f"/({L_n}-1)),\"\")")
            for cidx, f, nf in ((cm, m_f, fmt), (cs, s_f, fmt), (cn, n_f, "0")):
                c = wsum.cell(row, cidx, f)
                c.font = F_BODY
                c.number_format = nf
        row += 1
    row += 1
    for t in ("Değerler ortalama ve standart sapmadır (n−1); hücreler Excel formülüdür ve ilk iki sayfadaki "
              "veriden hesaplanır.",
              "|…| satırları mutlak değerlerin ortalamasıdır (ör. |ΔX|). Uzunluklar µm'ye çevrilmiştir (mm × 1000).",
              "n: implant başına ölçütlerde test × implant sayısı, implantlar arası ölçütlerde test × çift sayısı."):
        wsum.cell(row, 1, t).font = F_NOTE
        row += 1

    # ------------------------------------------------------------ BİLGİ
    wi = wb.create_sheet("BİLGİ")
    for col, w in zip("ABCDEFGHI", (9, 22, 11, 44, 14, 12, 14, 12, 40)):
        wi.column_dimensions[col].width = w
    r0 = 1
    wi.cell(r0, 1, "Dental Trueness Analyzer — çalışma çıktısı").font = Font(name=FONT, bold=True, size=13)
    info = [
        ("Referans (kontrol) taraması", Path(ref_path).name),
        ("Oluşturulma", datetime.now().strftime("%Y-%m-%d %H:%M")),
        ("Üst üste bindirme", "tüm yüzey (best-fit)" if settings.align_mode == "all" else "nesneler hariç yüzey (best-fit)"),
        ("Vida kanalı", "hariç tutuldu" if getattr(settings, "exclude_screw_channel", True) else "dahil"),
        ("Tolerans", f"±{settings.tolerance:.3f} mm"),
        ("Isı haritası kapsamı", "yalnız implantlar" if settings.heat_scope == "objects" else "tüm model"),
    ]
    for k, (a, b) in enumerate(info, 3):
        wi.cell(k, 1, a).font = F_HEAD
        wi.cell(k, 3, b).font = F_BODY
    r0 = 3 + len(info) + 1
    th = ["group no", "Cihaz", "SpecimenNo", "Test dosyası", "Hizalama RMSE (mm)", "Örtüşme (0–1)",
          "Yüzey RMS (mm)", "İmplant sayısı", "Uyarı"]
    for j, h in enumerate(th, 1):
        c = wi.cell(r0, j, h)
        c.font = F_HEAD
        c.fill = FILL_HEAD
        c.alignment = CENTER
        c.border = B_HEAD
    for k, r in enumerate(res, r0 + 1):
        warn = "; ".join([w for w in [r.warning] + [f"{o.name}: {o.warning}" for o in r.objects if o.warning] if w])
        vals = [r.group_no, r.group_name, r.specimen_no, Path(r.test_path).name, _num(r.align.rmse),
                _num(r.align.overlap), _num(r.surface["rms_mm"]), len(r.objects), warn]
        for j, v in enumerate(vals, 1):
            c = wi.cell(k, j, v)
            c.font = F_BODY
            if j in (5, 7):
                c.number_format = FMT_MM
            elif j == 6:
                c.number_format = FMT_FR
    r0 = r0 + len(res) + 2
    wi.cell(r0, 1, "Sütun açıklamaları").font = F_HEAD
    notes = [
        ("group no", "Tarama cihazı (grup). Adı yukarıdaki tabloda."),
        ("SpecimenNo", "Aynı cihazdaki test taramasının sıra numarası (1, 2, 3 …). Her taramada tüm implantlar ölçülür."),
        ("(D sütunu)", "İmplant (SB1 …) veya implant çifti (SB1-SB2 …)."),
        ("angular_dev_deg", "α: referans ve test implant eksenleri arasındaki açı (°)."),
        ("d3D_top_mm", "ΔD: tarama gövdesi üst merkez noktasının 3B yer değiştirmesi (mm) = √(DX² + DY² + DZ²)."),
        ("local_fit_overlap", "Lokal oturmada implant yüzeyinin testte eşleşen oranı (0–1)."),
        ("DX / DY / DZ", "Anatomik eksenlerde işaretli sapma (mm, test − referans): DX = M-D (+ distal), "
                         "DY = B-L (+ bukkal), DZ = C-A (+ koronal, implant ekseni)."),
        ("surface_rms_mm / surface_mean_mm", "İmplant yüzeyindeki noktasal sapmaların RMS'i ve işaretli ortalaması (mm)."),
        ("ref/test_distance_mm", "İki implantın üst merkez noktaları arası mesafe, referansta / testte (mm)."),
        ("distance_diff_mm", "ΔD (implantlar arası) = D_test − D_ref (mm)."),
        ("ref/test_angle_deg, angle_diff_deg", "İki implant ekseni arası açı ve farkı Δθ = θ_test − θ_ref (°)."),
    ]
    for k, (a, b) in enumerate(notes, r0 + 1):
        wi.cell(k, 1, a).font = F_BODY
        c = wi.cell(k, 3, b)
        c.font = F_BODY
    wb.save(str(path))
    return path
