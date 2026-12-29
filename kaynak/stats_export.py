"""Çalışma Excel dosyasına "İSTATİSTİK" sekmesini ekler.

Kullanılan veriler, aynı dosyadaki NESNE VERİLERİ, NESNELER ARASI ve BİLGİ sayfalarıdır.
Bölümler: tanımlayıcı istatistik (tarama düzeyi ve tüm ölçümler), Shapiro-Wilk normallik,
gruplar arası karşılaştırma (Welch t / Mann-Whitney U veya ANOVA / Kruskal-Wallis, etki büyüklükleri),
doğrusal karma model (cihaz + rastgele tarama etkisi) ve implant bazında ortalama ± SS.
Değerler SciPy / statsmodels ile hesaplanan sabit değerlerdir.
"""
import warnings

import numpy as np
import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from scipy import stats
import statsmodels.formula.api as smf  # noqa: F401  (içe aktarma uyarı filtrelerini önceden kurar)

ALPHA = 0.05


def _add_stats_sheet(src, dst=None):
    """src: write_study_xlsx ile yazılmış dosya; dst verilmezse aynı dosyanın üzerine yazılır."""
    dst = dst or src

    obj = pd.read_excel(src, sheet_name="NESNE VERİLERİ")
    obj = obj.rename(columns={obj.columns[3]: "implant"})
    pair = pd.read_excel(src, sheet_name="NESNELER ARASI")
    pair = pair.rename(columns={pair.columns[3]: "pair"})
    info = pd.read_excel(src, sheet_name="BİLGİ", header=None)
    # group names from BİLGİ table
    names = {}
    hdr_row = info.index[info[0].astype(str) == "group no"]
    if len(hdr_row):
        for _, r in info.iloc[hdr_row[0] + 1:].iterrows():
            try:
                names[int(r[0])] = str(r[1])
            except (TypeError, ValueError):
                break
    groups = sorted(obj["group no"].dropna().astype(int).unique())
    gname = {g: names.get(g, f"Grup {g}") for g in groups}

    obj["dD_um"] = obj["d3D_top_mm"] * 1000
    obj["aDX_um"] = obj["DX"].abs() * 1000
    obj["aDY_um"] = obj["DY"].abs() * 1000
    obj["aDZ_um"] = obj["DZ"].abs() * 1000
    obj["srms_um"] = obj["surface_rms_mm"] * 1000
    pair["aDD_um"] = pair["distance_diff_mm"].abs() * 1000
    pair["aDT_deg"] = pair["angle_diff_deg"].abs()

    # (label, unit, frame, column)
    METRICS = [
        ("ΔD — 3B doğrusal sapma", "µm", obj, "dD_um"),
        ("α — açısal sapma", "°", obj, "angular_dev_deg"),
        ("|ΔX| (M-D)", "µm", obj, "aDX_um"),
        ("|ΔY| (B-L)", "µm", obj, "aDY_um"),
        ("|ΔZ| (C-A)", "µm", obj, "aDZ_um"),
        ("Yüzey RMS (implant)", "µm", obj, "srms_um"),
        ("İmplantlar arası |ΔD|", "µm", pair, "aDD_um"),
        ("İmplantlar arası |Δθ|", "°", pair, "aDT_deg"),
    ]


    def per_scan(df, col):
        """Taramaya göre ortalama: her tarama 1 gözlem (bağımsız birim)."""
        return df.groupby(["group no", "SpecimenNo"])[col].mean().reset_index()


    def desc(x):
        x = np.asarray(x, float)
        x = x[np.isfinite(x)]
        n = len(x)
        if n == 0:
            return [0] + [None] * 10
        m = x.mean()
        sd = x.std(ddof=1) if n > 1 else None
        se = sd / np.sqrt(n) if sd is not None else None
        if n > 1:
            h = stats.t.ppf(0.975, n - 1) * se
            lo, hi = m - h, m + h
        else:
            lo = hi = None
        q1, med, q3 = np.percentile(x, [25, 50, 75])
        cv = 100 * sd / m if (sd is not None and m != 0) else None
        return [n, m, sd, se, lo, hi, med, q1, q3, x.min(), x.max(), cv]


    def shapiro(x):
        x = np.asarray(x, float)
        x = x[np.isfinite(x)]
        if len(x) < 3 or np.ptp(x) == 0:
            return None, None
        w, p = stats.shapiro(x)
        return w, p


    def hedges_g(a, b):
        na, nb = len(a), len(b)
        if na < 2 or nb < 2:
            return None
        sp = np.sqrt(((na - 1) * np.var(a, ddof=1) + (nb - 1) * np.var(b, ddof=1)) / (na + nb - 2))
        if sp == 0:
            return None
        d = (np.mean(a) - np.mean(b)) / sp
        return d * (1 - 3 / (4 * (na + nb) - 9))


    def compare(df, col):
        """Gruplar arası karşılaştırma. 2 grup: Welch t + Mann-Whitney U; ≥3 grup: Welch-olmayan ANOVA + Kruskal-Wallis."""
        vals = [df.loc[df["group no"] == g, col].dropna().to_numpy(float) for g in groups]
        out = {}
        if len(groups) == 2:
            a, b = vals
            out["diff"] = a.mean() - b.mean() if len(a) and len(b) else None
            if len(a) > 1 and len(b) > 1:
                t = stats.ttest_ind(a, b, equal_var=False)
                out["t_p"] = t.pvalue
                va, vb = np.var(a, ddof=1) / len(a), np.var(b, ddof=1) / len(b)
                se = np.sqrt(va + vb)
                dof = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1)) if se > 0 else np.nan
                h = stats.t.ppf(0.975, dof) * se if se > 0 else np.nan
                out["ci"] = (out["diff"] - h, out["diff"] + h)
                out["g"] = hedges_g(a, b)
            if len(a) and len(b):
                u = stats.mannwhitneyu(a, b, alternative="two-sided")
                out["u_p"] = u.pvalue
                out["r_rb"] = 2 * u.statistic / (len(a) * len(b)) - 1
        else:
            ok = [v for v in vals if len(v) > 1]
            if len(ok) == len(vals):
                out["anova_p"] = stats.f_oneway(*vals).pvalue
                out["kw_p"] = stats.kruskal(*vals).pvalue
        return out


    def mixed(df, col):
        """Doğrusal karma model: değer ~ grup + (1 | tarama). İmplantlar taramaya bağlıdır.
        Tarama varyansı ~0 ise (model sınırda/tekil) taramaya göre küme-dayanıklı OLS kullanılır."""
        import statsmodels.formula.api as smf
        d = df[["group no", "SpecimenNo", col]].dropna().copy()
        d["scan"] = d["group no"].astype(str) + "_" + d["SpecimenNo"].astype(str)
        d["grp"] = d["group no"].astype(int).astype(str)
        d = d.rename(columns={col: "y"})
        spread = float(np.ptp(d["y"])) or 1.0
        for meth in ("lbfgs", "powell", "nm"):
            try:
                m = smf.mixedlm("y ~ grp", d, groups=d["scan"]).fit(reml=True, method=meth)
            except Exception:  # noqa: BLE001
                continue
            k = [n for n in m.params.index if n.startswith("grp")]
            if not k:
                break
            k = k[0]
            ci = m.conf_int().loc[k]
            var_scan, var_res = float(m.cov_re.iloc[0, 0]), float(m.scale)
            if m.converged and np.isfinite(ci).all() and (ci[1] - ci[0]) < 10 * spread and var_scan > 1e-8 * (var_res + 1e-30):
                return {"coef": -float(m.params[k]), "lo": -float(ci[1]), "hi": -float(ci[0]), "p": float(m.pvalues[k]),
                        "icc": var_scan / (var_scan + var_res), "model": "karma model"}
        # yedek: küme-dayanıklı (tarama) standart hatalı OLS
        try:
            o = smf.ols("y ~ grp", d).fit(cov_type="cluster", cov_kwds={"groups": d["scan"].astype("category").cat.codes})
            k = [n for n in o.params.index if n.startswith("grp")][0]
            ci = o.conf_int().loc[k]
            return {"coef": -float(o.params[k]), "lo": -float(ci[1]), "hi": -float(ci[0]), "p": float(o.pvalues[k]),
                    "icc": 0.0, "model": "küme-dayanıklı OLS (tarama varyansı ≈ 0)"}
        except Exception as exc:  # noqa: BLE001
            return {"err": str(exc)[:80]}


    # ------------------------------------------------------------------ write sheet
    wb = openpyxl.load_workbook(src)
    if "İSTATİSTİK" in wb.sheetnames:
        del wb["İSTATİSTİK"]
    ws = wb.create_sheet("İSTATİSTİK")
    F = "Arial"
    fH = Font(name=F, bold=True)
    fB = Font(name=F)
    fT = Font(name=F, bold=True, size=13)
    fS = Font(name=F, bold=True, size=11, color="1F3B8C")
    fN = Font(name=F, italic=True, color="555555", size=9)
    fSig = Font(name=F, bold=True, color="C00000")
    fill = PatternFill("solid", fgColor="DDE7FF")
    fill2 = PatternFill("solid", fgColor="F2F2F2")
    bH = Border(bottom=Side(style="thin", color="7F7F7F"))
    CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 16
    for j in range(3, 20):
        ws.column_dimensions[get_column_letter(j)].width = 11.5
    row = 1


    def put(r, c, v, font=fB, fmt=None):
        if isinstance(v, (float, np.floating)) and not np.isfinite(v):
            v = None
        cell = ws.cell(r, c, None if v is None else (float(v) if isinstance(v, (np.floating, float)) else v))
        cell.font = font
        if fmt:
            cell.number_format = fmt
        return cell


    def header(r, cols, start=1):
        for j, h in enumerate(cols, start):
            c = put(r, j, h, fH)
            c.fill = fill
            c.alignment = CENTER
            c.border = bH
        ws.row_dimensions[r].height = 30


    def fmt_for(unit):
        return "0.000" if unit == "°" else "0.00"


    def pfmt(p):
        return "0.0000" if p is not None else None


    put(row, 1, "İSTATİSTİKSEL ANALİZ", fT); row += 1
    put(row, 1, "Gruplar: " + ", ".join(f"G{g} = {gname[g]}" for g in groups) + f"   ·   anlamlılık düzeyi α = {ALPHA}", fN)
    row += 1
    put(row, 1, "Bu sayfadaki değerler Python (SciPy / statsmodels) ile hesaplanmış sabit değerlerdir; ilk sayfalardaki "
                "veri değişirse sayfa yeniden oluşturulmalıdır.", fN); row += 2

    # ---- 1. Descriptive, per scan (independent unit)
    sections = [("1. TANIMLAYICI İSTATİSTİK — tarama başına ortalama (n = tarama sayısı)", True),
                ("2. TANIMLAYICI İSTATİSTİK — tüm ölçümler (n = tarama × implant / çift)", False)]
    dcols = ["Ölçüt", "Grup", "n", "Ortalama", "SS", "SH", "%95 GA alt", "%95 GA üst", "Ortanca", "Q1", "Q3",
             "Min", "Maks", "DK (%)"]
    for title, scan in sections:
        put(row, 1, title, fS); row += 1
        header(row, dcols); row += 1
        for lab, unit, df, col in METRICS:
            d = per_scan(df, col) if scan else df
            first = True
            for g in groups:
                x = d.loc[d["group no"] == g, col]
                vals = desc(x)
                put(row, 1, f"{lab} ({unit})" if first else None, fH if first else fB)
                put(row, 2, f"G{g} {gname[g]}")
                put(row, 3, vals[0], fB, "0")
                for j, v in enumerate(vals[1:], 4):
                    put(row, j, v, fB, "0.0" if j == 14 else fmt_for(unit))
                if first:
                    for j in range(1, 15):
                        ws.cell(row, j).border = Border(top=Side(style="thin", color="D9D9D9"))
                first = False
                row += 1
        row += 1

    # ---- 3. Normality
    put(row, 1, "3. NORMALLİK — Shapiro-Wilk (tarama başına ortalama ve tüm ölçümler)", fS); row += 1
    ncols = ["Ölçüt", "Grup", "W (tarama)", "p (tarama)", "W (tüm)", "p (tüm)", "Yorum"]
    header(row, ncols); row += 1
    normal_ok = {}
    for lab, unit, df, col in METRICS:
        first = True
        ok_all = True
        for g in groups:
            ws_, ps_ = shapiro(per_scan(df, col).query("`group no` == @g")[col])
            wa, pa = shapiro(df.loc[df["group no"] == g, col])
            put(row, 1, f"{lab} ({unit})" if first else None, fH if first else fB)
            put(row, 2, f"G{g} {gname[g]}")
            put(row, 3, ws_, fB, "0.000"); put(row, 4, ps_, fSig if (ps_ is not None and ps_ < ALPHA) else fB, "0.0000")
            put(row, 5, wa, fB, "0.000"); put(row, 6, pa, fSig if (pa is not None and pa < ALPHA) else fB, "0.0000")
            if ps_ is None:
                yorum = "n < 3: test edilemez"
            elif ps_ < ALPHA:
                yorum = "normal dağılmıyor → parametrik olmayan test"
                ok_all = False
            else:
                yorum = "normallikten sapma yok"
            put(row, 7, yorum)
            first = False
            row += 1
        normal_ok[col] = ok_all
    row += 1

    # ---- 4. Group comparison (per scan)
    two = len(groups) == 2
    put(row, 1, "4. GRUPLAR ARASI KARŞILAŞTIRMA — tarama başına ortalama (önerilen birincil analiz)", fS); row += 1
    if two:
        ccols = ["Ölçüt", f"Fark (G{groups[0]} − G{groups[1]})", "%95 GA alt", "%95 GA üst", "Welch t p",
                 "Mann-Whitney U p", "Hedges g", "Rank-biserial r", "Sonuç"]
    else:
        ccols = ["Ölçüt", "Tek yönlü ANOVA p", "Kruskal-Wallis p", "Sonuç"]


    def write_compare(row, scan):
        header(row, ccols); row += 1
        for lab, unit, df, col in METRICS:
            d = per_scan(df, col) if scan else df
            c = compare(d, col)
            put(row, 1, f"{lab} ({unit})", fH)
            if two:
                put(row, 2, c.get("diff"), fB, fmt_for(unit))
                lo, hi = c.get("ci", (None, None))
                put(row, 3, lo, fB, fmt_for(unit)); put(row, 4, hi, fB, fmt_for(unit))
                for j, k in ((5, "t_p"), (6, "u_p")):
                    p = c.get(k)
                    put(row, j, p, fSig if (p is not None and p < ALPHA) else fB, "0.0000")
                put(row, 7, c.get("g"), fB, "0.00"); put(row, 8, c.get("r_rb"), fB, "0.00")
                pmain = c.get("t_p") if normal_ok.get(col) else c.get("u_p")
                test = "Welch t" if normal_ok.get(col) else "Mann-Whitney U"
            else:
                put(row, 2, c.get("anova_p"), fB, "0.0000"); put(row, 3, c.get("kw_p"), fB, "0.0000")
                pmain = c.get("anova_p") if normal_ok.get(col) else c.get("kw_p")
                test = "ANOVA" if normal_ok.get(col) else "Kruskal-Wallis"
            if pmain is None:
                res = "test edilemez (n yetersiz)"
            else:
                res = f"{test}: {'anlamlı fark' if pmain < ALPHA else 'anlamlı fark yok'} (p = {pmain:.4f})"
            put(row, len(ccols), res, fSig if (pmain is not None and pmain < ALPHA) else fB)
            row += 1
        return row + 1


    if len(groups) < 2:
        put(row, 1, "Tek cihaz analiz edildi: gruplar arası karşılaştırma (bölüm 4–6) yapılmaz.", fN)
        row += 2
    else:
        row = write_compare(row, True)
        put(row, 1, "5. GRUPLAR ARASI KARŞILAŞTIRMA — tüm ölçümler (implantlar bağımsız sayılır; yalnız bilgi amaçlı)", fS)
        row += 1
        row = write_compare(row, False)

    # ---- 6. Mixed model
    if two:
        put(row, 1, "6. DOĞRUSAL KARMA MODEL — değer ~ cihaz + (1 | tarama)  (implantların aynı taramaya ait olması hesaba "
                    "katılır)", fS); row += 1
        mcols = ["Ölçüt", f"Cihaz farkı (G{groups[0]} − G{groups[1]})", "%95 GA alt", "%95 GA üst", "p",
                 "ICC (tarama)", "Model", "Sonuç"]
        header(row, mcols); row += 1
        for lab, unit, df, col in METRICS:
            m = mixed(df, col)
            put(row, 1, f"{lab} ({unit})", fH)
            if m is None or "err" in m:
                put(row, 8, "model kurulamadı" + (f": {m['err']}" if m else ""))
            else:
                put(row, 2, m["coef"], fB, fmt_for(unit)); put(row, 3, m["lo"], fB, fmt_for(unit))
                put(row, 4, m["hi"], fB, fmt_for(unit))
                put(row, 5, m["p"], fSig if m["p"] < ALPHA else fB, "0.0000")
                put(row, 6, m["icc"], fB, "0.00"); put(row, 7, m["model"])
                put(row, 8, "anlamlı fark" if m["p"] < ALPHA else "anlamlı fark yok", fSig if m["p"] < ALPHA else fB)
            row += 1
        row += 1

    # ---- 7. Per implant
    put(row, 1, "7. İMPLANT BAZINDA — ortalama ± SS (SS = o implantın cihaz içindeki tekrarlanabilirliği / kesinlik)", fS)
    row += 1
    imps = list(dict.fromkeys(obj["implant"].tolist()))
    icols = ["Ölçüt", "Grup"] + [f"{i}\nort." if k % 2 == 0 else f"{i}\nSS" for i in imps for k in (0, 1)]
    icols = ["Ölçüt", "Grup"]
    for i in imps:
        icols += [f"{i} ort.", f"{i} SS"]
    icols += ["Kruskal-Wallis p (implantlar arası)"]
    header(row, icols); row += 1
    for lab, unit, df, col in METRICS[:6]:
        first = True
        for g in groups:
            put(row, 1, f"{lab} ({unit})" if first else None, fH if first else fB)
            put(row, 2, f"G{g} {gname[g]}")
            groups_vals = []
            for k, i in enumerate(imps):
                x = obj.loc[(obj["group no"] == g) & (obj["implant"] == i), col].dropna().to_numpy(float)
                groups_vals.append(x)
                put(row, 3 + 2 * k, x.mean() if len(x) else None, fB, fmt_for(unit))
                put(row, 4 + 2 * k, x.std(ddof=1) if len(x) > 1 else None, fB, fmt_for(unit))
            p = None
            if all(len(x) > 1 for x in groups_vals) and len(groups_vals) > 1:
                try:
                    p = stats.kruskal(*groups_vals).pvalue
                except ValueError:
                    p = None
            put(row, 3 + 2 * len(imps), p, fSig if (p is not None and p < ALPHA) else fB, "0.0000")
            first = False
            row += 1
    row += 1

    # ---- notes
    put(row, 1, "AÇIKLAMALAR", fS); row += 1
    notes = [
        "Birincil analiz birimi taramadır: her test taraması için implantların (veya implant çiftlerinin) ortalaması "
        "alınır, böylece aynı taramadaki ölçümler tek gözlem sayılır (bağımsızlık varsayımı).",
        "Bölüm 5 tüm implant ölçümlerini bağımsız sayar; aynı taramadaki implantlar birbirine bağlı olduğundan p değerleri "
        "olduğundan küçük çıkabilir. Bölüm 6'daki karma model bu bağımlılığı hesaba katar.",
        "Sonuç sütunu: Shapiro-Wilk (tarama düzeyi) tüm gruplarda p ≥ 0,05 ise parametrik test (Welch t / ANOVA), değilse "
        "parametrik olmayan test (Mann-Whitney U / Kruskal-Wallis) kullanılır.",
        "Etki büyüklüğü: Hedges g ≈ 0,2 küçük, 0,5 orta, 0,8 büyük. Rank-biserial r: −1 … +1 (pozitif: ilk grup daha büyük).",
        "ICC (tarama): toplam değişkenliğin taramalar arası farktan kaynaklanan oranı. Tarama varyansı sıfıra yakınsa "
        "karma model kurulamaz; bu durumda taramaya göre küme-dayanıklı standart hatalı doğrusal regresyon kullanılır.",
        "SH: standart hata; GA: güven aralığı (t dağılımı); DK: değişim katsayısı (SS / ortalama × 100).",
        "Kırmızı değerler p < 0,05. Küçük örneklemlerde (n < 5) normallik testleri ve p değerleri güvenilir değildir.",
    ]
    for t in notes:
        put(row, 1, "• " + t, fN)
        row += 1
    ws.freeze_panes = "B1"
    wb.move_sheet("İSTATİSTİK", offset=-(len(wb.sheetnames) - 1 - wb.sheetnames.index("GRUP ÖZETİ")) + 1)
    wb.save(dst)
    return dst


def add_stats_sheet(src, dst=None):
    """İSTATİSTİK sekmesini ekler (istatistik kütüphanelerinin uyarıları gizlenir)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return _add_stats_sheet(src, dst)
