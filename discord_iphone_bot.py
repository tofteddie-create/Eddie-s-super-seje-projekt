"""
Discord iPhone Flip Bot + to terminal-kanaler
=============================================

- Vinted + DBA scraping med flip-vurdering
- 4 output-kanaler: Vinted, DBA, Ødelagte, Bedste bud
- 2 fuldgyldige terminal-kanaler (kør shell-kommandoer fra Discord)
- Scanner hvert 30-60 sekund (tilfældigt), kun nye annoncer

Forudsætninger:
    pip install curl_cffi discord.py python-dotenv

Opsætning:
  1. Opret bot på https://discord.com/developers/applications
  2. Kopier token til miljøvariablen DISCORD_TOKEN
  3. Slå Message Content Intent til under Bot
  4. Inviter botten med scope: bot + Administrator
  5. Højreklik på kanaler → Kopier kanal-ID, sæt som miljøvariabler
  6. Sæt din Discord-bruger-ID som BOT_OWNER_ID (kun du må bruge terminalerne)
  7. Sæt Vinted access_token_web cookie som ACCESS_TOKEN_WEB
  8. Kopier .env.example til .env og udfyld dine værdier
  9. Kør: python discord_iphone_bot.py

Alle hemmeligheder og kanal-ID'er hentes fra miljøvariabler (eller .env-fil).
Intet følsomt er hardcoded i denne fil.
"""

import asyncio
import json
import logging
import os
import random
import shlex
from datetime import datetime
from pathlib import Path

from curl_cffi import requests
import discord
from discord.ext import commands, tasks
from discord.ui import Button, View

# Genbrug scraper-funktioner fra den eksisterende fil
from vinted_iphone_scraper import (
    scrape_vinted,
    scrape_dba,
)


# ══════════════════════════════════════════════════════════════════════════════
# KONFIGURATION  ← Sæt disse som miljøvariabler (se .env.example)
# ══════════════════════════════════════════════════════════════════════════════


def _env_str(key: str, default: str | None = None) -> str | None:
    """Hent en streng-miljøvariabel."""
    return os.getenv(key, default)


def _env_int(key: str, default: int | None = None) -> int | None:
    """Hent en int-miljøvariabel."""
    val = os.getenv(key)
    if val is None:
        return default
    try:
        return int(val)
    except ValueError:
        log.warning(f"Miljøvariablen {key}={val!r} er ikke et gyldigt heltal, bruger default={default}")
        return default


def _env_bool(key: str, default: bool = True) -> bool:
    """Hent en bool-miljøvariabel."""
    val = os.getenv(key)
    if val is None:
        return default
    return val.lower() in ("1", "true", "yes", "y", "on")


# Krævede hemmeligheder (ingen default – boten nægter at starte hvis de mangler)
DISCORD_TOKEN = _env_str("DISCORD_TOKEN")

# Din Discord-bruger-ID (kun du må bruge terminalerne)
BOT_OWNER_ID = _env_int("BOT_OWNER_ID")

# Output-kanaler for scrapede iPhones
VINTED_CHANNEL_ID = _env_int("VINTED_CHANNEL_ID")
DBA_CHANNEL_ID = _env_int("DBA_CHANNEL_ID")
ØDELAGTE_CHANNEL_ID = _env_int("ØDELAGTE_CHANNEL_ID")

# Ekstra kanal: de BEDSTE bud sendes hertil isteden for platform-kanalerne
BEDSTE_BUD_CHANNEL_ID = _env_int("BEDSTE_BUD_CHANNEL_ID", 0)

# Når et bud opfylder dette kriterium, kommer det i Bedste Bud-kanalen
BEDSTE_PROFIT_TERSKEL = _env_int("BEDSTE_PROFIT_TERSKEL", 1000)

# Når et bud opfylder dette kriterium, smides @everyone på beskeden
INSANE_PROFIT_TERSKEL = _env_int("INSANE_PROFIT_TERSKEL", 1500)

