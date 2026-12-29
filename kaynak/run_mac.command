#!/bin/bash
cd "$(dirname "$0")" || exit 1
LOG_FILE="startup_error.log"
: > "$LOG_FILE"
{
  if [ ! -d ".venv" ]; then
    python3 -m venv .venv
  fi
  source .venv/bin/activate
  python -m pip install --upgrade pip
  pip install -r requirements.txt
  python app.py
} 2>&1 | tee "$LOG_FILE"
STATUS=${PIPESTATUS[0]}
if [ "$STATUS" -ne 0 ]; then
  echo ""
  echo "Program başlatılamadı. Hata kaydı: $LOG_FILE"
  echo "Bu pencereyi kapatmak için Enter'a basın."
  read
fi
exit "$STATUS"
