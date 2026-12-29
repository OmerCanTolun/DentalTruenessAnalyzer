# Dental Trueness Analyzer v1.9 — Kurulum

Kurulum yöntemi Dental Wear Analyzer ile aynıdır; iki program yan yana kurulabilir (ayrı klasör ve ayarlar kullanır).

## macOS
1. Zip dosyasını açın.
2. **`Uygulamayi_Kur_Mac.command`** dosyasına çift tıklayın. Uygulama **Uygulamalar** klasörüne kopyalanır ve açılır.
   - "Geliştirici doğrulanamadı" uyarısında: **Sistem Ayarları → Gizlilik ve Güvenlik → "Yine de Aç"**, sonra tekrar çift tıklayın.
3. İlk açılışta kütüphaneler kurulur (3–10 dakika, internet gerekir). Bitince program kendiliğinden açılır.
4. Sonraki açılışlar: Launchpad, Spotlight ("Dental Trueness") veya Uygulamalar klasörü.

Elle kurulumda "uygulama hasarlı" uyarısı görürseniz:
```
xattr -dr com.apple.quarantine "/Applications/Dental Trueness Analyzer.app"
```

Gereksinim: Python 3.10–3.13 (önerilen 3.12, python.org).

## Windows
1. Python 3.12'yi python.org'dan kurun ("Add Python to PATH" kutusunu işaretleyin).
2. **`Uygulamayi_Kur_Windows.bat`** dosyasına çift tıklayın.
3. Masaüstünde ve Başlat menüsünde **Dental Trueness Analyzer** kısayolu oluşur.

## Python gerektirmeyen bağımsız uygulama
- macOS: `kaynak/Bagimsiz_Uygulama_Derle_Mac.command` → `kaynak/dist/Dental Trueness Analyzer.app`
- Windows: `kaynak/Bagimsiz_Uygulama_Derle_Windows.bat` → `kaynak\dist\DentalTruenessAnalyzer\DentalTruenessAnalyzer.exe`

## Kaldırma
- macOS: `Dental Trueness Analyzer.app` ile isterseniz `~/Library/Application Support/DentalTruenessAnalyzer`
  ve `~/Library/Logs/DentalTruenessAnalyzer` klasörlerini silin.
- Windows: `%LOCALAPPDATA%\DentalTruenessAnalyzer` klasörünü ve kısayolu silin.

## Sorun giderme
- macOS: `~/Library/Logs/DentalTruenessAnalyzer/launcher.log` ve `startup_error.log`
- Windows: `%LOCALAPPDATA%\DentalTruenessAnalyzer\startup_error.log`

## Kullanım
Ayrıntılı kullanım ve yöntem: `kaynak/README.md`.
