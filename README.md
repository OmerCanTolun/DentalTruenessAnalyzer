# Dental Trueness Analyzer

**Sürüm 1.9** · *English below*

Dental Trueness Analyzer, bir referans (kontrol) taramayı bir veya daha fazla test taramasıyla (STL) karşılaştırarak dijital implant ölçülerinin doğruluğunu (trueness) ölçen bir masaüstü uygulamasıdır.

Her test taraması referansa otomatik olarak çakıştırılır (best-fit). Ardından tarama gövdeleri (scan body) için şu değerler hesaplanır:

- **İmplant başına 3B konum sapması** (µm) ve anatomik bileşenleri: meziyo-distal (ΔX), bukko-lingual (ΔY), koronal-apikal (ΔZ)
- **İmplant başına eksen sapması** (°)
- **İmplantlar arası mesafe (ΔD) ve açı (Δθ) sapmaları**; bu ölçütler global çakıştırmadan bağımsızdır
- **Yüzey sapması**: renkli ısı haritası, alan ağırlıklı RMS ve ortalama işaretli sapma (vida kanalı hariç)
- **Çoklu cihaz çalışmaları** için tek Excel çıktısı: ham veriler, grup özeti ve istatistik sayfası (Shapiro-Wilk, Welch t / Mann-Whitney U, Hedges g, doğrusal karma model)

## Kurulum

Ayrıntılı kurulum: [`KURULUM.md`](KURULUM.md)

- **macOS:** `Uygulamayi_Kur_Mac.command` dosyasına çift tıklayın.
- **Windows:** Python 3.12'yi kurun, ardından `Uygulamayi_Kur_Windows.bat` dosyasına çift tıklayın.
- **Kaynaktan çalıştırma:** `kaynak/` klasöründe `pip install -r requirements.txt`, ardından `python app.py`.

Gereksinim: Python 3.10–3.13.

## Kullanım

1. **Dosyalar:** Referans STL'yi ve test STL'lerini seçin (tek cihaz veya birden fazla cihaz).
2. **Nesneler:** Tarama gövdelerini otomatik bulun veya modele tıklayarak ekleyin.
3. **Sonuçlar:** Isı haritasını ve tabloları inceleyin; kaydederken Excel'i, figürleri ve veri dosyalarını seçin.

Komut satırı:

```
python kaynak/trueness_cli.py REFERANS.stl --auto --group "Cihaz A" a1.stl a2.stl --group "Cihaz B" b1.stl b2.stl --xlsx calisma.xlsx
```

Ayrıntılı kullanım: [`kaynak/README.md`](kaynak/README.md)

## Belgeler

[`Belgeler_Docs/`](Belgeler_Docs) klasöründe:

- `DTA_Methods_EN.pdf`: yöntemler ve matematiksel formülasyon (İngilizce)
- `CSV_Ciktilari_Rehberi_TR.pdf` / `CSV_Outputs_Guide_EN.pdf`: çıktı dosyalarındaki sütunların açıklaması

## Atıf

Bu yazılımı kullanırsanız lütfen ilgili makaleye atıf yapın (yayımlandığında eklenecektir).

## Lisans

Lisans bilgisi eklenecektir.

---

## English

Dental Trueness Analyzer is a desktop application that measures the trueness of digital implant impressions by comparing a reference (control) scan with one or more test scans (STL).

Each test scan is superimposed on the reference automatically (best-fit). The program then computes, for each scan body:

- **Per-implant 3D position deviation** (µm) and its anatomical components: mesio-distal (ΔX), bucco-lingual (ΔY), corono-apical (ΔZ)
- **Per-implant axis deviation** (°)
- **Inter-implant distance (ΔD) and angulation (Δθ) deviations**, which do not depend on the global superimposition
- **Surface deviation**: colour heat map, area-weighted RMS and mean signed deviation (screw channel excluded)
- **Multi-device studies**: a single Excel output with raw data, group summary and a statistics sheet (Shapiro-Wilk, Welch t / Mann-Whitney U, Hedges g, linear mixed model)

**Installation:** see [`KURULUM.md`](KURULUM.md) (Turkish) or run from source: `pip install -r kaynak/requirements.txt`, then `python kaynak/app.py`. The interface is available in Turkish and English.

**Documentation:** [`Belgeler_Docs/DTA_Methods_EN.pdf`](Belgeler_Docs/DTA_Methods_EN.pdf) (methods and equations) and [`Belgeler_Docs/CSV_Outputs_Guide_EN.pdf`](Belgeler_Docs/CSV_Outputs_Guide_EN.pdf) (output columns).
