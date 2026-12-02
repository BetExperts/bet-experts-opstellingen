# -*- coding: utf-8 -*-
"""Configuratie voor de opstellingen-agent."""
import os, json, re, html, unicodedata

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")

# --- Webflow ---
WEBFLOW_TOKEN = os.environ.get("WEBFLOW_TOKEN", "").strip()
NIEUWS_COLLECTION = "64ff0fbd5a8f205b05d54656"
WF_API = "https://api.webflow.com/v2"

# Rubriek (categorie) waaronder het artikel valt — de "Opstellingen"-rubriek.
# Leeg laten ("") als je geen rubriek wilt zetten.
RUBRIEK_ID = "6aa1697a759ee6e460792f36"

# --- Bet-Experts API-proxy (Cloudflare Worker) ---
API = "https://www.bet-experts.nl/api"

# Hub-pagina waar alle opstellingen onder vallen (backlink in elk artikel).
HUB_PATH = "/opstellingen"

# Opschonen: opstellingen-artikelen ouder dan zoveel dagen NA de wedstrijd
# worden door cleanup.py verwijderd (mét redirect-lijst naar de hub).
RETENTION_DAYS = 3   # 3 dagen na de wedstrijd opruimen (met 301 via Cloudflare)

# --- Competities die de agent verwerkt ---
# worker_slug   = slug in de Cloudflare Worker (voor /api/fixtures/{slug})
# comp_slug     = slug van de competitiepagina op de site (voor /competities/<slug>)
# naam          = weergavenaam in de tekst
# comp_id = item-id in de Competities-collectie (voor het referentieveld 'competitie',
# waarop je op de hub kunt filteren/sorteren)
# toppers_only : True = alleen wedstrijden met een 'groot team' (top_teams) krijgen een artikel
# Nederlandse clubs + grootste Europese clubs (substring van de API-naam, kleine letters; '=naam' = exact)
EU_TOPS = ["ajax", "psv", "feyenoord", "az alkmaar", "twente", "nec nijmegen", "go ahead eagles", "utrecht",
           "real madrid", "barcelona", "bayern", "liverpool", "manchester city", "arsenal", "chelsea",
           "paris saint germain", "=inter", "juventus", "ac milan", "borussia dortmund"]

LEAGUES = [
    {"worker_slug": "eredivisie",     "comp_slug": "eredivisie",              "naam": "Eredivisie",
     "comp_id": "65de2f987de877fdf6583d10"},
    {"worker_slug": "eerste-divisie", "comp_slug": "keuken-kampioen-divisie", "naam": "Keuken Kampioen Divisie",
     "comp_id": "65de4bc0a8777b9898d6374e"},
    {"worker_slug": "efl-cup",        "comp_slug": "efl-cup",                 "naam": "EFL Cup",
     "comp_id": "66cc403600c5cbae73af3c82", "toppers_only": True,
     "top_teams": ["manchester city", "manchester united", "liverpool", "arsenal", "chelsea",
                   "tottenham", "newcastle", "aston villa", "west ham"]},
    # Nations League: alle wedstrijden (League A t/m D, ~8-10 per speeldag). Landnamen worden
    # via data/landen_nl.json naar het Nederlands vertaald.
    # Europese bekers (15-10-2026): Nederlandse clubs + Europese topclubs
    {"worker_slug": "champions-league", "comp_slug": "champions-league", "naam": "Champions League",
     "comp_id": "65de4adac046f4488dfdebc2", "toppers_only": True, "top_teams": EU_TOPS},
    {"worker_slug": "europa-league", "comp_slug": "europa-league", "naam": "Europa League",
     "comp_id": "65de4be481512ad1b77740b1", "toppers_only": True, "top_teams": EU_TOPS},
    {"worker_slug": "conference-league", "comp_slug": "conference-league", "naam": "Conference League",
     "comp_id": "65de4bf0f348c222f01bed83", "toppers_only": True, "top_teams": EU_TOPS},
    {"worker_slug": "nations-league", "landen": True, "comp_slug": "uefa-nations-league", "naam": "Nations League",
     "comp_id": "66d5a7f7fb9f23ce90376ef4"},
    # Afrika Cup-kwalificatie: alleen Marokko (grote Marokkaanse doelgroep in NL)
    {"worker_slug": "afrika-cup-kwalificatie", "landen": True, "comp_slug": "afrika-cup-of-nations",
     "naam": "Afrika Cup-kwalificatie", "comp_id": "6926ce5a5247b7619744eb7c",
     "toppers_only": True, "top_teams": ["morocco"]},
    # EK onder 21-kwalificatie: alleen Jong Oranje
    {"worker_slug": "u21-ek-kwalificatie", "landen": True, "comp_slug": "ek-onder-21-kwalificatie",
     "naam": "EK onder 21-kwalificatie", "comp_id": "6abaf551b3633bce07b3312c",
     "toppers_only": True, "top_teams": ["netherlands u21"], "geen_ronde": True},
    # La Liga: alleen op verzoek (manual_only), bv. El Clásico: --league la-liga --fixture <id> (24-10-2026)
    {"worker_slug": "la-liga", "comp_slug": "la-liga", "naam": "La Liga",
     "comp_id": "65eafa89159aadee0c5d81d2", "manual_only": True},
    # Oefeninterlands: alleen op verzoek (manual_only), via --league friendlies --fixture <id>
    {"worker_slug": "friendlies", "landen": True, "comp_slug": "int-vriendschappelijke-wedstrijden", "naam": "oefeninterland",
     "comp_id": "65f9b20c402bb844e2ad0bf4", "manual_only": True, "vriendschappelijk": True},
]

