"""Basit iki dilli (Türkçe / English) metin tablosu.

Kullanım:
    from i18n import tr, set_language
    set_language("en")
    tr("log_loading", name="ref.stl")
"""
from __future__ import annotations

LANGUAGES = {"tr": "Türkçe", "en": "English"}
_lang = "tr"


def set_language(code: str):
    global _lang
    if code not in LANGUAGES:
        raise ValueError(f"Unsupported language: {code}")
    _lang = code


def get_language() -> str:
    return _lang


def tr(key: str, **kw) -> str:
    entry = STRINGS.get(key)
    if entry is None:
        return key
    text = entry.get(_lang) or entry["tr"]
    return text.format(**kw) if kw else text


STRINGS = {
    # ------------------------------------------------------------ çekirdek
    "no_triangles": {"tr": "STL içinde üçgen yüzey bulunamadı: {path}",
                     "en": "No triangle surface found in STL: {path}"},
    "log_loading": {"tr": "Yükleniyor: {name}…", "en": "Loading: {name}…"},
    "log_coarse": {"tr": "Kaba hizalama: {n} başlangıç konumu deneniyor…",
                   "en": "Coarse alignment: testing {n} start poses…"},
    "log_fine": {"tr": "Best-fit hassas hizalama (ICP)…", "en": "Best-fit fine alignment (ICP)…"},
    "log_align": {"tr": "{name} referansa üst üste bindiriliyor…", "en": "Superimposing {name} onto the reference…"},
    "log_surface": {"tr": "Yüzey sapması hesaplanıyor…", "en": "Computing surface deviation…"},
    "log_objects": {"tr": "{n} nesne için lineer ve açısal sapma hesaplanıyor…",
                    "en": "Computing linear and angular deviation for {n} objects…"},
    "log_autodetect": {"tr": "Silindirik nesneler (tarama gövdesi / abutment / analog) aranıyor…",
                       "en": "Searching for cylindrical objects (scan bodies / abutments / analogs)…"},
    "log_test_n": {"tr": "Test {i}/{n}: {name}", "en": "Test {i}/{n}: {name}"},
    "cyl_weak": {"tr": "Silindirik nesne güvenilir biçimde ayrılamadı (üst yüzey veya yan duvar bulunamadı).",
                 "en": "Cylindrical object could not be isolated reliably (no top face or side wall found)."},
    "region_small": {"tr": "Bölge çok küçük; yarıçapı artırın.", "en": "Region too small; increase the radius."},
    "obj_geom_weak": {"tr": "Nesne geometrisi zayıf", "en": "Weak object geometry"},
    "obj_low_overlap": {"tr": "test yüzeyinde nesnenin yalnız %{pct:.0f}'i eşleşti",
                        "en": "only {pct:.0f}% of the object matched the test surface"},
    "obj_high_rmse": {"tr": "lokal oturma hatası yüksek ({rmse:.3f} mm)",
                      "en": "high local fit error ({rmse:.3f} mm)"},
    "align_warning": {"tr": "Hizalama kalitesi düşük (RMSE {rmse:.3f} mm, örtüşme %{ov:.0f}). "
                            "Üst üste bindirme görünümünü kontrol edin.",
                      "en": "Low alignment quality (RMSE {rmse:.3f} mm, overlap {ov:.0f}%). "
                            "Please check the overlay view."},

    # ------------------------------------------------------------ arayüz
    "app_title": {"tr": "Dental Trueness Analyzer — Lineer ve açısal sapma analizi",
                  "en": "Dental Trueness Analyzer — Linear and angular deviation analysis"},
    "language": {"tr": "Dil / Language", "en": "Language / Dil"},
    "step_1": {"tr": "Dosyalar", "en": "Files"},
    "step_2": {"tr": "Nesneler", "en": "Objects"},
    "step_3": {"tr": "Sonuçlar", "en": "Results"},
    "grp_ref": {"tr": "Referans (kontrol) taraması", "en": "Reference (control) scan"},
    "btn_ref": {"tr": "Referans STL seç…", "en": "Select reference STL…"},
    "ref_info": {"tr": "{name}<br><span style='color:gray'>{n:,} üçgen · {area:,.0f} mm²</span>",
                 "en": "{name}<br><span style='color:gray'>{n:,} triangles · {area:,.0f} mm²</span>"},
    "pick_ref_title": {"tr": "Referans (kontrol) STL", "en": "Reference (control) STL"},
    "grp_tests": {"tr": "Test taramaları", "en": "Test scans"},
    "btn_add_tests": {"tr": "Test STL ekle…", "en": "Add test STL…"},
    "btn_remove_tests": {"tr": "Seçileni çıkar", "en": "Remove selected"},
    "tests_hint": {"tr": "Birden çok dosya seçilebilir. Her test taraması ayrı ayrı referansa üst üste bindirilir.",
                   "en": "Multiple files can be selected. Each test scan is superimposed on the reference separately."},
    "pick_tests_title": {"tr": "Test STL dosyaları", "en": "Test STL files"},
    "test_is_ref": {"tr": "Bu dosya referans olarak seçili; test olarak eklenmedi.",
                    "en": "This file is the reference; it was not added as a test."},
    "btn_next": {"tr": "Devam: nesneleri tanımla →", "en": "Next: define objects →"},
    "grp_objects": {"tr": "Ölçüm nesneleri", "en": "Measurement objects"},
    "objects_hint": {"tr": "Sağdaki referans modelde ölçülecek nesnenin üzerine tıklayın (sürükleyerek döndürün). "
                           "Ada çift tıklayarak yeniden adlandırabilirsiniz (ör. 14, 16, 24, 26).",
                     "en": "Click on the object to be measured on the reference model at right (drag to rotate). "
                           "Double-click a name to rename it (e.g. 14, 16, 24, 26)."},
    "kind_cylinder": {"tr": "Silindirik nesne (tarama gövdesi / abutment / analog)",
                      "en": "Cylindrical object (scan body / abutment / analog)"},
    "kind_region": {"tr": "Serbest bölge (diş / alan)", "en": "Free region (tooth / area)"},
    "region_radius": {"tr": "Bölge yarıçapı:", "en": "Region radius:"},
    "btn_auto": {"tr": "Silindirik nesneleri otomatik bul", "en": "Auto-detect cylindrical objects"},
    "btn_del_obj": {"tr": "Seçileni sil", "en": "Delete selected"},
    "btn_clear_obj": {"tr": "Tümünü sil", "en": "Delete all"},
    "btn_save_obj": {"tr": "Tanımları kaydet…", "en": "Save definitions…"},
    "btn_load_obj": {"tr": "Tanımları yükle…", "en": "Load definitions…"},
    "obj_info_cyl": {"tr": "Silindir · Ø {d:.2f} mm · görünen boy {L:.1f} mm",
                     "en": "Cylinder · Ø {d:.2f} mm · visible length {L:.1f} mm"},
    "obj_info_reg": {"tr": "Serbest bölge · yarıçap {r:.1f} mm", "en": "Free region · radius {r:.1f} mm"},
    "name_cyl": {"tr": "SB", "en": "SB"},
    "name_reg": {"tr": "Bölge", "en": "Region"},
    "cyl_failed_ask": {"tr": "Burada silindirik bir nesne güvenilir biçimde ayrılamadı.\n"
                             "Yine de eklensin mi? (Dişler için 'Serbest bölge' seçeneğini kullanın.)",
                       "en": "A cylindrical object could not be isolated reliably here.\n"
                             "Add it anyway? (Use 'Free region' for teeth.)"},
    "auto_none": {"tr": "Silindirik nesne bulunamadı. Nesneleri tıklayarak ekleyin.",
                  "en": "No cylindrical objects found. Please add objects by clicking."},
    "auto_found": {"tr": "{n} silindirik nesne eklendi. Renkli bölgeleri kontrol edin; gerekirse adlarını değiştirin.",
                   "en": "{n} cylindrical objects added. Check the coloured regions and rename if needed."},
    "grp_settings": {"tr": "Ayarlar", "en": "Settings"},
    "lbl_align": {"tr": "Üst üste bindirme:", "en": "Superimposition:"},
    "align_all": {"tr": "Tüm yüzey (best-fit)", "en": "Whole surface (best-fit)"},
    "align_exclude_objects": {"tr": "Nesneler hariç yüzey (best-fit)", "en": "Surface excluding objects (best-fit)"},
    "lbl_scope": {"tr": "Isı haritası kapsamı:", "en": "Heat map scope:"},
    "scope_objects": {"tr": "Yalnız implantlar (tarama gövdeleri)", "en": "Implants only (scan bodies)"},
    "scope_all": {"tr": "Tüm model", "en": "Whole model"},
    "scope_name_objects": {"tr": "implantlar", "en": "implants"},
    "scope_name_all": {"tr": "tüm model", "en": "whole model"},
    "col_srms": {"tr": "Yüzey RMS", "en": "Surface RMS"},
    "view_buccal": {"tr": "vestibül", "en": "buccal"},
    "view_palatal": {"tr": "palatinal", "en": "palatal"},
    "view_mesial": {"tr": "yan", "en": "proximal"},
    "rep_obj_caption": {"tr": "3B {d:.0f} µm · açı {a:.2f}° · yüzey RMS {rms:.0f} µm",
                        "en": "3D {d:.0f} µm · angle {a:.2f}° · surface RMS {rms:.0f} µm"},
    "tol_tip": {"tr": "Kabul edilebilir sapma sınırı. Isı haritasında bu aralıktaki yüzeyler yeşil gösterilir ve "
                      "'±tolerans içinde %' değeri bu sınıra göre hesaplanır. 3B sapma, açı ve implantlar arası "
                      "ölçümleri etkilemez.",
                "en": "Acceptable deviation limit. Surfaces within this range are green in the heat map and the "
                      "'% within ±tolerance' value is computed with it. It does not affect 3D, angle or "
                      "inter-implant measurements."},
    "scale_tip": {"tr": "Renk skalasının uç değeri (±). 'Otomatik' (0) seçiliyse program, sapmaların %98'ini kapsayan "
                        "yuvarlak bir değeri (en az 2 × tolerans) tüm testler için ortak olarak seçer.",
                  "en": "End value (±) of the colour scale. When 'Automatic' (0), the program picks a round value "
                        "covering 98% of the deviations (at least 2 × tolerance), shared by all tests."},
    "lbl_tol": {"tr": "Tolerans:", "en": "Tolerance:"},
    "lbl_scale": {"tr": "Isı haritası ölçeği:", "en": "Heat map scale:"},
    "scale_auto": {"tr": "Otomatik", "en": "Automatic"},
    "chk_channel": {"tr": "Vida kanalını hariç tut (ısı haritası ve hesaplamalar)",
                    "en": "Exclude the screw channel (heat map and calculations)"},
    "chk_channel_tip": {"tr": "Tarama gövdesinin üstündeki vida kanalının içi tarayıcılarca güvenilir taranamaz; "
                              "işaretliyse bu yüzeyler ısı haritasında gri kalır ve hiçbir hesaplamaya katılmaz.",
                        "en": "The inside of the screw channel cannot be scanned reliably; when ticked these surfaces "
                              "are grey in the heat map and excluded from all calculations."},
    "chk_aligned": {"tr": "Hizalanmış test STL'lerini de kaydet", "en": "Also save aligned test STLs"},
    "chk_cells": {"tr": "Üçgen bazında ham veri CSV'si (büyük dosya)", "en": "Per-triangle raw data CSV (large file)"},
    "btn_run": {"tr": "Analizi başlat ({n} test)", "en": "Start analysis ({n} tests)"},
    "btn_back_files": {"tr": "← Dosyalar", "en": "← Files"},
    "grp_results": {"tr": "Sonuçlar", "en": "Results"},
    "lbl_test": {"tr": "Test:", "en": "Test:"},
    "metrics_html": {
        "tr": "<b>Hizalama:</b> RMSE {rmse:.1f} µm · örtüşme %{ov:.1f}<br>"
              "<b>Yüzey sapması ({scope}):</b> RMS {rms:.1f} µm · ortalama {mean:+.1f} µm<br>"
              "ortalama (+) {mpos:.1f} µm · ortalama (−) {mneg:.1f} µm · |sapma| %95 {p95:.1f} µm<br>"
              "±{tol:.0f} µm içinde: <b>%{pct:.1f}</b> · eşleşen alan %{matched:.1f}<br>"
              "<span style='color:gray'>Süre {t:.1f} sn</span>",
        "en": "<b>Alignment:</b> RMSE {rmse:.1f} µm · overlap {ov:.1f}%<br>"
              "<b>Surface deviation ({scope}):</b> RMS {rms:.1f} µm · mean {mean:+.1f} µm<br>"
              "mean (+) {mpos:.1f} µm · mean (−) {mneg:.1f} µm · |dev| 95th pct {p95:.1f} µm<br>"
              "within ±{tol:.0f} µm: <b>{pct:.1f}%</b> · matched area {matched:.1f}%<br>"
              "<span style='color:gray'>Time {t:.1f} s</span>"},
    "col_object": {"tr": "Nesne", "en": "Object"},
    "col_d3d": {"tr": "3B (µm)", "en": "3D (µm)"},
    "col_dx": {"tr": "dX", "en": "dX"},
    "col_dy": {"tr": "dY", "en": "dY"},
    "col_dz": {"tr": "dZ", "en": "dZ"},
    "col_md": {"tr": "M-D", "en": "M-D"},
    "col_bl": {"tr": "B-L", "en": "B-L"},
    "col_ca": {"tr": "C-A", "en": "C-A"},
    "col_tilt_md": {"tr": "Eğim M-D (°)", "en": "Tilt M-D (°)"},
    "col_tilt_bl": {"tr": "Eğim B-L (°)", "en": "Tilt B-L (°)"},
    "anat_legend": {"tr": "Anatomik eksenler: kırmızı D = M-D (+ distal), yeşil B = B-L (+ bukkal), "
                          "mavi C = C-A (+ koronal)",
                    "en": "Anatomical axes: red D = M-D (+ distal), green B = B-L (+ buccal), "
                          "blue C = C-A (+ coronal)"},
    "col_axial": {"tr": "Eksenel", "en": "Axial"},
    "col_lateral": {"tr": "Yanal", "en": "Lateral"},
    "col_angle": {"tr": "Açı (°)", "en": "Angle (°)"},
    "col_rot": {"tr": "Dönme (°)", "en": "Rotation (°)"},
    "col_fit": {"tr": "Oturma RMSE", "en": "Fit RMSE"},
    "table_note": {"tr": "Lineer sapmalar üst merkez noktası içindir (µm, test − referans), anatomik eksenlerde: "
                         "M-D (+ distal), B-L (+ bukkal), C-A (+ koronal, implant ekseni). Yanal = √(M-D² + B-L²). "
                         "Açı: eksenler arası açı (α); Eğim M-D / B-L: bu açının iki düzlemdeki bileşeni. "
                         "Sarı satır: uyarı (üzerine gelin).",
                   "en": "Linear deviations refer to the top centre point (µm, test − reference) in anatomical axes: "
                         "M-D (+ distal), B-L (+ buccal), C-A (+ coronal, implant axis). Lateral = √(M-D² + B-L²). "
                         "Angle: angle between axes (α); Tilt M-D / B-L: its components in the two planes. "
                         "Yellow row: warning (hover for details)."},
    "grp_display": {"tr": "Görünüm ve dışa aktarma", "en": "Display and export"},
    "lbl_view": {"tr": "Görünüm:", "en": "View:"},
    "view_heat": {"tr": "Yüzey sapması ısı haritası", "en": "Surface deviation heat map"},
    "view_pairs": {"tr": "İmplantlar arası (ΔD, Δθ)", "en": "Inter-implant (ΔD, Δθ)"},
    "pairs_title": {"tr": "İmplantlar arası mesafe (ΔD) ve açı (Δθ) sapmaları",
                    "en": "Inter-implant distance (ΔD) and angulation (Δθ) deviations"},
    "pairs_title_3d": {"tr": "İmplantlar arası mesafe (ΔD) ve açı (Δaçı) sapmaları — çizgi rengi: ΔD",
                       "en": "Inter-implant distance (ΔD) and angulation (Δangle) deviations — line colour: ΔD"},
    "delta_angle": {"tr": "Δaçı", "en": "Δangle"},
    "pairs_suptitle": {"tr": "Referansa göre test", "en": "Test vs reference"},
    "col_pair": {"tr": "Çift", "en": "Pair"},
    "pairs_mean_abs": {"tr": "Ortalama |fark|", "en": "Mean |difference|"},
    "pairs_note": {"tr": "Çizgi üzerindeki numara tablodaki çifti gösterir; çizgi rengi ΔD.\n"
                         "D: tarama gövdesi üst merkez noktaları arası mesafe. θ: iki implant ekseni arası açı.\n"
                         "ΔD = D_test − D_ref, Δθ = θ_test − θ_ref. Bu ölçütler üst üste bindirmeden bağımsızdır.\n"
                         "İmplant altındaki değer: o implantın 3B konum sapması / eksen sapması (A).",
                   "en": "The number on each line refers to the table row; line colour = ΔD.\n"
                         "D: distance between scan-body top centre points. θ: angle between two implant axes.\n"
                         "ΔD = D_test − D_ref, Δθ = θ_test − θ_ref. These measures are independent of superimposition.\n"
                         "Value under each implant: its 3D position deviation / axis deviation (A)."},
    "view_overlay": {"tr": "Üst üste bindirme", "en": "Superimposition"},
    "view_objects": {"tr": "Nesneler ve eksenler", "en": "Objects and axes"},
    "btn_save_results": {"tr": "Sonuçları kaydet…", "en": "Save results…"},
    "save_dlg_title": {"tr": "Sonuçları kaydet", "en": "Save results"},
    "save_dlg_info": {"tr": "Tüm sonuçlar (CSV, PNG, nesne tanımları) aşağıda belirlediğiniz klasöre kaydedilir. "
                            "Her test taraması için bu klasörün içinde ayrı bir alt klasör oluşturulur.",
                      "en": "All results (CSV, PNG, object definitions) are saved to the folder below. "
                            "A sub-folder is created inside it for each test scan."},
    "save_dlg_dir": {"tr": "Kayıt yeri:", "en": "Location:"},
    "save_dlg_name": {"tr": "Klasör adı:", "en": "Folder name:"},
    "save_dlg_prefix": {"tr": "Bu adı özet dosyalarının başına da ekle", "en": "Also prefix summary file names with this name"},
    "save_dlg_preview": {"tr": "Kaydedilecek klasör: {path}\nÖrnek dosya: {example}",
                         "en": "Folder to be saved: {path}\nExample file: {example}"},
    "save_dlg_save": {"tr": "Kaydet", "en": "Save"},
    "save_dlg_skip": {"tr": "Şimdi kaydetme", "en": "Don't save now"},
    "save_dlg_exists": {"tr": "Bu klasör zaten var ve içinde dosyalar bulunuyor:\n{path}\n\n"
                              "Aynı adlı dosyaların üzerine yazılsın mı?",
                        "en": "This folder already exists and contains files:\n{path}\n\nOverwrite files with the same name?"},
    "browse": {"tr": "Gözat…", "en": "Browse…"},
    "not_saved": {"tr": "Sonuçlar kaydedilmedi. Kaydetmek için 'Sonuçları kaydet…' düğmesini kullanın.",
                  "en": "Results were not saved. Use 'Save results…' to save them."},
    "device_default": {"tr": "Cihaz {n}", "en": "Device {n}"},
    "mode_single": {"tr": "Tek cihaz", "en": "Single device"},
    "mode_multi": {"tr": "Birden fazla cihaz", "en": "Several devices"},
    "lbl_device": {"tr": "Cihaz:", "en": "Device:"},
    "btn_dev_add": {"tr": "Cihaz ekle…", "en": "Add device…"},
    "btn_dev_ren": {"tr": "Adını değiştir…", "en": "Rename…"},
    "btn_dev_del": {"tr": "Cihazı sil", "en": "Delete device"},
    "dev_name_prompt": {"tr": "Cihaz (tarayıcı) adı, ör. TRIOS 5:", "en": "Device (scanner) name, e.g. TRIOS 5:"},
    "dev_del_ask": {"tr": "{name} cihazı ve {n} test dosyası listeden çıkarılsın mı?",
                    "en": "Remove device {name} and its {n} test files from the list?"},
    "single_merge_ask": {"tr": "Tek cihaz moduna geçilince yalnız ilk cihazın dosyaları kalır, diğerleri listeden "
                               "çıkarılır. Devam edilsin mi?",
                         "en": "In single-device mode only the first device's files are kept; the others are removed. "
                               "Continue?"},
    "pick_tests_title_dev": {"tr": "{name} — test STL dosyaları", "en": "{name} — test STL files"},
    "test_dup": {"tr": "Şu dosyalar zaten listede olduğu için eklenmedi:\n{files}",
                 "en": "These files are already in the list and were not added:\n{files}"},
    "tests_hint_dev": {"tr": "Her cihaz bir gruptur (group no). Dosyalar ada göre sıralanır; sıra numarası SpecimenNo "
                             "olur. Önce bir cihazın tüm STL'lerini ekleyin, sonra diğer cihaza geçin.",
                       "en": "Each device is a group (group no). Files are sorted by name; their position is the "
                             "SpecimenNo. Add all STLs of one device, then switch to the next device."},
    "status_files_ok_dev": {"tr": "Referans ve {g} cihazda toplam {n} test hazır. Devam edin.",
                            "en": "Reference and {n} tests on {g} device(s) ready. Continue."},
    "save_dlg_info_xlsx": {"tr": "Tüm sonuçlar tek bir Excel dosyasına yazılır: NESNE VERİLERİ, NESNELER ARASI, "
                                 "GRUP ÖZETİ (cihaz başına ortalama ± SS), İSTATİSTİK (testler, karma model) ve BİLGİ sayfaları.",
                           "en": "All results are written to a single Excel file: object data, inter-object data, "
                                 "group summary (mean ± SD per device) and info sheets."},
    "save_dlg_file": {"tr": "Dosya adı:", "en": "File name:"},
    "save_dlg_extras": {"tr": "Ayrıntılı dosyaları da kaydet (ısı haritası PNG, CSV, hizalanmış STL; ayrı klasöre)",
                        "en": "Also save detailed files (heat-map PNG, CSV, aligned STL; separate folder)"},
    "extras_suffix": {"tr": "_ayrintilar", "en": "_details"},
    "save_dlg_preview_xlsx": {"tr": "Excel dosyası: {path}", "en": "Excel file: {path}"},
    "save_dlg_preview_extras": {"tr": "Figürler ve veri dosyaları: {path}", "en": "Figures and data files: {path}"},
    "save_dlg_file_exists": {"tr": "Bu dosya zaten var:\n{path}\n\nÜzerine yazılsın mı?",
                             "en": "This file already exists:\n{path}\n\nOverwrite it?"},
    "xlsx_name": {"tr": "sonuclar", "en": "results"},
    "saved_xlsx": {"tr": "Kaydedildi: {path}", "en": "Saved: {path}"},
    "stats_running": {"tr": "İstatistik sekmesi hesaplanıyor…", "en": "Computing statistics sheet…"},
    "stats_failed": {"tr": "Excel kaydedildi ancak İSTATİSTİK sekmesi oluşturulamadı:\n{err}",
                     "en": "Excel saved, but the statistics sheet could not be created:\n{err}"},
    "save_dlg_name2": {"tr": "Ad:", "en": "Name:"},
    "save_grp_xlsx": {"tr": "Excel", "en": "Excel"},
    "item_xlsx": {"tr": "Excel sonuç dosyası (NESNE VERİLERİ, NESNELER ARASI, GRUP ÖZETİ, İSTATİSTİK, BİLGİ)",
                  "en": "Excel results file (object data, inter-object data, group summary, statistics, info)"},
    "save_grp_img": {"tr": "Figürler (PNG)", "en": "Figures (PNG)"},
    "save_grp_data": {"tr": "Veri dosyaları", "en": "Data files"},
    "item_png_heat": {"tr": "Isı haritası (her test için)", "en": "Heat map (per test)"},
    "item_png_pairs": {"tr": "İmplantlar arası şema — ΔD, Δθ (her test için)", "en": "Inter-implant diagram — ΔD, Δθ (per test)"},
    "item_png_axes": {"tr": "Nesneler ve eksenler — referans/test eksenleri, anatomik eksenler (her test için)",
                      "en": "Objects and axes — reference/test axes, anatomical axes (per test)"},
    "item_png_overlay": {"tr": "Üst üste bindirme görünümü (her test için)", "en": "Superimposition view (per test)"},
    "item_png_def": {"tr": "Nesne tanımları (referans üzerinde, bir kez)", "en": "Object definitions (on the reference, once)"},
    "item_csv_test": {"tr": "Test başına CSV'ler (nesne, yüzey, implantlar arası)", "en": "Per-test CSVs (object, surface, inter-object)"},
    "item_csv_summary": {"tr": "Özet CSV'ler (tüm testler birlikte + istatistik)", "en": "Summary CSVs (all tests + statistics)"},
    "item_matrix": {"tr": "Hizalama matrisi (her test için, .txt)", "en": "Alignment matrix (per test, .txt)"},
    "item_objects_json": {"tr": "Nesne tanımları (.json — programa tekrar yüklenebilir)",
                          "en": "Object definitions (.json — can be re-loaded)"},
    "item_aligned_stl": {"tr": "Hizalanmış test STL'leri (büyük dosya)", "en": "Aligned test STLs (large files)"},
    "item_cells_csv": {"tr": "Üçgen bazında ham sapma verisi (.csv, çok büyük dosya)",
                       "en": "Per-triangle raw deviation data (.csv, very large)"},
    "tip_png_heat": {"tr": "isi_haritasi.png", "en": "heatmap.png"},
    "tip_png_pairs": {"tr": "implantlar_arasi.png", "en": "inter_implant.png"},
    "tip_png_axes": {"tr": "nesneler_eksenler.png", "en": "objects_axes.png"},
    "tip_png_overlay": {"tr": "ust_uste.png", "en": "overlay.png"},
    "tip_png_def": {"tr": "nesne_tanimlari.png", "en": "object_definitions.png"},
    "tip_csv_test": {"tr": "nesne_sapmalari.csv, yuzey_sapmasi.csv, nesneler_arasi.csv",
                     "en": "object_deviations.csv, surface_deviation.csv, inter_object.csv"},
    "tip_csv_summary": {"tr": "OZET_*.csv", "en": "SUMMARY_*.csv"},
    "tip_matrix": {"tr": "hizalama_matrisi.txt", "en": "alignment_matrix.txt"},
    "tip_objects_json": {"tr": "nesneler.json", "en": "objects.json"},
    "tip_aligned_stl": {"tr": "<test>_hizali.stl", "en": "<test>_aligned.stl"},
    "tip_cells_csv": {"tr": "ucgen_verisi.csv", "en": "cell_data.csv"},
    "sel_all": {"tr": "Tümünü seç", "en": "Select all"},
    "sel_xlsx_only": {"tr": "Yalnız Excel", "en": "Excel only"},
    "sel_default": {"tr": "Varsayılan", "en": "Default"},
    "save_nothing": {"tr": "Kaydedilecek bir şey seçilmedi.", "en": "Nothing selected to save."},
    "btn_folder": {"tr": "Sonuç klasörünü aç", "en": "Open results folder"},
    "btn_png": {"tr": "Ekran görüntüsünü PNG kaydet…", "en": "Save screenshot as PNG…"},
    "btn_back_obj": {"tr": "← Nesneler / ayarlar", "en": "← Objects / settings"},
    "btn_new": {"tr": "Yeni dosyalar", "en": "New files"},
    "view_empty": {"tr": "Referans STL seçin", "en": "Select a reference STL"},
    "view_ref": {"tr": "Referans (kontrol)", "en": "Reference (control)"},
    "view_objects_def": {"tr": "Referans — nesneye tıklayarak ekleyin", "en": "Reference — click an object to add it"},
    "heat_title": {"tr": "Test − Referans: {name}", "en": "Test − Reference: {name}"},
    "overlay_legend": {"tr": "bej: referans, mavi: hizalanmış test",
                       "en": "beige: reference, blue: aligned test"},
    "axes_legend": {"tr": "yeşil: referans ekseni, kırmızı: test ekseni",
                    "en": "green: reference axis, red: test axis"},
    "status_need_ref": {"tr": "Referans (kontrol) STL dosyasını seçin.", "en": "Select the reference (control) STL."},
    "status_need_tests": {"tr": "En az bir test STL dosyası ekleyin.", "en": "Add at least one test STL."},
    "status_files_ok": {"tr": "Referans ve {n} test hazır. Devam edin.", "en": "Reference and {n} tests ready. Continue."},
    "status_objects": {"tr": "{n} nesne tanımlı. Nesneye tıklayarak ekleyin veya otomatik bulun.",
                       "en": "{n} objects defined. Click an object to add it or use auto-detect."},
    "analyzing": {"tr": "{n} test analiz ediliyor…", "en": "Analysing {n} tests…"},
    "analysis_failed": {"tr": "Analiz tamamlanamadı.", "en": "Analysis could not be completed."},
    "analysis_error": {"tr": "Analiz hatası", "en": "Analysis error"},
    "saving_png": {"tr": "Görseller kaydediliyor: {name}…", "en": "Saving images: {name}…"},
    "saved_to": {"tr": "Kaydedildi: {path}", "en": "Saved to: {path}"},
    "saved_msg": {"tr": "Kaydedildi:\n{path}", "en": "Saved:\n{path}"},
    "save_title": {"tr": "Kaydetme", "en": "Saving"},
    "save_failed": {"tr": "Sonuçlar kaydedilemedi:\n{err}", "en": "Results could not be saved:\n{err}"},

    # ------------------------------------------------------------ rapor
    "view_occ": {"tr": "Okluzal görünüm", "en": "Occlusal view"},
    "view_front": {"tr": "Önden görünüm", "en": "Frontal view"},
    "view_side_r": {"tr": "Yan görünüm 1", "en": "Side view 1"},
    "view_side_l": {"tr": "Yan görünüm 2", "en": "Side view 2"},
    "rep_heat_caption": {"tr": "{scope}: RMS {rms:.1f} µm · ortalama {mean:+.1f} µm · ±{tol:.0f} µm içinde %{pct:.1f}",
                         "en": "{scope}: RMS {rms:.1f} µm · mean {mean:+.1f} µm · within ±{tol:.0f} µm {pct:.1f}%"},
    "def_caption": {"tr": "Nesne tanımları (referans üzerinde)", "en": "Object definitions (on the reference)"},

    # ------------------------------------------------------------ dosya adları
    "results_folder": {"tr": "sapma_sonuclari", "en": "deviation_results"},
    "file_objects_json": {"tr": "nesneler.json", "en": "objects.json"},
    "file_obj_csv": {"tr": "nesne_sapmalari.csv", "en": "object_deviations.csv"},
    "file_surface_csv": {"tr": "yuzey_sapmasi.csv", "en": "surface_deviation.csv"},
    "file_pairs_csv": {"tr": "nesneler_arasi.csv", "en": "inter_object.csv"},
    "file_matrix": {"tr": "hizalama_matrisi.txt", "en": "alignment_matrix.txt"},
    "file_aligned": {"tr": "{name}_hizali.stl", "en": "{name}_aligned.stl"},
    "file_cells": {"tr": "ucgen_verisi.csv", "en": "cell_data.csv"},
    "file_heat": {"tr": "isi_haritasi.png", "en": "heatmap.png"},
    "file_pairs_png": {"tr": "implantlar_arasi.png", "en": "inter_implant.png"},
    "file_overlay": {"tr": "ust_uste.png", "en": "overlay.png"},
    "file_axes": {"tr": "nesneler_eksenler.png", "en": "objects_axes.png"},
    "file_def_png": {"tr": "nesne_tanimlari.png", "en": "object_definitions.png"},
    "file_sum_obj": {"tr": "OZET_nesne_sapmalari.csv", "en": "SUMMARY_object_deviations.csv"},
    "file_sum_surface": {"tr": "OZET_yuzey_sapmalari.csv", "en": "SUMMARY_surface_deviations.csv"},
    "file_sum_pairs": {"tr": "OZET_nesneler_arasi.csv", "en": "SUMMARY_inter_object.csv"},
    "file_sum_stats": {"tr": "OZET_istatistik.csv", "en": "SUMMARY_statistics.csv"},

    # ------------------------------------------------------------ komut satırı
    "cli_desc": {"tr": "Dental Trueness Analyzer — referans ile test taramaları arasında lineer ve açısal sapma.",
                 "en": "Dental Trueness Analyzer — linear and angular deviation between reference and test scans."},
    "cli_no_objects": {"tr": "Nesne yok: --objects nesneler.json verin veya --auto kullanın.",
                       "en": "No objects: pass --objects objects.json or use --auto."},
    "cli_error": {"tr": "  HATA: {err}", "en": "  ERROR: {err}"},
    "cli_done": {"tr": "Bitti. Sonuçlar: {path}", "en": "Done. Results: {path}"},
}
