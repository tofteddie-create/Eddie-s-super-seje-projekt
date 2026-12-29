#!/usr/bin/env bash
# =============================================================================
# iPhone Flip Bot - Linux installer (kør på din Linux-laptop)
# =============================================================================
set -euo pipefail

BOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "============================================================"
echo "  iPhone Flip Bot - Installer"
echo "============================================================"
echo ""

# 1. Tjek at python3 findes
if ! command -v python3 >/dev/null 2>&1; then
    echo "❌ python3 ikke fundet. Installér det først (fx: sudo apt install python3 python3-pip python3-venv)"
    exit 1
fi

# 2. Opret virtuelt miljø
echo "[1/5] Opretter virtuelt Python-miljø..."
python3 -m venv "$BOT_DIR/.venv"

# 3. Installér afhængigheder
echo "[2/5] Installerer Python-pakker..."
"$BOT_DIR/.venv/bin/pip" install --upgrade pip
"$BOT_DIR/.venv/bin/pip" install -r "$BOT_DIR/requirements.txt"

# 4. Kopier .env.example til .env (hvis det ikke findes)
echo "[3/5] Konfigurerer .env..."
if [ ! -f "$BOT_DIR/.env" ]; then
    cp "$BOT_DIR/.env.example" "$BOT_DIR/.env"
    echo "   → .env oprettet. DU SKAL REDIGERE .env med dine egne værdier!"
else
    echo "   → .env findes allerede, springer over."
fi

# 5. Gør start-script eksekverbart
echo "[4/5] Opretter start-script..."
cat > "$BOT_DIR/start.sh" <<'STARTEOF'
#!/usr/bin/env bash
cd "$(dirname "$0")"
source .venv/bin/activate
export $(grep -v '^#' .env | xargs)
python discord_iphone_bot.py
STARTEOF
chmod +x "$BOT_DIR/start.sh"

echo ""
echo "[5/5] Færdig!"
echo ""
echo "============================================================"
echo "  NÆSTE SKRIN - VIGTIGT!"
echo "============================================================"
echo ""
echo "1. Rediger $BOT_DIR/.env og indsæt dine egne værdier:"
echo "   - DISCORD_TOKEN (fra Discord Developer Portal)"
echo "   - BOT_OWNER_ID (dit Discord-bruger-ID)"
echo "   - Kanal-ID'er (Vinted, DBA, Ødelagte, Terminal 1, Terminal 2)"
echo "   - ACCESS_TOKEN_WEB (Vinted cookie fra vinted.dk)"
echo ""
echo "2. Start botten:"
echo "   cd $BOT_DIR"
echo "   ./start.sh"
echo ""
echo "3. For at køre 24/7 i baggrunden (systemd):"
echo "   sudo cp iphone-bot.service /etc/systemd/system/"
echo "   sudo systemctl enable iphone-bot"
echo "   sudo systemctl start iphone-bot"
echo ""
