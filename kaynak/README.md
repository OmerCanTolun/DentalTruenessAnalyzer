# Dental Trueness Analyzer v1.9

*English instructions: see `README_EN.md`.*

Bir **referans (kontrol)** taramayı — örneğin ağız dışı / laboratuvar tarayıcısıyla alınmış model taramasını —
bir veya daha çok **test** taramasıyla karşılaştırır. Test taraması referansa otomatik olarak üst üste
bindirilir (best-fit), ardından:

- **Yüzey sapması:** renkli ısı haritası, RMS, ortalama (+/−), %95 mutlak sapma, ±tolerans içindeki alan yüzdesi
- **Nesne başına lineer sapma:** tarama gövdesi / abutment / analog / diş için 3B, dX, dY, dZ, eksenel ve yanal (µm)
- **Nesne başına açısal sapma:** nesne eksenleri arasındaki açı ve toplam dönme (°)
- **Nesneler arası:** referans ve testte nesneler arası mesafe ve açı farkları (hizalamadan bağımsız)
- **İstatistik:** testler arası n, ortalama, SS, ortanca, min, maks

## Çalıştırma

macOS: `run_mac.command` · Windows: `run_windows.bat` (ilk açılışta kütüphaneler kurulur).
Uygulama olarak kurulum için üst klasördeki `KURULUM.md` dosyasına bakın.

## Kullanım (3 adım)

1. **Dosyalar:** "Referans STL seç" ile kontrol taramasını, "Test STL ekle" ile bir veya birden çok test
   taramasını seçin.
