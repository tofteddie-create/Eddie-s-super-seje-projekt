"""
Vinted + DBA scraper - søger efter billige iPhones og vurderer flip-potentiale.

Bruger curl_cffi som kan imitere en rigtig browser (TLS fingerprinting),
så Vinted ikke opdager at det er et script.

Sådan gør du:
  1. Åbn vinted.dk i din browser
  2. Tryk F12 → Application → Cookies → https://www.vinted.dk
  3. Kopier værdien af 'access_token_web'
  4. Indsæt den i ACCESS_TOKEN_WEB øverst i filen

Kør først:
    pip install curl_cffi
"""

from curl_cffi import requests
import re, json

# ═════════════════════════════════════════════════════════════════════════════
# INDSÆT DIN access_token_web COOKIE HER
# ══════════════════════════════════════════════════════════════════════════════
ACCESS_TOKEN_WEB = "eyJhbGciOiJQUzI1NiIsImtpZCI6IkU1N1lkcnVIcGxBanUyY05vMURvckgzajI3QnU1LXNfT1A1UHdQaWhuNU0ifQ.eyJhcHBfaWQiOjQsImF1ZCI6ImZyLmNvcmUuYXBpLnZpbnRlZC5jb20iLCJjbGllbnRfaWQiOiJ3ZWIiLCJleHAiOjE3OTg2NDc1NjcsImlhdCI6MTc5ODU2MTE2NiwiaXNzIjoidmludGVkLWlhbS1vYXV0aCIsInB1cnBvc2UiOiJhY2Nlc3MiLCJzY29wZSI6InB1YmxpYyIsInNpZCI6IjdhYTM0NjMxLTE3OTg1NjExNjYifQ.VyImU_K4fqhRS145uR8Xw6NXAReMkK1_-c3A3BKP4RwaIXpLbbz26wSqENLjvobv5Zdymw4Tl6CozdwC0YaCDqAyJ4gCVnUAV57WW2uaPqK-UfpRMNicupU1J5-Gz735fyDqtuzjp87pOtkD9icBJzYoLvM80Bs3mjw6eJG2GZYdGrrPQVPK0hYJzhTMRq-84Ef4EvabSHZ1oK-kU8M0ZwNjtyBZTPuTEOw0wIyEvCk4_H2-CNISIFSctnabDTOE1cO38gzzzrfkIB_Wn_tTrcTfu6Kab71RGSMUdNjI2hR-siXsiEJp22ojzhrrEY2ui7OJOUL2eluUyZGWlQZJ5w"
# ═══════════════════════════════════════════════════════════════════════════════

# ═════════════════════════════════════════════════════════════════════════════
# BASISPRISER – ca. hvad iPhonen kan sælges for brugt på det danske marked (DKK)
# Juster efter dit eget marked (DBA, Facebook Marketplace, osv.)
# ═════════════════════════════════════════════════════════════════════════════
BASISPRISER = {
    # iPhone 17-serie (fra dine Vinted-priser)
    "iphone 17 pro max": 5500,
    # iPhone 16-serie (fra dine Vinted-priser)
    "iphone 16 pro max": 5800,
    "iphone 16 pro": 2800,
    "iphone 16 plus": 4500,
    "iphone 16": 3800,
    # iPhone 15-serie (fra dine Vinted-priser)
    "iphone 15 pro max": 4500,
    "iphone 15 pro": 3200,
    "iphone 15 plus": 3500,
    "iphone 15": 2700,
    # iPhone 14-serie (fra dine Vinted-priser)
    "iphone 14 pro max": 2800,
    "iphone 14 pro": 1900,
    "iphone 14 plus": 1500,
    "iphone 14": 1500,
    # iPhone 13-serie (fra dine Vinted-priser)
    "iphone 13 pro max": 2500,
    "iphone 13 pro": 1500,
    "iphone 13": 1200,
    "iphone 13 mini": 1100,
    # iPhone 12-serie (fra dine Vinted-priser)
    "iphone 12 pro max": 2000,
    "iphone 12 pro": 1800,
    "iphone 12": 1000,
    "iphone 12 mini": 900,
    # iPhone 11-serie (fra dine Vinted-priser)
    "iphone 11 pro max": 1200,
    "iphone 11 pro": 1000,
    "iphone 11": 600,
    # iPhone X-serie
    "iphone xr": 500,
    "iphone xs max": 600,
    "iphone xs": 500,
    "iphone x": 400,
    # iPhone SE
    "iphone se 3": 700,
    "iphone se 2022": 700,
    "iphone se 2": 400,
    "iphone se 2020": 400,
    "iphone se": 300,
    # Ældre (fra dine Vinted-priser for iPhone 7)
    "iphone 8 plus": 400,
    "iphone 8": 300,
    "iphone 7 plus": 250,
    "iphone 7": 150,
    "iphone 6s plus": 200,
    "iphone 6s": 150,
    "iphone 6 plus": 150,
    "iphone 6": 100,
}