# Vaste opstellingspagina per club (oa_club.py) i.p.v. een artikel per wedstrijd (24-10-2026)
# 2-12-2026: de vaste clubpagina's zijn offline (301 naar /opstellingen). Ze haalden over vier weken
# 0 klikken uit 181 impressies, en met de avondronde uit zouden ze alleen maar verouderen onder een
# kop die "vandaag" belooft. Leeg houden, anders zet een handmatige run ze weer live.
CLUBPAGINA_LEAGUES = set()   # was: {"eredivisie", "eerste-divisie"}
# 9-11-2026: vaste pagina voor één ploeg binnen een competitie (API-teamnaam). Oranje: /nieuws/opstelling-oranje-vandaag
# (ZOEKNAAM Nederland -> Oranje). Alleen die ploeg krijgt de vaste pagina; er komt dan geen los wedstrijdartikel.
CLUBPAGINA_TEAMS = {"nations-league": ["Netherlands"], "friendlies": ["Netherlands"]}

def clubpagina_kanten(fx, worker_slug):
    """['home'], ['away'], ['home', 'away'] of [] : welke ploeg(en) van deze wedstrijd een vaste clubpagina krijgen."""
    if worker_slug in CLUBPAGINA_LEAGUES:
        return ["home", "away"]
    namen = {n.lower() for n in CLUBPAGINA_TEAMS.get(worker_slug, [])}
    t = fx.get("teams", {})
    return [k for k in ("home", "away") if ((t.get(k) or {}).get("name") or "").lower() in namen]

def is_topper(fx, cfg):
    """True als de wedstrijd een 'topper' is (of als de competitie geen filter kent)."""
    if not cfg.get("toppers_only"):
        return True
    tops = [t.lower() for t in cfg.get("top_teams", [])]
    t = fx.get("teams", {})
    ploegen = [((t.get(k, {}) or {}).get("name", "") or "").lower() for k in ("home", "away")]
    names = " | ".join(ploegen)
    return any((top[1:] in ploegen) if top.startswith("=") else (top in names) for top in tops)

# --- Data-mappings ---
def _load(fn):
    try:
        return json.load(open(os.path.join(DATA, fn), encoding="utf-8"))
    except Exception:
        return {}

TID_SLUG   = _load("tid_slug.json")            # API team-id -> website club-slug
CLUB_NAME  = _load("club_name_slug_filled.json")  # clubnaam -> slug (gevulde clubs)
LANDEN_NL  = _load("landen_nl.json")           # Engelse API-landnaam -> Nederlandse naam
STADIONS_NL = _load("stadions_nl.json")        # API-stadionnaam -> Nederlandse naam (null = onbetrouwbaar, weglaten)
STEDEN_NL  = _load("steden_nl.json")           # API-plaatsnaam -> Nederlandse naam
_LANDEN_LC = {k.lower(): v for k, v in LANDEN_NL.items()}

def fix_mojibake(s):
    """Repareert namen uit de API: 'LÃ¤hteenmÃ¤ki' -> 'Lähteenmäki' (UTF-8 dat als Latin-1 is gelezen)
    en HTML-entiteiten ('D. O&apos;Shea' -> "D. O'Shea")."""
    if not s or not isinstance(s, str):
        return s
    if "Ã" in s or "Â" in s:
        try:
            s = s.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    if "&" in s:
        s = html.unescape(s)
    return s

