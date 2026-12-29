"""Komut satırından toplu sapma analizi.

Örnekler:
    python trueness_cli.py REF.stl TEST1.stl TEST2.stl --auto
    python trueness_cli.py REF.stl test_klasoru/*.stl --objects nesneler.json --out sonuclar
    python trueness_cli.py REF.stl TEST.stl --auto --align exclude_objects --tol 0.05 --lang en
"""
from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

import pyvista as pv

import i18n
import trueness_core as tc
from i18n import tr


def main(argv=None):
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--lang", default="tr", choices=list(i18n.LANGUAGES))
    i18n.set_language(pre.parse_known_args(argv)[0].lang)
    p = argparse.ArgumentParser(description=tr("cli_desc"))
    p.add_argument("--lang", default="tr", choices=list(i18n.LANGUAGES), help="tr / en")
    p.add_argument("reference", help="Referans (kontrol) STL / reference STL")
    p.add_argument("tests", nargs="*", help="Test STL(ler) (tek cihaz)")
    p.add_argument("--group", nargs="+", action="append", metavar=("CIHAZ_ADI", "STL"),
                   help="Birden fazla cihaz: --group \"TRIOS 5\" a.stl b.stl --group Primescan c.stl d.stl")
    p.add_argument("--xlsx", default=None, help="Tek Excel çıktısı (.xlsx). Verilirse ayrıntılı dosyalar "
                                                 "yalnız --out da verildiğinde kaydedilir.")
    p.add_argument("--objects", default=None, help="Nesne tanımları (JSON, arayüzden kaydedilen)")
    p.add_argument("--auto", action="store_true", help="Silindirik nesneleri otomatik bul")
    p.add_argument("--align", default="all", choices=["all", "exclude_objects"])
    p.add_argument("--tol", type=float, default=0.05, help="± tolerans (mm)")
    p.add_argument("--scale", type=float, default=0.0, help="± ısı haritası ölçeği (mm), 0 = otomatik (varsayılan)")
    p.add_argument("--scope", default="objects", choices=["objects", "all"],
                   help="Isı haritası kapsamı: objects = yalnız implant/tarama gövdeleri, all = tüm model")
    p.add_argument("--out", default=None, help="Çıktı klasörü")
    p.add_argument("--prefix", default="", help="Özet dosyalarının başına eklenecek ad (ör. Calisma1)")
    p.add_argument("--include-channel", action="store_true",
                   help="Vida kanalını hariç tutma (varsayılan: hariç tutulur)")
    p.add_argument("--no-png", action="store_true")
    p.add_argument("--no-aligned-stl", action="store_true")
    p.add_argument("--cells-csv", action="store_true")
    a = p.parse_args(argv)

    pv.OFF_SCREEN = True
    import report
    from app import save_all

    ref = tc.load_scan(a.reference, print)
    objects, geoms = [], []
    if a.objects:
        objects = tc.load_objects_json(a.objects)
        geoms = [tc.segment_object(ref, o) for o in objects]
    elif a.auto:
        found = tc.auto_detect_cylinders(ref, print)
        objects = [tc.ObjectDef(f"{tr('name_cyl')}{i + 1}", "cylinder", [float(x) for x in s])
                   for i, (s, _) in enumerate(found)]
        geoms = [g for _, g in found]
    if not objects:
        print(tr("cli_no_objects"))
    st = tc.Settings(align_mode=a.align, tolerance=a.tol, scale_mm=a.scale, heat_scope=a.scope,
                     exclude_screw_channel=not a.include_channel)
    import re
    nat = lambda x: [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", Path(x).name)]  # noqa: E731
    plan = []   # (path, group no, ad, SpecimenNo)
    if a.group:
        for g, grp in enumerate(a.group, 1):
            name, files = grp[0], sorted(grp[1:], key=nat)
            plan += [(f, g, name, k) for k, f in enumerate(files, 1)]
    else:
        plan = [(f, 1, tr("device_default", n=1), k) for k, f in enumerate(sorted(a.tests, key=nat), 1)]
    if not plan:
        p.error("test STL yok / no test STL")
    results, code = [], 0
    for k, (t, g, gname, spec) in enumerate(plan):
        print(tr("log_test_n", i=k + 1, n=len(plan), name=f"G{g} {gname} #{spec} {Path(t).name}"))
        try:
            r = tc.analyze_test(ref, objects, geoms, t, st, progress=lambda m: print("  " + m))
        except Exception as exc:  # noqa: BLE001
            print(tr("cli_error", err=exc)); code = 1
            continue
        r.group_no, r.group_name, r.specimen_no = g, gname, spec
        results.append(r)
        print(f"  RMS {r.surface['rms_mm'] * 1000:.1f} µm  |  " + "  ".join(
            f"{o.name}: {o.d3d_top * 1000:.1f} µm / {o.axis_angle_deg:.3f}°" for o in r.objects))
    if not results:
        return 1
    scale = a.scale if a.scale > 0 else report.auto_scale_for(results, a.tol)
    print(f"Isı haritası ölçeği / heat-map scale: ±{scale:.2f} mm")
    if a.xlsx:
        import excel_export
        xp = Path(a.xlsx if a.xlsx.lower().endswith(".xlsx") else a.xlsx + ".xlsx")
        excel_export.write_study_xlsx(xp, a.reference, results, st)
        import stats_export
        try:
            stats_export.add_stats_sheet(xp)
        except Exception as exc:  # noqa: BLE001
            print(tr("stats_failed", err=exc))
        print(tr("saved_xlsx", path=xp))
        if not a.out:
            return code
    out = Path(a.out) if a.out else (Path(a.reference).resolve().parent / tr("results_folder") /
                                      f"{Path(a.reference).stem}_{datetime.now():%Y%m%d_%H%M%S}")
    save_all(out, ref, a.reference, objects, geoms, results, st, scale, save_aligned=not a.no_aligned_stl,
             cells_csv=a.cells_csv, png=not a.no_png, progress=print,
             prefix=(a.prefix.rstrip("_") + "_") if a.prefix else "")
    print(tr("cli_done", path=out))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
