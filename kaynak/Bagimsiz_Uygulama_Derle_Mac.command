#!/bin/bash
# Python gerektirmeyen, paylaşılabilir "Dental Trueness Analyzer.app" derler (PyInstaller).
# Çıktı: kaynak/dist/Dental Trueness Analyzer.app   (yaklaşık 10–20 dakika, ~800 MB)
cd "$(dirname "$0")" || exit 1
set -e
PY=""
for c in python3.12 python3.11 python3.13 python3.10 python3; do
  if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(0 if (3,10)<=sys.version_info[:2]<=(3,13) else 1)'; then PY="$(command -v $c)"; break; fi
done
[ -z "$PY" ] && { echo "Python 3.10–3.13 bulunamadı (python.org'dan 3.12 kurun)."; read -r; exit 1; }
echo "Python: $PY"
[ -d .build_venv ] || "$PY" -m venv .build_venv
source .build_venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
rm -rf build "dist/Dental Trueness Analyzer.app" dist/DentalTruenessAnalyzer
pyinstaller --noconfirm DentalTruenessAnalyzer.spec
codesign --force --deep -s - "dist/Dental Trueness Analyzer.app" || true
echo ""
echo "Kurulum doğrulaması yapılıyor…"
"dist/Dental Trueness Analyzer.app/Contents/MacOS/DentalTruenessAnalyzer" --help >/dev/null 2>&1 || true
echo "Hazır: $(pwd)/dist/Dental Trueness Analyzer.app"
read -r -p "Uygulamalar klasörüne kopyalansın mı? (e/h) " ans
if [ "$ans" = "e" ] || [ "$ans" = "E" ]; then
  rm -rf "/Applications/Dental Trueness Analyzer.app"
  cp -R "dist/Dental Trueness Analyzer.app" /Applications/ && xattr -dr com.apple.quarantine "/Applications/Dental Trueness Analyzer.app" 2>/dev/null
  echo "Kopyalandı: /Applications/Dental Trueness Analyzer.app"
  open "/Applications/Dental Trueness Analyzer.app"
fi