# Annoncer med minus profit eller under denne værdi smides helt væk
MIN_PROFIT_FILTER = _env_int("MIN_PROFIT_FILTER", 300)

# De to terminal-kanaler (begge er fuldgyldige terminaler)
TERMINAL_CHANNEL_ID_1 = _env_int("TERMINAL_CHANNEL_ID_1")
TERMINAL_CHANNEL_ID_2 = _env_int("TERMINAL_CHANNEL_ID_2")

# Scanner hvert X sekund (tilfældigt mellem SCAN_INTERVAL_MIN og SCAN_INTERVAL_MAX)
SCAN_INTERVAL_MIN = _env_int("SCAN_INTERVAL_MIN", 30)
SCAN_INTERVAL_MAX = _env_int("SCAN_INTERVAL_MAX", 60)

SEEN_FILE = _env_str("SEEN_FILE", "seen_urls.json")
CONTROL_PANEL_FILE = _env_str("CONTROL_PANEL_FILE", "control_panel.json")

# Vinted cookie
ACCESS_TOKEN_WEB = _env_str("ACCESS_TOKEN_WEB")


# ══════════════════════════════════════════════════════════════════════════════
# Logging
# ══════════════════════════════════════════════════════════════════════════════

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("iphone-bot")

# Valider at krævede hemmeligheder er til stede
_missing = []
if not DISCORD_TOKEN:
    _missing.append("DISCORD_TOKEN")
if ACCESS_TOKEN_WEB is None:
    _missing.append("ACCESS_TOKEN_WEB")
if BOT_OWNER_ID is None:
    _missing.append("BOT_OWNER_ID")
if VINTED_CHANNEL_ID is None:
    _missing.append("VINTED_CHANNEL_ID")
if DBA_CHANNEL_ID is None:
    _missing.append("DBA_CHANNEL_ID")
if ØDELAGTE_CHANNEL_ID is None:
    _missing.append("ØDELAGTE_CHANNEL_ID")
if TERMINAL_CHANNEL_ID_1 is None:
    _missing.append("TERMINAL_CHANNEL_ID_1")
if TERMINAL_CHANNEL_ID_2 is None:
    _missing.append("TERMINAL_CHANNEL_ID_2")
if _missing:
    raise SystemExit(
        f"Manglende påkrævede miljøvariabler: {', '.join(_missing)}\n"
        f"Sæt dem i .env eller som miljøvariabler før du starter botten."
    )

FARVER = {
    "grøn": 0x2ECC71,
    "gul": 0xF1C40F,
    "rød": 0xE74C3C,
    "hvid": 0x95A5A6,
    "standard": 0x3498DB,
}

intents = discord.Intents.default()
intents.message_content = True  # nødvendigt for at læse beskeder
bot = commands.Bot(command_prefix="!ip ", intents=intents)

# Tilstand
seen_urls: set[str] = set()
terminal_cwd: str = str(Path.cwd())  # nuværende mappe for terminal-kanaler (hukommelse)

# Bot-tilstand (styres via kontrol-panelet i Terminal Channel 1)
bot_active: bool = True
auto_scan_enabled: bool = True
control_panel_msg_id: int | None = None
CONTROL_PANEL_FILE = CONTROL_PANEL_FILE  # bruger værdien fra miljøvariablen ovenfor

# Scanner baggrundsopgave (kører i et loop med tilfældigt interval)
scanner_task: asyncio.Task | None = None


# ══════════════════════════════════════════════════════════════════════════════
# Hjælpere: seen URLs (gemmes på disk for at huske mellem genstarter)
# ══════════════════════════════════════════════════════════════════════════════