MODEL_NØGLE = [
    "iphone 16 pro max", "iphone 16 pro", "iphone 16 plus", "iphone 16",
    "iphone 15 pro max", "iphone 15 pro", "iphone 15 plus", "iphone 15",
    "iphone 14 pro max", "iphone 14 pro", "iphone 14 plus", "iphone 14",
    "iphone 13 pro max", "iphone 13 pro", "iphone 13 mini", "iphone 13",
    "iphone 12 pro max", "iphone 12 pro", "iphone 12 mini", "iphone 12",
    "iphone 11 pro max", "iphone 11 pro", "iphone 11",
    "iphone xr", "iphone xs max", "iphone xs", "iphone x",
    "iphone se 3", "iphone se 2022", "iphone se 2", "iphone se 2020", "iphone se",
    "iphone 8 plus", "iphone 8",
    "iphone 7 plus", "iphone 7",
    "iphone 6s plus", "iphone 6s",
    "iphone 6 plus", "iphone 6",
]

# ═════════════════════════════════════════════════════════════════════════════
# TILBEHØR – ord der betyder at det IKKE er en telefon (cases, covers, osv.)
# ═════════════════════════════════════════════════════════════════════════════
TILBEHØR_STARTER = [
    "etui", "cover", "case", "pocket", "sleeve", "pouch", "fodral", "skal",
    "bag", "taske", "skærmbeskyttelse", "panzerglas", "skærm", "oplader",
    "kabel", "adapter", "headset", "højtaler", "powerbank", "tilbehør",
    "reservedel", "reparation", "batteri", "ladekabel", "løs skærm",
    "display", "glas", "bagcover", "ramme", "knap", "mikrofon", "simkort",
    "holder", "stativ", "selfie", "objektiv", "filtr", "rem", "armbånd",
    "urrem", "watch band", "airpods", "opbevaring", "læder", "silicone",
    "flip cover", "book cover", "pung cover", "clips",
]

TILBEHØR_ORD = [
    # Dansk/engelsk
    "etui", "cover", "case", "pocket", "sleeve", "pouch", "fodral", "skal",
    "bag", "taske", "skærmbeskyttelse", "panzerglas", "oplader", "lader",
    "kabel", "adapter", "headset", "højtaler", "powerbank", "tilbehør",
    "reservedel", "reparation", "batteri", "ladekabel", "løs skærm",
    "display", "glas", "bagcover", "ramme", "knap", "mikrofon", "simkort",
    "holder", "stativ", "selfie", "objektiv", "filtr", "rem", "armbånd",
    "urrem", "watch band", "airpods", "opbevaring", "læder", "silicone",
    "flip cover", "book cover", "pung cover", "clips", "tilbehør til",
    "reservedele", "original emballage", "kasse", "manual",
    # Polsk (almindeligt på Vinted.dk)
    "pokrowiec", "kabura", "folia", "szkło", "szkła", "ładowarka", "kabel",
    "etyui", "narożniki", "pasek",
]

# Flipperskriterier (ingen fast prisgrænse – AI vurderer selv)
MIN_PROFIT = 250     # minimum DKK i fortjeneste
MIN_ROI = 25         # minimum % i avkastning
MAX_VIS = 30         # maks antal resultater vist per sektion
MIN_PRIS = 200       # minimum købspris (under 200 kr er sandsynligvis tilbehør eller scam)


