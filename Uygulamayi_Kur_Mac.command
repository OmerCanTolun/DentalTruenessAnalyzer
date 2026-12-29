#!/bin/bash
# Dental Trueness Analyzer'ı Uygulamalar klasörüne kurar ve macOS karantina işaretini kaldırır.
cd "$(dirname "$0")" || exit 1
APP="Dental Trueness Analyzer.app"
if [ ! -d "$APP" ]; then
  echo "\"$APP\" bulunamadı. Bu dosya ile aynı klasörde olmalı."
  read -r -p "Kapatmak için Enter'a basın…"
  exit 1
fi

DEST="/Applications"
if [ ! -w "$DEST" ]; then
  DEST="$HOME/Applications"
  mkdir -p "$DEST"
fi

echo "Dental Trueness Analyzer, $DEST klasörüne kuruluyor…"
rm -rf "$DEST/$APP"
cp -R "$APP" "$DEST/"
xattr -dr com.apple.quarantine "$DEST/$APP" 2>/dev/null
chmod +x "$DEST/$APP/Contents/MacOS/DentalTruenessAnalyzer"
touch "$DEST/$APP"   # Finder'ın simgeyi yenilemesi için

echo ""
echo "Kuruldu: $DEST/$APP"
echo "Program şimdi açılıyor. İlk açılışta kütüphane kurulumu 3–10 dakika sürebilir;"
echo "kurulum bitince pencere kendiliğinden açılacak."
open "$DEST/$APP"
sleep 3