2. **Nesneler:**
   - **"Silindirik nesneleri otomatik bul"** tarama gövdelerini, abutment ve analogları kendiliğinden bulur
     (üst yüzeyi düz, yan duvarı silindirik, modelden çıkıntı yapan nesneler).
   - Ya da referans modelde nesnenin üzerine **tıklayın**:
     - *Silindirik nesne:* tıklanan gövde otomatik ayrılır, ekseni ve üst merkez noktası bulunur.
     - *Serbest bölge:* tıklanan noktanın çevresindeki belirtilen yarıçaptaki yüzey (dişler, alanlar için).
   - Ada çift tıklayıp yeniden adlandırın (ör. implant bölgesi 14, 16, 24, 26).
   - **"Tanımları kaydet"** ile nesneleri JSON olarak saklayın; aynı referansla sonraki çalışmalarda
     **"Tanımları yükle"** ile aynı nesneler kullanılır (standart ölçüm için önerilir).
   - **Isı haritası kapsamı:** varsayılan *"Yalnız implantlar (tarama gövdeleri)"*. Yalnız tanımlı nesneler
     renklendirilir, modelin geri kalanı yarı saydam nötr renkte kalır. Yüzey istatistikleri (RMS, ortalama,
     tolerans yüzdesi) de yalnız bu yüzeyler üzerinden hesaplanır. Tüm model değerleri CSV'de `model_surface_*`
     sütunlarında bilgi amaçlı verilir. İstenirse "Tüm model" seçilebilir.
   - **Vida kanalını hariç tut** (varsayılan açık): tarama gövdesinin üstündeki vida kanalının içi
     otomatik bulunur (üst yüzeydeki deliğin yarıçapı ve içe bakan yüzeyler); ısı haritasında gri kalır ve
     yüzey RMS, lokal oturma (3B/açı) dahil hiçbir hesaplamaya katılmaz. CSV: `screw_channel_excluded`.
     Komut satırında `--include-channel` ile kapatılır.
   - Ayarlar: üst üste bindirme yöntemi, tolerans (varsayılan ±0,050 mm), ısı haritası ölçeği (varsayılan **Otomatik**: sapmaların %98'ini kapsayan yuvarlak değer, en az 2 × tolerans, tüm testlerde ortak).
3. **Sonuçlar:** Test seçin; ısı haritası / implantlar arası (ΔD, Δθ) / üst üste bindirme / nesneler ve eksenler görünümleri arasında geçin.
   Analiz bitince **"Sonuçları kaydet"** penceresi açılır: kayıt yerini (Gözat…) ve klasör adını siz
   belirlersiniz; isterseniz bu ad özet dosyalarının başına da eklenir (ör. `Calisma1_OZET_nesne_sapmalari.csv`).
   Varsayılan yer, son kullandığınız klasördür (ilk seferde referans dosyasının yanındaki `sapma_sonuclari/`).
   "Şimdi kaydetme" seçilirse sonuçlar ekranda kalır; daha sonra **"Sonuçları kaydet…"** düğmesiyle kaydedilebilir.

## Çıktılar

| Dosya | İçerik |
|---|---|
| `OZET_nesne_sapmalari.csv` | Tüm testler × nesneler (uzun format, SPSS/R için uygun) |
| `OZET_yuzey_sapmalari.csv` | Test başına yüzey metrikleri ve hizalama kalitesi |
| `OZET_nesneler_arasi.csv` | Nesne çiftleri: referans/test mesafesi ve açısı, farkları |
| `OZET_istatistik.csv` | Nesne ve ölçüt başına tanımlayıcı istatistik (ALL = tüm nesneler) |
| `nesneler.json`, `nesne_tanimlari.png` | Kullanılan nesne tanımları ve kontrol görseli |
| `<test>/isi_haritasi.png` | Sapma haritası (mavi −, yeşil ±tolerans, kırmızı +). İmplant kapsamında: okluzal ve önden genel görünüm + her tarama gövdesi için vestibül, palatinal, okluzal ve yan yakın görünüm |
| `<test>/implantlar_arasi.png` | İmplantlar arası şema: her çift için çizgi (rengi ΔD), numaralı tablo (D_ref, D_test, ΔD µm, θ_ref, θ_test, Δθ °) ve her implantın 3B konum / eksen sapması |
| `<test>/ust_uste.png`, `<test>/nesneler_eksenler.png` | Üst üste bindirme; referans (yeşil) ve test (kırmızı) eksenleri |
| `<test>/hizalama_matrisi.txt` | Test → referans 4×4 rijit dönüşüm matrisi |
| `<test>/<test>_hizali.stl` | Referans koordinatlarına taşınmış test taraması (başka yazılımda kontrol için) |

Tüm CSV değerleri **mm** ve **derece** cinsindendir (arayüz tablosunda µm gösterilir).

### Anatomik koordinat sistemi (M-D, B-L, C-A)

Her implant için lineer sapma anatomik eksenlere de ayrılır (`OZET_nesne_sapmalari.csv` dosyasının sonundaki sütunlar):

- **C-A** = implant (tarama gövdesi) ekseni, + = koronal/okluzal. `dCA_top_mm` = `axial_top_mm`.
- **M-D** = ark eğrisinin implant noktasındaki teğeti, + = distal (ark ortasından uzağa).
- **B-L** = C-A ve M-D'ye dik yön, + = bukkal/vestibül (ark dışına).

Ark eğrisi, ≥3 implantta üst merkez noktalarına (okluzal düzlemde) uydurulan ikinci derece eğridir; ark
ortası bu eğrinin tepe noktasıdır. Ark ortasına 3 mm'den yakın implantlarda ve <3 implant olduğunda M-D'nin
işareti anatomik değildir (`MD_sign_anatomical = False`); mutlak değerler (`abs_dMD_top_mm` …) her zaman geçerlidir.
Yeni sütunlar: `dMD/dBL/dCA_top_mm` (işaretli), `abs_dMD/abs_dBL/abs_dCA_top_mm` (|ΔX|, |ΔY|, |ΔZ|),
`dMD/dBL/dCA_base_mm` (taban noktası), `tilt_MD_deg`, `tilt_BL_deg` (açısal sapmanın M-D ve B-L düzlemlerindeki
bileşenleri), `MD_axis_*`, `BL_axis_*` (eksen vektörleri), `anat_frame_method`, `MD_sign_anatomical`.
Eksenler `nesne_tanimlari.png` ve `nesneler_eksenler.png` görsellerinde oklarla gösterilir
(kırmızı D = M-D, yeşil B = B-L, mavi C = C-A). Mevcut sütunların Excel harfleri değişmemiştir.

## Çoklu cihaz çalışması ve tek Excel çıktısı (v1.7)

1. **Dosyalar** adımında *Tek cihaz* veya *Birden fazla cihaz* seçin.
   - *Birden fazla cihaz*: "Cihaz ekle…" ile her tarayıcıyı (ör. TRIOS 5, Primescan) ekleyin. Listeden cihazı seçip
     "Test STL ekle…" ile o cihazın tüm taramalarını yükleyin, sonra diğer cihaza geçin.
   - Cihazın sırası **group no** (1, 2, …), dosyanın cihaz içindeki sırası **SpecimenNo** olur. Dosyalar ada göre
     (sayılar doğal sırayla: 1, 2, …, 10) sıralanır.
2. Analiz bitince kayıt penceresinde yer ve **Excel dosya adı** seçilir; sonuç **tek bir .xlsx** dosyasıdır:
   - **NESNE VERİLERİ**: sıra no, group no, SpecimenNo, implant, angular_dev_deg, d3D_top_mm, local_fit_overlap,
     DX, DY, DZ, surface_rms_mm, surface_mean_mm. DX/DY/DZ = anatomik M-D / B-L / C-A (mm, işaretli).
   - **NESNELER ARASI**: sıra no, group no, SpecimenNo, implant çifti, ref/test_distance_mm, distance_diff_mm,
     ref/test_angle_deg, angle_diff_deg.
   - **GRUP ÖZETİ**: cihaz başına ortalama ± SS ve n (Excel formülleri): ΔD, α, |ΔX|, |ΔY|, |ΔZ|, yüzey RMS,
     implantlar arası |ΔD| ve |Δθ| …
   - **İSTATİSTİK**: tanımlayıcı istatistik (tarama düzeyi ve tüm ölçümler; n, ortalama, SS, SH, %95 GA, ortanca,
     çeyrekler, min, maks, DK), Shapiro-Wilk normallik, gruplar arası karşılaştırma (2 cihaz: Welch t, Mann-Whitney U,
     fark ve %95 GA, Hedges g, rank-biserial r; ≥3 cihaz: ANOVA, Kruskal-Wallis), doğrusal karma model
     (değer ~ cihaz + (1 | tarama), ICC) ve implant bazında ortalama ± SS. Birincil analiz birimi taramadır.
   - **BİLGİ**: cihaz adları, SpecimenNo ↔ dosya adı eşleşmesi, hizalama kalitesi, ayarlar, sütun açıklamaları.
   Kayıt penceresinde neyin kaydedileceğini seçersiniz: **Excel** dosyası ve/veya **figürler** (ısı haritası,
   implantlar arası şema, nesneler ve eksenler, üst üste bindirme, nesne tanımları) ve **veri dosyaları** (test başına
   ve özet CSV'ler, hizalama matrisi, nesneler.json, hizalanmış STL, üçgen verisi). "Tümünü seç", "Yalnız Excel" ve
   "Varsayılan" düğmeleri hızlı seçim sağlar; son seçim hatırlanır. Figürler ve veri dosyaları `<ad>_ayrintilar`
   klasörüne, her test için `G<grup>_<SpecimenNo>_<dosya>` alt klasörüne yazılır.
3. Komut satırı: `python trueness_cli.py REF.stl --auto --group "TRIOS 5" t1.stl t2.stl --group Primescan p1.stl p2.stl --xlsx calisma.xlsx`

## Yöntem

1. **Üst üste bindirme:** Ana eksen (PCA) ve yukarı yön eşleştirme hipotezlerinden kaba hizalama, ardından
   trimmed point-to-plane ICP (best-fit, en iyi %90 nokta). Seçenek: tüm yüzey veya nesneler hariç yüzey.
   Kalite: 0,2 mm içindeki test noktalarının RMSE'si ve örtüşme oranı.
2. **Yüzey sapması:** Her referans üçgeninden hizalanmış test yüzeyine en yakın noktaya mesafe; referans
   normaline göre işaretli (+ = test dışarıda/fazla, − = test içeride/eksik). 1 mm'den uzak veya test
   tarama kenarına düşen noktalar eşleşmemiş sayılır (`matched_area_percent`). İstatistikler alan ağırlıklıdır.
3. **Nesne tanımı (silindirik):** Yan yüzey normallerine en dik yön = eksen; eksen yönünde en yüksek düz yüzey
   = üst yüzey; dışa bakan yan duvara dayanıklı çember uydurma = eksen konumu ve çap. Dişeti / model tabanı
   (yukarı veya içe bakan yüzeyler) nesneye dahil edilmez.
4. **Nesne sapması:** Global hizalamadan sonra referans nesne yüzeyi, test yüzeyine ayrıca lokal ICP ile
   oturtulur (tarama gövdesi kütüphane eşleştirmesine benzer). Bu lokal rijit dönüşüm, test nesnesinin
   referansa göre konum ve yön farkıdır:
   - `d3D_top`, `dX/dY/dZ_top`: üst merkez noktasının yer değiştirmesi (referans STL koordinat sistemi)
   - `axial_top`: nesne ekseni boyunca bileşen (+ = okluzale doğru, dikey sapma)
   - `lateral_top`: eksene dik bileşen (yatay sapma)
   - `d3D_base`, `d3D_centroid`: taban noktası ve ağırlık merkezi için 3B sapma
   - `angular_dev_deg`: referans ve test eksenleri arasındaki açı (**açısal sapma**)
   - `total_rotation_deg`, `twist_about_axis_deg`: toplam dönme ve eksen etrafındaki dönme
   - `local_fit_rmse_mm`, `local_fit_overlap`: lokal oturma kalitesi
5. **Nesneler arası:** referans ve testte üst merkez noktaları arası mesafe ve eksenler arası açı.
   Bu ölçütler global hizalamadan etkilenmez.

### Doğrulama

Yapay test: referans 75° döndürüldü, örgüsü seyreltildi, 10 µm gürültü eklendi, kenarları kırpıldı ve bir
tarama gövdesi bilinen miktarda (3B 366,4 µm, 1,500°) yer değiştirildi. Program 364,9 µm ve 1,495° ölçtü;
değiştirilmeyen gövdelerde sapma 1–3 µm ve ≤0,02° bulundu. Aynı dosya kendisiyle karşılaştırıldığında tüm
değerler 0'dır.

## Komut satırı (toplu analiz)

```
python trueness_cli.py REFERANS.stl TEST1.stl TEST2.stl --auto
python trueness_cli.py REFERANS.stl testler/*.stl --objects nesneler.json --out sonuclar
```
Seçenekler: `--out KLASÖR`, `--prefix AD`, `--scope objects|all` (ısı haritası kapsamı, varsayılan objects), `--align all|exclude_objects`, `--tol 0.05`, `--scale 0` (0 = otomatik, varsayılan), `--no-png`,
`--no-aligned-stl`, `--cells-csv`, `--lang tr|en`.

## Notlar ve sınırlamalar

- Precision (kesinlik) çalışmasında test taramalarından birini referans olarak seçebilirsiniz.
- Otomatik bulma yalnız üstü düz, silindirik nesneleri arar; dişleri "Serbest bölge" ile ekleyin.
- Isı haritası ve nesne sonuçlarının güvenilirliği hizalamaya bağlıdır: sarı uyarıları ve
  "Üst üste bindirme" görünümünü kontrol edin.
- Sonuçları ilk kullanımda Geomagic Control X gibi bir yazılımla birkaç örnekte karşılaştırmanız önerilir
  (hizalanmış STL'ler bu amaçla kaydedilir).