def formater_pris(price) -> str:
    if isinstance(price, dict):
        amount = price.get("amount", "?")
        currency = price.get("currency_code", "kr")
        return f"{amount} {currency}"
    return str(price)


def pris_tal(price) -> float:
    if isinstance(price, dict):
        try:
            return float(price.get("amount", 0))
        except (ValueError, TypeError):
            return 0.0
    try:
        return float(price)
    except (ValueError, TypeError):
        return 0.0


def er_tilbehør(title: str) -> bool:
    """Returner True hvis titlen tydeligt angiver tilbehør (ikke en telefon)."""
    t = title.lower().strip()

    # Frasorter titler der STARTER med tilbehør-ord
    first_words = " ".join(t.split()[:5])
    for t_ in TILBEHØR_STARTER:
        if first_words == t_ or first_words.startswith(t_ + " ") or f" {t_} " in f" {first_words} ":
            return True

    # Frasorter titler der indeholder tydeligt tilbehør-ord
    # (f.eks. "iPhone 13 covers", "cover til iPhone", "pokrowiec na iPhone 12")
    for t_ in TILBEHØR_ORD:
        if t_ in t:
            return True

    return False


def er_ødelagt(title: str) -> bool:
    """Returner True hvis telefonen er ødelægget/til reservedele."""
    t = title.lower()
    ødelagt_ord = [
        "ødelagt", "defekt", "skærm knust", "knust skærm", "glas knust",
        "tændes ikke", "virker ikke", "display ødelagt", "skærm ødelagt",
        "bagside knust", "bøjet", "skade", "vandskade", "væske",
        "til reservedele", "reservedele", "mobilen virker ikke",
        "skærm sprængt", "sprængt", "revnet", "cracked", "broken",
        "ikke testet", "som reservedele", "til dele", "skærmskade",
        "telefonen er ødelagt", "iphone er defekt", "iphone defekt",
    ]
    return any(ord_ in t for ord_ in ødelagt_ord)


def find_model(title: str) -> str | None:
    t = title.lower()
    for nøgle in MODEL_NØGLE:
        if nøgle in t:
            return nøgle
    return None


def basispris_for_model(model: str) -> int | None:
    return BASISPRISER.get(model)


def vurder_flip(købspris: float, model: str | None, ødelagt: bool = False) -> dict:
    """Vurder om det er værd at købe og flippe."""
    if model is None:
        return {
            "vurdering": "❓ UKENDT MODEL",
            "basispris": None,
            "fortjeneste": None,
            "roi": None,
            "anbefaling": "Kan ikke vurdere – ukendt model",
            "farve": "hvid",
        }

    basis = basispris_for_model(model)
    if basis is None:
        return {
            "vurdering": "❓ UKENDT BASISPRIS",
            "basispris": None,
            "fortjeneste": None,
            "roi": None,
            "anbefaling": "Ingen basispris registreret for denne model",
            "farve": "hvid",
        }

    if ødelagt:
        rep_værdi = int(basis * 0.25)
        fortjeneste = rep_værdi - købspris
        roi = (fortjeneste / købspris * 100) if købspris > 0 else 0

        if fortjeneste >= MIN_PROFIT and roi >= MIN_ROI:
            if roi >= 100:
                return {
                    "vurdering": "🔧 OK TIL REPARATION",
                    "basispris": basis,
                    "fortjeneste": round(fortjeneste, 2),
                    "roi": round(roi, 1),
                    "anbefaling": "Reparér eller sælg som reservedele – god profit",
                    "farve": "grøn",
                }
            else:
                return {
                    "vurdering": "⚠️ OVERVEJ",
                    "basispris": basis,
                    "fortjeneste": round(fortjeneste, 2),
                    "roi": round(roi, 1),
                    "anbefaling": "Kun hvis reparation er billig",
                    "farve": "gul",
                }
        else:
            return {
                "vurdering": "❌ IKKE VÆRD AT",
                "basispris": basis,
                "fortjeneste": round(fortjeneste, 2),
                "roi": round(roi, 1),
                "anbefaling": "For dyr eller for meget arbejde",
                "farve": "rød",
            }

    fortjeneste = basis - købspris
    roi = (fortjeneste / købspris * 100) if købspris > 0 else 0

    if fortjeneste >= MIN_PROFIT and roi >= MIN_ROI:
        if roi >= 100:
            return {
                "vurdering": "🔥 MEGET BILLIG",
                "basispris": basis,
                "fortjeneste": round(fortjeneste, 2),
                "roi": round(roi, 1),
                "anbefaling": "KØB NU – høj fortjeneste",
                "farve": "grøn",
            }
        elif roi >= 50:
            return {
                "vurdering": "✅ BILLIG",
                "basispris": basis,
                "fortjeneste": round(fortjeneste, 2),
                "roi": round(roi, 1),
                "anbefaling": "God køb – værd at flippe",
                "farve": "grøn",
            }
        else:
            return {
                "vurdering": "⚠️ OK",
                "basispris": basis,
                "fortjeneste": round(fortjeneste, 2),
                "roi": round(roi, 1),
                "anbefaling": "Overvej – lav fortjeneste",
                "farve": "gul",
            }
    else:
        return {
            "vurdering": "❌ DYR",
            "basispris": basis,
            "fortjeneste": round(fortjeneste, 2),
            "roi": round(roi, 1),
            "anbefaling": "Spring over – ikke nok fortjeneste",
            "farve": "rød",
        }