def stadion_nl(name):
    """Nederlandse stadionnaam; None als onbekend of als de API-naam onbetrouwbaar is.
    'AFAS Stadion（Alkmaar）' -> 'AFAS Stadion' (breedtetekens genormaliseerd, plaatsnaam tussen haakjes eraf:
    die komt er in de tekst zelf achter)."""
    name = unicodedata.normalize("NFKC", fix_mojibake(name) or "").strip()
    if name in STADIONS_NL:
        return STADIONS_NL[name] or None
    name = re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()
    if not name:
        return None
    if name in STADIONS_NL:
        return STADIONS_NL[name] or None
    return name

def stad_nl(name):
    name = (fix_mojibake(name) or "").strip()
    return STEDEN_NL.get(name, name) or None

def nl_name(name):
    """Vertaal een landenteam-naam naar het Nederlands (clubs blijven ongemoeid).
    Jeugdelftallen: 'Slovenia U21' -> 'Jong Slovenië', 'Netherlands U21' -> 'Jong Oranje'."""
    name = fix_mojibake(name)
    if name and name.endswith(" U21"):
        base = name[:-4]
        if base == "Netherlands":
            return "Jong Oranje"
        return "Jong " + LANDEN_NL.get(base, LANDEN_NL.get(base.replace("-", " & "), base))
    if name in LANDEN_NL:
        return LANDEN_NL[name]
    if name and name.lower() in _LANDEN_LC:            # API levert soms 'andorra' i.p.v. 'Andorra'
        return _LANDEN_LC[name.lower()]
    return name

def club_slug(team_id, name=None):
    """Website-slug voor een club op basis van API team-id (val terug op naam)."""
    s = TID_SLUG.get(str(team_id))
    if s:
        return s
    if name and name in CLUB_NAME:
        return CLUB_NAME[name]
    return None

# Blessure-redenen NL
REASON_NL = {
    "Broken Leg": "beenbreuk", "Leg Injury": "beenblessure", "Knee Injury": "knieblessure",
    "Ankle Injury": "enkelblessure", "Muscle Injury": "spierblessure", "Hamstring": "hamstringblessure",
    "Thigh Injury": "dijblessure", "Groin Injury": "liesblessure", "Calf Injury": "kuitblessure",
    "Hamstring Injury": "hamstringblessure", "Foot Injury": "voetblessure",
    "Back Injury": "rugblessure", "Shoulder Injury": "schouderblessure", "Knock": "lichte blessure",
    "Illness": "ziekte", "Suspended": "geschorst", "Red Card": "geschorst na rode kaart",
    "Yellow Cards": "geschorst na gele kaarten", "Lacking Match Fitness": "nog niet wedstrijdfit",
    "Off the roster": "niet in de selectie", "Personal Reasons": "persoonlijke omstandigheden",
    "Inactive": "niet inzetbaar", "Injury": "blessure", "Coach's decision": "keuze trainer",
    "National selection": "interlandverplichting", "Rest": "rust",
}
_REASON_KW = [("hamstring", "hamstringblessure"), ("ankle", "enkelblessure"), ("knee", "knieblessure"),
               ("calf", "kuitblessure"), ("thigh", "dijblessure"), ("groin", "liesblessure"), ("achilles", "achillespeesblessure"),
               ("foot", "voetblessure"), ("toe", "teenblessure"), ("back", "rugblessure"), ("shoulder", "schouderblessure"),
               ("hip", "heupblessure"), ("concussion", "hersenschudding"), ("head", "hoofdblessure"), ("wrist", "polsblessure"),
               ("hand", "handblessure"), ("muscle", "spierblessure"), ("ill", "ziekte"), ("sick", "ziekte"),
               ("suspen", "geschorst"), ("red card", "geschorst na rode kaart"), ("yellow", "geschorst na gele kaarten")]
def reason_nl(r):
    if not r: return "blessure"
    if r in REASON_NL: return REASON_NL[r]
    low = r.lower()
    for kw, nl in _REASON_KW:
        if kw in low:
            return nl
    # al Nederlands (bv. van opstellingvandaag.nl): zo laten
    nl = r"blessure|ziek|schors|kwetsuur|inzetbaar|apart|gebroken|ritme|selectie|operatie|kneuzing|persoonlijk"
    return "blessure" if re.search(r"[a-z]", low) and not re.search(nl, low) else low
