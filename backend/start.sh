#!/bin/bash
# IA Backend Başlatıcı
# Kullanım: bash start.sh

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
DATA_DIR="$SCRIPT_DIR/data"

echo "📦 Gerekli paketler kontrol ediliyor..."
pip install flask flask-cors -q

echo ""
echo "🚀 IA Backend başlatılıyor..."
echo "   Admin paneli: http://localhost:5000 (API)"
echo "   Kullanıcı adı: admin"
echo "   Şifre:        ia_admin_2024"
echo ""
echo "Durdurmak için Ctrl+C"
echo "─────────────────────"

DATA_DIR="$DATA_DIR" python "$SCRIPT_DIR/app.py"