def hent_billede(it: dict) -> str:
    for key in ("photo", "photos", "image", "images", "thumbnail", "picture"):
        if key in it:
            val = it[key]
            if isinstance(val, str):
                return val
            if isinstance(val, list) and len(val) > 0:
                first = val[0]
                if isinstance(first, str):
                    return first
                if isinstance(first, dict):
                    return first.get("url", first.get("src", ""))
            if isinstance(val, dict):
                return val.get("url", val.get("src", ""))
    return ""


def fuldt_link(url: str, baseurl: str) -> str:
    if not url:
        return ""
    if url.startswith("http"):
        return url
    if url.startswith("/"):
        return baseurl + url
    return baseurl + "/" + url


def scrape_vinted(session, domain, api_domain, BATCH_SIZE=20, max_sider=5):
    """Scraper Vinted og returnerer (almindelige, ødelagte) lister."""
    almindelige = []
    ødelagte = []

    page = 1
    while page <= max_sider:
        try:
            r = session.get(
                api_domain + "/svc-catalogue/items",
                params={
                    "search_text": "iphone",
                    "per_page": BATCH_SIZE,
                    "page": page,
                    "order": "newest_first",
                },
                impersonate="chrome120",
                timeout=30,
            )

            if r.status_code != 200:
                if r.status_code == 403:
                    print(f"\n[VINTED] Cookien kan være udløbet (403).")
                break

            data = r.json()
            items = data.get("items", [])

            if not items:
                break

            for it in items:
                title = it.get("title", "Uden titel")
                pris = pris_tal(it.get("price", 0))
                url = it.get("url", "")
                if url and not url.startswith("http"):
                    url = domain + url
                billede = hent_billede(it)

                if er_tilbehør(title):
                    continue
                if not find_model(title):
                    continue
                if pris < MIN_PRIS:
                    continue

                model = find_model(title)
                er_dødelig = er_ødelagt(title)
                vurdering = vurder_flip(pris, model, ødelagt=er_dødelig)

                item_data = {
                    "title": title,
                    "pris": formater_pris(it.get("price", "?")),
                    "pris_tal": pris,
                    "url": url,
                    "billede": billede,
                    "model": model,
                    "vurdering": vurdering,
                    "ødelagt": er_dødelig,
                    "platform": "Vinted",
                }

                if er_dødelig:
                    ødelagte.append(item_data)
                else:
                    almindelige.append(item_data)

            page += 1
        except Exception as e:
            print(f"\n[VINTED] Fejl: {e}")
            break

    return almindelige, ødelagte


