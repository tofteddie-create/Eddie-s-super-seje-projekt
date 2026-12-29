# iPhone Flip Bot

Discord-bot der scraper Vinted + DBA efter billige iPhones, vurderer flip-potentiale og sender annoncer til Discord-kanaler.

## Funktioner

| Funktion | Beskrivelse |
|----------|-------------|
| 🔍 **Vinted + DBA scraping** | Finder nye iPhone-annoncer hvert 30-60 sekund |
| 💰 **Flip-vurdering** | Beregner est. fortjeneste og ROI baseret på gensalgspris |
| 📢 **4 output-kanaler** | Vinted, DBA, Ødelagte, Bedste bud |
| 🚨 **@everyone ved sindssyge pulls** | 1500 kr+ profit → @everyone i Bedste Bud-kanalen |
| 🎛️ **Kontrol-panel** | Knapper i Discord til Manuel Scan, Auto Scan, Bot tænd/sluk, Status |
| 💻 **Terminal-kanaler** | Kør shell-kommandoer fra Discord (kun bot-ejer) |
| 🔄 **Huskede annoncer** | sender hver annonce kun én gang (gemmes i seen_urls.json) |

## Hurtig start (Linux)

```bash
# 1. Klon repo
git clone <DIT_REPO>
cd iPhone-flip-bot

# 2. Kør installer
chmod +x install.sh
./install.sh

# 3. Rediger .env med dine værdier
nano .env

# 4. Start botten
./start.sh
```

## Miljøvariabler (.env)

Kopier `.env.example` til `.env` og udfyld:

| Variabel | Beskrivelse | Påkrævet |
|----------|-------------|----------|
| `DISCORD_TOKEN` | Discord bot-token | Ja |
| `BOT_OWNER_ID` | Dit Discord-bruger-ID | Ja |
| `VINTED_CHANNEL_ID` | Kanal til Vinted-annoncer | Ja |
| `DBA_CHANNEL_ID` | Kanal til DBA-annoncer | Ja |
| `ØDELAGTE_CHANNEL_ID` | Kanal til ødelagte iPhones | Ja |
| `TERMINAL_CHANNEL_ID_1` | Terminal-kanal 1 | Ja |
| `TERMINAL_CHANNEL_ID_2` | Terminal-kanal 2 | Ja |
| `ACCESS_TOKEN_WEB` | Vinted cookie fra vinted.dk | Ja |
| `BEDSTE_BUD_CHANNEL_ID` | Ekstra kanal for bedste bud (0 = fra) | Nej |
| `BEDSTE_PROFIT_TERSKEL` | Profit-grænse for Bedste Bud-kanalen (default: 1000) | Nej |
| `INSANE_PROFIT_TERSKEL` | Profit-grænse for @everyone (default: 1500) | Nej |
| `MIN_PROFIT_FILTER` | Mindste profit for at vise annonce (default: 300) | Nej |
| `SCAN_INTERVAL_MIN` | Mindste sekunder mellem scans (default: 30) | Nej |
| `SCAN_INTERVAL_MAX` | Højeste sekunder mellem scans (default: 60) | Nej |

### Sådan finder du kanal-ID
1. Slå **Developer Mode** til i Discord: Indstillinger → Avanceret → Udviklertilstand
2. Højreklik på en kanal → **Kopier kanal-ID**

### Sådan finder du Vinted cookie
1. Åbn [vinted.dk](https://www.vinted.dk) i din browser
2. Tryk F12 → **Application** → **Cookies** → `https://www.vinted.dk`
3. Kopier værdien af `access_token_web`

## Kør 24/7 på Linux (systemd)

Opret filen `/etc/systemd/system/iphone-bot.service`:

```ini
[Unit]
Description=iPhone Flip Bot
After=network.target

[Service]
Type=simple
WorkingDirectory=/home/dit-brugernavn/iPhone-flip-bot
ExecStart=/home/dit-brugernavn/iPhone-flip-bot/.venv/bin/python discord_iphone_bot.py
EnvironmentFile=/home/dit-brugernavn/iPhone-flip-bot/.env
Restart=always
RestartSec=30
User=dit-brugernavn

[Install]
WantedBy=multi-user.target
```

Så kør:

```bash
sudo systemctl daemon-reload
sudo systemctl enable iphone-bot
sudo systemctl start iphone-bot
sudo systemctl status iphone-bot
```

## Kommandoer i Discord

| Kommando | Beskrivelse |
|----------|-------------|
| `!ip scan` | Tving en manuel scan nu |
| `!ip status` | Vis bot-status |
| `!ip reset` | Nulstil huskede annoncer |
| `!ip cwd` | Vis nuværende mappe |

## Kontrol-panel knapper

I Terminal Channel 1 findes et kontrol-panel med knapper:
- **Manuel Scan** – kør én scan med det samme
- **Auto Scan** – tænd/sluk automatisk scanning
- **Bot** – tænd/sluk hele botten
- **Status** – vis detaljeret status (ephemeral)

## Filer i repoet

| Fil | Formål |
|-----|--------|
| `discord_iphone_bot.py` | Hovedbot-koden |
| `vinted_iphone_scraper.py` | Scraper til Vinted + DBA |
| `.env.example` | Skabelon for miljøvariabler (kopier til `.env`) |
| `.gitignore` | Udelukker hemmeligheder og state-filer |
| `requirements.txt` | Python-afhængigheder |
| `install.sh` | Linux-installer |
| `start.sh` | Genvej til at starte botten (oprettes af install.sh) |

## ⚠️ Sikkerhed

- **Del aldrig din `.env`-fil** – den indeholder dit Discord-token og Vinted cookie
- `.env` er allerede i `.gitignore` og vil aldrig blive commit'et
- Del ikke `seen_urls.json` eller `control_panel.json` – de indeholder bot-tilstand