def load_seen_urls() -> None:
    global seen_urls
    if os.path.exists(SEEN_FILE):
        try:
            with open(SEEN_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                seen_urls = set(data.get("urls", []))
                log.info(f"Indlæste {len(seen_urls)} tidligere sete URLs")
        except Exception as e:
            log.warning(f"Kunne ikke indlæse {SEEN_FILE}: {e}")
            seen_urls = set()


def save_seen_urls() -> None:
    try:
        with open(SEEN_FILE, "w", encoding="utf-8") as f:
            json.dump({"urls": sorted(seen_urls)}, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log.warning(f"Kunne ikke gemme {SEEN_FILE}: {e}")


def er_ny(url: str) -> bool:
    """Returner True hvis URL ikke er set før, og husk den herefter."""
    if url in seen_urls:
        return False
    seen_urls.add(url)
    return True


# ══════════════════════════════════════════════════════════════════════════════
# Kontrol-panel tilstand (gemmes på disk så embedet genfindes efter genstart)
# ══════════════════════════════════════════════════════════════════════════════


def load_control_panel_id() -> None:
    global control_panel_msg_id
    if os.path.exists(CONTROL_PANEL_FILE):
        try:
            with open(CONTROL_PANEL_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                control_panel_msg_id = data.get("message_id")
                if control_panel_msg_id:
                    log.info(f"Indlæste kontrol-panel message ID: {control_panel_msg_id}")
        except Exception as e:
            log.warning(f"Kunne ikke indlæse {CONTROL_PANEL_FILE}: {e}")
            control_panel_msg_id = None


def save_control_panel_id() -> None:
    try:
        with open(CONTROL_PANEL_FILE, "w", encoding="utf-8") as f:
            json.dump({"message_id": control_panel_msg_id}, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log.warning(f"Kunne ikke gemme {CONTROL_PANEL_FILE}: {e}")


def lav_control_panel_embed() -> discord.Embed:
    """Lav embed'et der sendes i Terminal Channel 1 med kontrol-knapper."""
    emb = discord.Embed(
        title="🤖 iPhone Flip Bot – Kontrolpanel",
        description=(
            "Brug knapperne nedenfor til at styre botten.\n"
            "Kun bot-ejer kan bruge knapperne.\n\n"
            "• **Manuel Scan** – kør én scan af Vinted + DBA med det samme\n"
            "• **Auto Scan** – tænd/sluk automatisk scanning hvert 30-60 sekund\n"
            "• **Bot** – tænd/sluk hele botten (ingen scanning når slukket)\n"
            "• **Status** – vis nuværende bot-status (ephemeral)"
        ),
        color=0x3498DB,
        timestamp=datetime.utcnow(),
    )
    emb.add_field(
        name="Bot aktiv",
        value="✅ Ja" if bot_active else "❌ Nej",
        inline=True,
    )
    emb.add_field(
        name="Auto scan",
        value="✅ Tændt" if auto_scan_enabled else "❌ Slukket",
        inline=True,
    )
    emb.add_field(
        name="Scanner kører",
        value="✅ Ja" if scanner_task and not scanner_task.done() else "❌ Nej",
        inline=True,
    )
    emb.set_footer(text="iPhone Flip Bot • Kontrolpanel")
    return emb


class ControlPanel(View):
    """Vedvarende kontrol-panel med knapper i Terminal Channel 1."""

    def __init__(self) -> None:
        super().__init__(timeout=None)  # persistent – virker efter genstart

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != BOT_OWNER_ID:
            await interaction.response.send_message(
                "🔒 Kun bot-ejer må bruge kontrol-panelet.", ephemeral=True
            )
            return False
        return True

    # ── Manual Scan ──
    @discord.ui.button(
        label="🔄 Manuel Scan",
        style=discord.ButtonStyle.green,
        custom_id="control_manual_scan",
    )
    async def btn_manual_scan(self, interaction: discord.Interaction, button: Button) -> None:
        await interaction.response.defer(ephemeral=True)
        try:
            await kør_scan()
            await interaction.followup.send("✅ Manuel scan udført.", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ Scan fejlede: {e}", ephemeral=True)

    # ── Auto Scan toggle ──
    @discord.ui.button(
        label="⏹ Auto Scan: Tændt",
        style=discord.ButtonStyle.red,
        custom_id="control_auto_scan",
    )
    async def btn_auto_scan(self, interaction: discord.Interaction, button: Button) -> None:
        global auto_scan_enabled
        auto_scan_enabled = not auto_scan_enabled
        if auto_scan_enabled:
            button.label = "⏹ Auto Scan: Tændt"
            button.style = discord.ButtonStyle.red
        else:
            button.label = "▶ Auto Scan: Slukket"
            button.style = discord.ButtonStyle.blurple
        await interaction.response.edit_message(view=self)
        await interaction.followup.send(
            f"Auto scan er nu {'TÆNDT' if auto_scan_enabled else 'SLUKKET'}.", ephemeral=True
        )

    # ── Bot toggle ──
    @discord.ui.button(
        label="🟢 Bot: Tændt",
        style=discord.ButtonStyle.green,
        custom_id="control_bot_toggle",
    )
    async def btn_bot_toggle(self, interaction: discord.Interaction, button: Button) -> None:
        global bot_active, auto_scan_enabled
        bot_active = not bot_active
        if bot_active:
            auto_scan_enabled = True
            button.label = "🟢 Bot: Tændt"
            button.style = discord.ButtonStyle.green
            # Genstart scanner hvis den ikke kører
            global scanner_task
            if scanner_task is None or scanner_task.done():
                scanner_task = asyncio.create_task(scanner())
        else:
            button.label = "🔴 Bot: Slukket"
            button.style = discord.ButtonStyle.red

        # Opdater auto scan-knappens farve/label til at matche
        for child in self.children:
            if getattr(child, "custom_id", None) == "control_auto_scan":
                if auto_scan_enabled:
                    child.label = "⏹ Auto Scan: Tændt"
                    child.style = discord.ButtonStyle.red
                else:
                    child.label = "▶ Auto Scan: Slukket"
                    child.style = discord.ButtonStyle.blurple

        await interaction.response.edit_message(embed=lav_control_panel_embed(), view=self)
        await interaction.followup.send(
            f"Bot er nu {'TÆNDT' if bot_active else 'SLUKKET'}.", ephemeral=True
        )

    # ── Status ──
    @discord.ui.button(
        label="📊 Status",
        style=discord.ButtonStyle.grey,
        custom_id="control_status",
    )
    async def btn_status(self, interaction: discord.Interaction, button: Button) -> None:
        msg = (
            "**📊 Bot-status**\n"
            f"• Bot aktiv: {'✅ Ja' if bot_active else '❌ Nej'}\n"
            f"• Auto scan: {'✅ Tændt' if auto_scan_enabled else '❌ Slukket'}\n"
            f"• Scanner kører: {'✅ Ja' if scanner_task and not scanner_task.done() else '❌ Nej'}\n"
            f"• Scan hvert 30–60 sekund (tilfældigt)\n"
            f"• Tidligere sete annoncer: {len(seen_urls)}\n"
            f"• Nuværende mappe: `{terminal_cwd}`"
        )
        await interaction.response.send_message(msg, ephemeral=True)


# ══════════════════════════════════════════════════════════════════════════════
# Terminal-hjælpere (cwd kun i hukommelse, nulstilles ved genstart)
# ══════════════════════════════════════════════════════════════════════════════


async def kør_kommando(kommando: str) -> str:
    """Kør en shell-kommando og returnér output som tekst (uden markdown)."""
    global terminal_cwd

    kommando = kommando.strip()
    if not kommando:
        return "(ingen kommando)"

    # Håndter cd internt så mappe huskes på tværs af beskeder
    dele = shlex.split(kommando)
    if dele and dele[0].lower() == "cd":
        ny_mappe = dele[1] if len(dele) > 1 else str(Path.home())
        target = os.path.join(terminal_cwd, ny_mappe) if not os.path.isabs(ny_mappe) else ny_mappe
        try:
            os.chdir(target)
            terminal_cwd = os.getcwd()
            return f"📁 Mappe skiftet til: {terminal_cwd}"
        except Exception as e:
            return f"❌ Kunne ikke skifte mappe: {e}"

    # Afslutningskommandoer
    if dele and dele[0].lower() in ("exit", "quit"):
        return "👋 Terminal-session afsluttet (genstart bot for ny session)."

    try:
        proc = await asyncio.create_subprocess_shell(
            kommando,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=terminal_cwd,
            shell=True,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)

        output = ""
        if stdout:
            output += stdout.decode("utf-8", errors="replace")
        if stderr:
            output += "\nSTDERR:\n" + stderr.decode("utf-8", errors="replace")

        # Opdater cwd i tilfælde af at kommandoen ændrede den
        ny_cwd = os.getcwd()
        if ny_cwd != terminal_cwd:
            terminal_cwd = ny_cwd

        if not output.strip():
            return f"✅ Kørsel afsluttet (exit code {proc.returncode}), ingen output."

        return f"Exit code: {proc.returncode}\n{output}"

    except asyncio.TimeoutError:
        return "⏱️ Kommando tog for lang tid (>60 sekunder) og blev afbrudt."
    except Exception as e:
        return f"❌ Fejl under kørsel: {e}"


def split_tekst(tekst: str, max_længde: int = 1850) -> list[str]:
    """Del tekst i Discord-venlige bids uden at splitte midt i et ord."""
    if len(tekst) <= max_længde:
        return [tekst]
    bids = []
    while len(tekst) > max_længde:
        split_pos = tekst.rfind("\n", 0, max_længde)
        if split_pos == -1:
            split_pos = max_længde
        bids.append(tekst[:split_pos])
        tekst = tekst[split_pos:].lstrip("\n")
    if tekst:
        bids.append(tekst)
    return bids


# ══════════════════════════════════════════════════════════════════════════════
# Discord-embeds til iPhones
# ══════════════════════════════════════════════════════════════════════════════


def lav_embed(item: dict) -> discord.Embed:
    """Byg et pænt Discord-embed fra et scraper-resultat."""
    v = item["vurdering"]
    farve = FARVER.get(v.get("farve", "standard"), FARVER["standard"])

    emb = discord.Embed(
        title=item["title"],
        url=item["url"],
        color=farve,
        timestamp=datetime.utcnow(),
    )

    emb.add_field(name="Platform", value=item.get("platform", "Ukendt"), inline=True)
    emb.add_field(name="Pris", value=item.get("pris", "?"), inline=True)
    emb.add_field(name="Model", value=item.get("model") or "Ukendt", inline=True)

    if v.get("basispris") is not None:
        emb.add_field(name="Est. gensalgspris", value=f"{v['basispris']:,} kr", inline=True)
    if v.get("fortjeneste") is not None:
        emb.add_field(name="Est. fortjeneste", value=f"{v['fortjeneste']:,} kr", inline=True)
    if v.get("roi") is not None:
        emb.add_field(name="ROI", value=f"{v['roi']}%", inline=True)

    emb.add_field(name="Vurdering", value=v.get("vurdering", ""), inline=False)
    emb.add_field(name="Anbefaling", value=v.get("anbefaling", ""), inline=False)

    if item.get("billede"):
        emb.set_image(url=item["billede"])

    emb.set_footer(
        text=f"{item.get('platform', '')} • iPhone Flip Bot • "
        f"{datetime.now().strftime('%d/%m %H:%M')}"
    )
    return emb


# ══════════════════════════════════════════════════════════════════════════════
# Scraper-hjælpere
# ══════════════════════════════════════════════════════════════════════════════


def uniq(items: list[dict]) -> list[dict]:
    """Fjern duplikater på URL (behold første forekomst)."""
    out: list[dict] = []
    seen: set[str] = set()
    for it in items:
        url = it.get("url", "")
        if url and url not in seen:
            seen.add(url)
            out.append(it)
    return out


def er_insane_pull(item: dict) -> bool:
    """Returner True hvis botten er HELT sikker på at det er et SINDSYGT pull (1500 kr+ profit)."""
    v = item.get("vurdering", {})
    fortjeneste = v.get("fortjeneste")
    return fortjeneste is not None and fortjeneste >= INSANE_PROFIT_TERSKEL


def er_bedste_bud(item: dict) -> bool:
    """Returner True hvis fortjenesten er høj nok til Bedste Bud-kanalen (1000 kr+)."""
    v = item.get("vurdering", {})
    fortjeneste = v.get("fortjeneste")
    return fortjeneste is not None and fortjeneste >= BEDSTE_PROFIT_TERSKEL


def har_min_profit(item: dict) -> bool:
    """Returner True hvis fortjenesten er 300 kr eller mere (ingen minus-profit eller lave bud)."""
    v = item.get("vurdering", {})
    fortjeneste = v.get("fortjeneste")
    return fortjeneste is not None and fortjeneste >= MIN_PROFIT_FILTER


async def kør_scan() -> None:
    """Kør én fuld scan af Vinted + DBA og send nye embeds til Discord."""
    if not bot_active:
        log.info("Scan afbrudt – bot er slukket")
        return
    log.info("Starter ny scan af Vinted + DBA")
    session = opret_vinted_session()

    # ── Vinted ──
    v_almindelige: list[dict] = []
    v_ødelagte: list[dict] = []
    v_domain = None
    v_api = None

    for domain in ["https://www.vinted.dk", "https://www.vinted.com"]:
        try:
            r = session.get(domain + "/", impersonate="chrome120", timeout=30)
            if r.status_code == 200:
                v_domain = domain
                v_api = domain.replace("www.", "api.")
                break
        except Exception as e:
            log.warning(f"Vinted-forbindelse fejlede for {domain}: {e}")

    if v_domain and v_api:
        try:
            v_almindelige, v_ødelagte = scrape_vinted(
                session, v_domain, v_api, BATCH_SIZE=20
            )
        except Exception as e:
            log.error(f"Vinted scrape fejl: {e}")

    # ── DBA ──
    dba_almindelige: list[dict] = []
    dba_ødelagte: list[dict] = []
    try:
        dba_almindelige, dba_ødelagte = scrape_dba(session, BATCH_SIZE=20)
    except Exception as e:
        log.error(f"DBA scrape fejl: {e}")

    # ── Saml + deduplicér på tværs af platforme ──
    alle_almindelige = uniq(v_almindelige + dba_almindelige)
    alle_ødelagte = uniq(v_ødelagte + dba_ødelagte)

    alle_almindelige.sort(key=lambda x: x["vurdering"]["roi"] or 0, reverse=True)
    alle_ødelagte.sort(key=lambda x: x["vurdering"]["roi"] or 0, reverse=True)

    # ── Filtrér bort annoncer med minus profit eller under 300 kr profit ──
    alle_almindelige = [it for it in alle_almindelige if har_min_profit(it)]
    alle_ødelagte = [it for it in alle_ødelagte if har_min_profit(it)]

    vinted_channel = bot.get_channel(VINTED_CHANNEL_ID)
    dba_channel = bot.get_channel(DBA_CHANNEL_ID)
    ødelagte_channel = bot.get_channel(ØDELAGTE_CHANNEL_ID)
    bedste_channel = bot.get_channel(BEDSTE_BUD_CHANNEL_ID) if BEDSTE_BUD_CHANNEL_ID else None

    nye_vinted = nye_dba = nye_ødelagte = nye_bedste = 0

    # ── Send ALLE annoncer med 1000 kr+ profit til Bedste Bud-kanalen (isteden for platform-kanalerne) ──
    if bedste_channel:
        for it in alle_almindelige:
            if not er_bedste_bud(it):
                continue
            if not er_ny(it.get("url", "")):
                continue
            emb = lav_embed(it)
            content = "@everyone" if er_insane_pull(it) else None
            try:
                await bedste_channel.send(content=content, embed=emb)
                nye_bedste += 1
                if content:
                    log.info(
                        f"🚨 SINDSYGT PULL sendt med @everyone: {it.get('title')} "
                        f"(profit {it['vurdering']['fortjeneste']} kr)"
                    )
            except Exception as e:
                log.error(f"Kunne ikke sende bedste bud embed: {e}")

    # ── Resten til platform-kanalerne (de bedste bud springes over, de er allerede sendt) ──
    for it in alle_almindelige:
        if not er_ny(it.get("url", "")):
            continue
        emb = lav_embed(it)
        try:
            if it["platform"] == "Vinted" and vinted_channel:
                await vinted_channel.send(embed=emb)
                nye_vinted += 1
            elif it["platform"] == "DBA" and dba_channel:
                await dba_channel.send(embed=emb)
                nye_dba += 1
        except Exception as e:
            log.error(f"Kunne ikke sende embed: {e}")

    for it in alle_ødelagte:
        if not er_ny(it.get("url", "")):
            continue
        emb = lav_embed(it)
        try:
            if ødelagte_channel:
                await ødelagte_channel.send(embed=emb)
                nye_ødelagte += 1
        except Exception as e:
            log.error(f"Kunne ikke sende ødelagt embed: {e}")

    save_seen_urls()
    log.info(
        f"Scan færdig: {nye_bedste} nye bedste bud, {nye_vinted} nye Vinted, "
        f"{nye_dba} nye DBA, {nye_ødelagte} nye ødelagte"
    )


# ══════════════════════════════════════════════════════════════════════════════
# Discord events
# ══════════════════════════════════════════════════════════════════════════════


@bot.event
async def on_ready() -> None:
    log.info(f"Bot klar som {bot.user} (ID: {bot.user.id})")
    global control_panel_msg_id

    # Registrer det vedvarende kontrol-panel view
    bot.add_view(ControlPanel())

    # Send eller opdater kontrol-panelet i Terminal Channel 1
    kanal = bot.get_channel(TERMINAL_CHANNEL_ID_1)
    if kanal is None:
        try:
            kanal = await bot.fetch_channel(TERMINAL_CHANNEL_ID_1)
            log.info(f"Hentede kanal {TERMINAL_CHANNEL_ID_1} via fetch_channel")
        except Exception as e:
            log.warning(
                f"Kunne ikke finde kanal {TERMINAL_CHANNEL_ID_1} "
                f"(get_channel=None, fetch_channel fejlede: {e})"
            )
            kanal = None

    if kanal:
        try:
            if control_panel_msg_id:
                try:
                    msg = await kanal.fetch_message(control_panel_msg_id)
                    await msg.edit(embed=lav_control_panel_embed(), view=ControlPanel())
                    log.info("Kontrol-panel embed opdateret i Terminal Channel 1")
                except discord.NotFound:
                    msg = await kanal.send(embed=lav_control_panel_embed(), view=ControlPanel())
                    control_panel_msg_id = msg.id
                    save_control_panel_id()
                    log.info("Nyt kontrol-panel embed sendt i Terminal Channel 1")
            else:
                msg = await kanal.send(embed=lav_control_panel_embed(), view=ControlPanel())
                control_panel_msg_id = msg.id
                save_control_panel_id()
                log.info("Nyt kontrol-panel embed sendt i Terminal Channel 1")
        except Exception as e:
            log.warning(f"Kunne ikke sende kontrol-panel: {e}")
    else:
        log.warning("Kontrol-panel IKKE sendt – kanal ikke tilgængelig")

    global scanner_task
    if scanner_task is None or scanner_task.done():
        scanner_task = asyncio.create_task(scanner())
    log.info("Scanner startet – interval varierer mellem 30 og 60 sekunder")


async def scanner() -> None:
    """Kører scanner i et loop med tilfældigt interval mellem 30 og 60 sekunder."""
    await bot.wait_until_ready()
    log.info("Scanner loop startet – interval varierer mellem 30 og 60 sekunder")
    while True:
        if bot_active and auto_scan_enabled:
            try:
                await kør_scan()
            except Exception as e:
                log.error(f"Fejl under scan: {e}")
        sleep_seconds = int(random.triangular(30, 60, 30))  # læner mod 30–40 sekunder
        log.info(f"Næste scan om {sleep_seconds} sekunder")
        await asyncio.sleep(sleep_seconds)


@bot.event
async def on_message(message: discord.Message) -> None:
    # Ignorer egne beskeder
    if message.author == bot.user:
        return

    TERMINAL_Kanaler = {TERMINAL_CHANNEL_ID_1, TERMINAL_CHANNEL_ID_2}

    # Terminal-kanaler: kør kommandoer og returnér output som code-blocks
    if message.channel.id in TERMINAL_Kanaler:
        if message.author.id != BOT_OWNER_ID:
            await message.channel.send("🔒 Kun bot-ejer må bruge denne terminal-kanal.")
            return

        kommando = message.content.strip()
        if not kommando:
            return

        # Vis "skriver..." mens vi kører
        async with message.channel.typing():
            resultat = await kør_kommando(kommando)

        prompt = f"{terminal_cwd}> {kommando}\n"
        fuld_output = prompt + resultat

        for bid in split_tekst(fuld_output):
            try:
                await message.channel.send(f"```\n{bid}\n```")
            except Exception as e:
                log.error(f"Kunne ikke sende terminal-output: {e}")
        return  # ikke videre til normale kommandoer

    await bot.process_commands(message)


# ══════════════════════════════════════════════════════════════════════════════
# Discord-kommandoer (!ip <kommando>)
# ══════════════════════════════════════════════════════════════════════════════


@bot.command(name="scan")
async def cmd_scan(ctx: commands.Context) -> None:
    """Tving en manuel scan nu."""
    await ctx.send("🔄 Starter manuel scan af Vinted + DBA...")
    try:
        await kør_scan()
        await ctx.send("✅ Scan færdig – nye opslag er sendt (hvis nogen).")
    except Exception as e:
        await ctx.send(f"❌ Scan fejlede: {e}")


@bot.command(name="status")
async def cmd_status(ctx: commands.Context) -> None:
    """Vis bot-status og konfiguration."""
    await ctx.send(
        "**📱 iPhone Flip Bot**\n"
        f"• Vinted-kanal: <#{VINTED_CHANNEL_ID}>\n"
        f"• DBA-kanal: <#{DBA_CHANNEL_ID}>\n"
        f"• Ødelagte-kanal: <#{ØDELAGTE_CHANNEL_ID}>\n"
        f"• Terminal-kanal 1: <#{TERMINAL_CHANNEL_ID_1}>\n"
        f"• Terminal-kanal 2: <#{TERMINAL_CHANNEL_ID_2}>\n"
        f"• Scan hvert 30–60 sekund (tilfældigt)\n"
        f"• Nuværende mappe: `{terminal_cwd}`\n"
        f"• Tidligere sete annoncer gemt: {len(seen_urls)}"
    )


@bot.command(name="reset")
@commands.is_owner()
async def cmd_reset(ctx: commands.Context) -> None:
    """Nulstil huskede annoncer (alle sendes igen ved næste scan)."""
    global seen_urls
    seen_urls = set()
    save_seen_urls()
    await ctx.send("♻️ Nulstillede – alle annoncer vil blive sendt igen ved næste scan.")


@bot.command(name="cwd")
async def cmd_cwd(ctx: commands.Context) -> None:
    """Vis nuværende terminal-mappe."""
    await ctx.send(f"📁 Nuværende mappe: `{terminal_cwd}`")


if __name__ == "__main__":
    load_seen_urls()
    bot.run(DISCORD_TOKEN)