def scrape_dba(session, BATCH_SIZE=20, max_sider=5):
    """Scraper DBA.dk efter iPhones med samme krav."""
    almindelige = []
    ødelagte = []

    dba_url = "https://www.dba.dk/recommerce/forsale/search"

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "da-DK,da;q=0.9,en;q=0.8",
        "Referer": "https://www.dba.dk/",
    }

    for page in range(1, max_sider + 1):
        try:
            # DBA bruger side-baseret paginering via query-parametre
            r = session.get(
                dba_url,
                params={
                    "q": "iphone",
                    "side": page,
                },
                headers=headers,
                impersonate="chrome120",
                timeout=30,
            )

            if r.status_code != 200:
                print(f"\n[DBA] Status {r.status_code}")
                break

            html = r.text

            # Parse JSON-LD struktureret data fra DBA's side
            pattern = re.compile(
                r'<script type="application/ld\+json" id="seoStructuredData">(.*?)</script>',
                re.DOTALL,
            )
            match = pattern.search(html)

            if not match:
                print(f"\n[DBA] Ingen JSON-LD data fundet på side {page}")
                break

            data = json.loads(match.group(1))
            items = data.get("mainEntity", {}).get("itemListElement", [])

            if not items:
                print(f"\n[DBA] Ingen annoncer fundet på side {page}")
                break

            print(f"\n[DBA] Side {page} — {len(items)} annoncer hentet")

            for list_item in items:
                product = list_item.get("item", {})
                titel = product.get("name", "Uden titel")
                pris_str = product.get("offers", {}).get("price", "0")
                url = product.get("url", "")
                billede = product.get("image", "")

                try:
                    pris = float(pris_str)
                except (ValueError, TypeError):
                    pris = 0

                if not titel or "iphone" not in titel.lower():
                    continue

                if er_tilbehør(titel):
                    continue
                if not find_model(titel):
                    continue
                if pris < MIN_PRIS:
                    continue

                model = find_model(titel)
                er_dødelig = er_ødelagt(titel)
                vurdering = vurder_flip(pris, model, ødelagt=er_dødelig)

                item_data = {
                    "title": titel,
                    "pris": f"{pris:,.0f} kr" if pris > 0 else "?",
                    "pris_tal": pris,
                    "url": url,
                    "billede": billede if isinstance(billede, str) else "",
                    "model": model,
                    "vurdering": vurdering,
                    "ødelagt": er_dødelig,
                    "platform": "DBA",
                }

                if er_dødelig:
                    ødelagte.append(item_data)
                else:
                    almindelige.append(item_data)

        except Exception as e:
            print(f"\n[DBA] Fejl på side {page}: {e}")
            break

    return almindelige, ødelagte


def print_sektion(titel: str, items: list):
    if not items:
        return

    print(f"\n{'='*95}")
    print(f"  {titel} (viser op til {MAX_VIS} af {len(items)})")
    print(f"{'='*95}\n")

    for it in items[:MAX_VIS]:
        v = it["vurdering"]
        model_txt = it["model"] if it["model"] else "ukendt"
        basis_txt = f"{v['basispris']} kr" if v["basispris"] is not None else "–"
        profit_txt = f"{v['fortjeneste']} kr" if v["fortjeneste"] is not None else "–"
        roi_txt = f"{v['roi']}%" if v["roi"] is not None else "–"
        platform = it.get("platform", "Ukendt")

        print(f"[{platform}]")
        print(f"  {v['vurdering']}")
        print(f"  {it['title']}")
        print(f"  Model: {model_txt}")
        print(f"  Pris: {it['pris']} | Gensalgspris (est.): {basis_txt}")
        print(f"  Estimert fortjeneste: {profit_txt} | ROI: {roi_txt}")
        print(f"  {v['anbefaling']}")
        print(f"  Link: {it['url']}")
        if it["billede"]:
            print(f"  Billede: {it['billede']}")
        print("-" * 95)


def main():
    if not ACCESS_TOKEN_WEB or "eyJ" not in ACCESS_TOKEN_WEB:
        print("=" * 70)
        print("MANGLENDE COOKIE")
        print("=" * 70)
        print()
        print("Indsæt din access_token_web cookie i ACCESS_TOKEN_WEB øverst i filen.")
        print()
        print("Sådan gør du:")
        print("  1. Åbn vinted.dk i din browser")
        print("  2. Tryk F12 → Application → Cookies → https://www.vinted.dk")
        print("  3. Kopier værdien af 'access_token_web'")
        print("  4. Indsæt den i ACCESS_TOKEN_WEB = \"...\" øverst i filen")
        print()
        return

    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "da-DK,da;q=0.9,en;q=0.8",
        "Referer": "https://www.vinted.dk/",
        "Origin": "https://www.vinted.dk",
    })
    session.cookies.set("access_token_web", ACCESS_TOKEN_WEB, domain="www.vinted.dk")

    print("=" * 95)
    print("  IPHONE SCRAPER – Vinted + DBA")
    print("=" * 95)
    print(f"\nIngen fast maks pris – AI vurderer automatisk om der er nok profit.")
    print(f"Min pris: {MIN_PRIS} kr (under er sandsynligvis tilbehør eller scam)")
    print(f"Flipperskriterier: min {MIN_PROFIT} kr fortjeneste og min {MIN_ROI}% ROI\n")

    # ── VINTED ──
    print("\n>>> SØGER PÅ VINTED.DK ...\n")
    vinted_ok = False
    v_domain = None
    v_api = None

    for domain in ["https://www.vinted.dk", "https://www.vinted.com"]:
        try:
            r = session.get(domain + "/", impersonate="chrome120", timeout=30)
            if r.status_code == 200:
                v_domain = domain
                v_api = domain.replace("www.", "api.")
                vinted_ok = True
                print(f"[VINTED] Forbundet til {domain}\n")
                break
        except Exception as e:
            print(f"[VINTED] Kunne ikke forbinde til {domain}: {e}\n")

    if vinted_ok:
        v_almindelige, v_ødelagte = scrape_vinted(session, v_domain, v_api, BATCH_SIZE=20)
    else:
        v_almindelige, v_ødelagte = [], []

    # ── DBA ──
    print("\n>>> SØGER PÅ DBA.DK ...\n")
    try:
        dba_almindelige, dba_ødelagte = scrape_dba(session, BATCH_SIZE=20)
    except Exception as e:
        print(f"\n[DBA] Fejl: {e}")
        dba_almindelige, dba_ødelagte = [], []

    # ── SAMLE OG DUPLIKAT-FJERN (på URL) ──
    alle_almindelige = v_almindelige + dba_almindelige
    alle_ødelagte = v_ødelagte + dba_ødelagte

    seen_urls = set()
    unikke_almindelige = []
    for it in alle_almindelige:
        if it["url"] not in seen_urls:
            seen_urls.add(it["url"])
            unikke_almindelige.append(it)
    alle_almindelige = unikke_almindelige

    seen_urls_ø = set()
    unikke_ødelagte = []
    for it in alle_ødelagte:
        if it["url"] not in seen_urls_ø:
            seen_urls_ø.add(it["url"])
            unikke_ødelagte.append(it)
    alle_ødelagte = unikke_ødelagte

    alle_almindelige.sort(key=lambda x: x["vurdering"]["roi"] or 0, reverse=True)
    alle_ødelagte.sort(key=lambda x: x["vurdering"]["roi"] or 0, reverse=True)

    # ── SEKTION 1: Almindelige iPhones ──
    print_sektion(
        "SEKTION 1: ÆGTE IPHONES (IKKE TILBEHØR)",
        alle_almindelige,
    )

    # ── Opsummering ──
    print(f"\n{'='*95}")
    print(f"  OPSUMMERING")
    print(f"{'='*95}")
    print(f"  Almindelige iPhones fundet: {len(alle_almindelige)}")
    print(f"  Ødelagte iPhones fundet: {len(alle_ødelagte)}")
    print(f"  Samlet: {len(alle_almindelige) + len(alle_ødelagte)}")

    # ── SEKTION 3: Ødelagte iPhones ──
    print_sektion(
        "SEKTION 3: ØDELAGTE IPHONES (REPARATION ELLER RESERVEDELE)",
        alle_ødelagte,
    )


if __name__ == "__main__":
    main()