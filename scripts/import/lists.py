"""Turn the big manual collections into sets/*.json lines: archive.org's own collections and retrokit's list.

  python3 -I scripts/import/lists.py <folder with the listings> <retrokit checkout> [--write]

The folder holds console.jsonl, computer.jsonl and handheld.jsonl (archive.org's scrape API: collection:consolemanuals,
collection:gamemanuals, collection:manuals-handheld-games) md/<item>.json (the files of items that hold many manuals)
and pages.jsonl (page counts, from pages.py; optional, and it needs the ids of a first run).
Every line written is marked "unseen": nobody has opened that scan yet, so its title is what the source calls it.
"""
import collections
import glob
import html
import json
import os
import re
import sys
import unicodedata
from urllib.parse import unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mocagh  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC, RK = sys.argv[1], sys.argv[2]

# archive.org collection -> console
COLL = dict(line.split() for line in """
playstationmanuals psx
playstation-archive psx
manuals_snes snes
famicommanuals nes
segasaturnmanuals saturn
segadreamcastmanuals dreamcast
xboxmanuals xbox
xbox360manuals xbox360
sega_master_system_manuals sms
turbografix16manuals pce
tabor62gbamanual gba
gameboyadvancemanuals gba
sonyplaystation2manuals ps2
neogeomanuals neogeo
megacdmanuals segacd
colecovisionmanuals coleco
atari2600manuals atari2600
a2600-kirklands-manual-labor atari2600
nintendo64manuals n64
segagenesismanuals genesis
sg1000manuals sg1000
odysseymanuals odyssey2
atarilynxmanuals lynx
atari5200manuals atari5200
atari7800manuals atari7800
3domanuals 3do
atarijaguarmanuals jaguar
sega32xmanuals 32x
intellivisionmanuals intv
cd32manuals amigacd32
ballyastrocademanuals astrocade
virtualboymanuals vb
amstradgx4000manuals gx4000
philipscdimanuals cdi
amigacdtvmanuals cdtv
amstradcpcmanuals cpc
gamemanuals_atari8bit atari800
gamemanuals_msx msx
gamemanuals_c64 c64
ps2-kirklands-manual-labor ps2
snes-kirklands-manual-labor snes
archimedesmanuals archimedes
dragondatamanuals dragon32
""".strip().split("\n"))
# not manuals that came with a game: art, overlays, code wheels, a computer's own books, sets already read by hand
SKIP = {"amstradgx4000artwork", "colecovisionoverlays", "gamemanuals_ephemera", "vg-manga", "apf_imagination_machine",
        "eg2000colourgeniesmanuals", "msxpalcommanuals", "commodorec16manuals", "microkeyprimomanuals", "aamberpegasusmanuals",
        "commodore128manuals", "dicksmithsystem80manuals", "jupiteracemanuals", "exidysorcerermanuals", "homelabmanuals"}
WORDS = [(a, re.compile(b, re.I)) for a, b in [
    ("ps3", r"\bps ?3\b|playstation ?3|\bbl[ueja]s[- ]?\d{5}"), ("ps4", r"\bps4\b|playstation ?4"), ("psvita", r"vita\b|\bpcs[a-h]\d{5}"),
    ("psp", r"\bpsp\b|playstation portable"), ("ps2", r"\bps2\b|playstation ?2"), ("psx", r"\bpsx\b|\bps1\b|ps ?one\b|play ?station"),
    ("wiiu", r"\bwii ?u\b"), ("wii", r"\bwii\b|\brvl\b"), ("ngc", r"game ?cube|\bngc\b|\bgcn\b"), ("switch", r"nintendo switch"),
    ("3ds", r"\b3ds\b"), ("nds", r"\bnds\b|nintendo ds|\bds\b|\bntr\b"), ("gba", r"\bgba\b|game ?boy advance|\bagb\b"),
    ("gbc", r"\bgbc\b|game ?boy colou?r|\bcgb\b"), ("vb", r"virtual boy"), ("gb", r"\bgb\b|game ?boy|\bdmg\b"),
    ("n64", r"\bn64\b|nintendo 64"), ("fds", r"\bfds\b|dis[kc] system"), ("snes", r"\bsnes\b|super nintendo|super famicom|\bsfc\b|\bshvc\b"),
    ("nes", r"\bnes\b|famicom|\bfc\b|nintendo entertainment"), ("gameandwatch", r"\bgnw\b|game ?(&|and) ?watch"),
    ("xboxone", r"xbox one"), ("xbox360", r"xbox ?360|\bx360\b"), ("xbox", r"\bxbox\b"), ("dreamcast", r"dreamcast"),
    ("32x", r"\b32x\b"), ("segacd", r"sega cd|mega[- ]?cd"), ("gamegear", r"game gear"), ("sms", r"master system|mark iii"),
    ("sg1000", r"sg-?1000|sc-?3000"), ("saturn", r"saturn"), ("genesis", r"genesis|mega ?drive"), ("pcfx", r"pc-?fx"),
    ("pcecd", r"pc engine cd|cd-rom2|turbografx-?cd|super cd"), ("pce", r"pc engine|turbografx|\bpce\b|hu-?card"),
    ("ngpc", r"neo ?geo pocket"), ("neogeocd", r"neo ?geo cd"), ("neogeo", r"neo ?geo"), ("wsc", r"wonderswan colou?r|swancrystal"),
    ("ws", r"wonderswan"), ("3do", r"\b3do\b"), ("cdi", r"\bcd-?i\b"), ("jaguar", r"atari jaguar"), ("lynx", r"atari lynx"),
    ("atari7800", r"atari 7800"), ("atari5200", r"atari 5200"), ("atari2600", r"atari 2600|\bvcs\b"), ("intv", r"intellivision"),
    ("coleco", r"colecovision"), ("vectrex", r"vectrex"), ("odyssey2", r"odyssey ?[²2]|videopac"), ("x68000", r"x68000|x68k"),
    ("pc98", r"pc-?98"), ("pc88", r"pc-?88"), ("fmtowns", r"fm[- ]?towns"), ("x1", r"sharp x1"), ("msx", r"\bmsx"),
    ("c64", r"\bc64\b|commodore 64"), ("amiga", r"\bamiga\b"), ("atarist", r"atari st\b"), ("atari800", r"atari 8|atari ?800|atari xl"),
    ("apple2", r"apple ?(ii|2|\]\[)|^apple (manual|doc):"), ("zx", r"zx spectrum|sinclair"), ("cpc", r"amstrad"), ("coco", r"trs-80 color"),
    ("trs80", r"trs-?80"), ("bbcmicro", r"bbc micro"), ("mac", r"\bmac\b|macintosh"), ("dos", r"\b(ms-?)?dos\b|ibm pc"),
    ("pc", r"\bwindows\b|\bpc\b|cd-?rom")]]
RKSYS = {"atarijaguar": "jaguar", "atarilynx": "lynx", "intellivision": "intv", "mastersystem": "sms", "megadrive": "genesis",
         "pc": "dos", "pce-cd": "pcecd", "pcengine": "pce", "sega32x": "32x", "sg-1000": "sg1000", "supergrafx": "sgfx",
         "videopac": "odyssey2", "wonderswan": "ws", "wonderswancolor": "wsc", "arcade": "mame", "daphne": "laserdisc", "mess": "gameandwatch"}
NOT_GAME = re.compile(r"\b(service|operations?|operator'?s|technical|owner'?s|repair|maintenance) (manual|guide)|\buser'?s? guide\b|hint ?book|clue ?book|"
                      r"strategy guide|walkthrough|phrase ?book|code ?wheel|quick ?start|\bsetup guide|power supply|memory card|"
                      r"\bconsole (instruction|manual)|programm(ing|er)|\bposter\b|\bmap\b|registration card|catalogu?e|demo dis[ck]|schematic|\bstickers?\b|\bmouse\b|\badapt[oe]r\b|\bcontroller\b|\bcables?\b|\bnes advantage\b|game genie|gameshark|action replay|travel bag|\bhardware\b|charge kit|headset|wireless|\bconsole manual|light ?gun|memory unit|\bremote\b|\bdock\b", re.I)
# papers for people who made games, and the consoles' own manuals
NOT_FOR_PLAYERS = re.compile(
    r"developer'?s?'? (reference|guide|manual|kit)|^dtl-|\bsdk\b|sound (simulator|driver|tool)|technical (information|reference|overview|bulletin|manual|notes?)\b|"
    r"development (equipment|manual|tools?|kit)|^(snes|neo-?geo|\w+) development$|\beprom\b|\bsram\b|(chip|handy\w*|handebug|kernel) (program )?specification|handy release notes|midi converter|32x sample disk|"
    r"\bwarranty\b|(power|backup) memory|(external|internal) (hard )?dis[ck] drive|\bsf box\b|(run-time|yaroze) library|^\s*(sega |sony |nintendo |panasonic |goldstar |sanyo |atari |snk |nec )?"
    r"(3do( (system|goldstar|panasonic|sanyo)( fz-?\d+)?)?|mega ?32x|mega ?drive( (2|ii|32x))?|genesis( [23])?|(mega|sega)[ -]cd( [2x])?|(sega )?saturn|dreamcast|playstation( [2-5]| portable| vita)?|psone|ps ?[1-5]|psp([ -]\d+)?|"
    r"xbox( 360| one)?|wii( u| mini)?|gamecube|(super )?nes|super (nintendo|famicom)|famicom|n(intendo )?64|game ?boy( (color|colour|advance|advance sp|pocket|micro))?|nintendo (ds|3ds|switch)|"
    r"neo-?geo( (cd|aes|pocket))?|master system( ii)?|game gear|jaguar( cd)?|lynx( ii)?|turbografx-16|pc engine|colecovision|intellivision( ii)?|odyssey ?2|vectrex|virtual boy)\s*$", re.I)
# a console's own manual: what is left of the title has to be the console's name and nothing else
CONSOLES = [(re.compile(r"(?:%s)" % x, re.I), y) for x, y in (line.rsplit(" = ", 1) for line in r"""
(panasonic |goldstar |sanyo )?3do( (system|goldstar|panasonic|sanyo|interactive multiplayer))?( fz-?\d+| r-?e?a?l)? = 3do
(sega )?(mega 32x|(mega ?drive |genesis )?32x|super 32x) = 32x
(sega )?(mega|sega)[ -]?cd( (2|ii|model [12]))? = segacd
(sega )?(mega ?drive|genesis)( ([123]|ii|nomad|model [12]))? = genesis
(sega )?saturn = saturn
(sega )?dreamcast = dreamcast
(sega )?master system( (ii|2|i|1))? = sms
(sega )?game ?gear = gamegear
(sega )?(sg-?1000( ii)?|sc-?3000h?) = sg1000
(sony )?(net yaroze|psone|ps ?one|ps ?1|playstation( 1)?)( scph-?\d+\w*)? = psx
(sony )?(ps ?2|playstation ?2)( game console)?( slim)?( scph-?\d+\w*)? = ps2
(sony )?(ps ?3|playstation ?3)( (slim|super slim))?( cech-?\w+)? = ps3
(sony )?(ps ?4|playstation ?4)( (slim|pro))?( cuh-?\w+)? = ps4
(sony )?(psp|playstation portable)( go)?( ?-?[1-3]00\d| slim( & lite)?| street)? = psp
(sony )?(ps|playstation) ?vita( pch-?\d+)? = psvita
(microsoft )?(original )?xbox( video game system)? = xbox
(microsoft )?xbox ?360( (s|e|slim|elite|arcade|pro|4 ?gb|250 ?gb))? = xbox360
(microsoft )?xbox one( (s|x))? = xboxone
(nintendo )?(entertainment system|nes)( (action set|control deck|deluxe set))? = nes
(nintendo )?(family computer|famicom)( av)? = nes
(nintendo )?(super nes|snes|super nintendo( entertainment system)?|super famicom)( (jr|control deck))? = snes
(nintendo )?(64|n64) = n64
nintendo 64 = n64
(nintendo )?game ?cube = ngc
(nintendo )?wii( (mini|console))?( rvl-?\d+)? = wii
(nintendo )?wii ?u( console)?( (basic|deluxe|premium)( set)?)? = wiiu
(nintendo )?switch( (lite|oled( model)?))? = switch
(nintendo )?game ?boy( (pocket|light))? = gb
(nintendo )?game ?boy colou?r = gbc
(nintendo )?(game ?boy advance( sp)?|game ?boy micro|gba( sp)?) = gba
(nintendo )?virtual boy = vb
(nintendo )?dsi?( (lite|xl))? = nds
(new )?(nintendo )?(new )?([23]ds)( (xl|ll))? = 3ds
(atari )?(2600( jr)?|video computer system|vcs)|(coleco )?gemini( game)?|sears (cartridge )?tele-?games( system)?( video arcade)? = atari2600
(atari )?5200( supersystem)? = atari5200
(atari )?7800( pro ?system)? = atari7800
(atari )?jaguar = jaguar
(atari )?jaguar cd = jaguarcd
(atari )?lynx( ii)? = lynx
(coleco )?coleco ?vision = coleco
(mattel )?(intellivision( ii| system)?( master component)?|master component|tandyvision one) = intv
(snk )?neo-?geo( aes)? = neogeo
(snk )?neo-?geo cdz? = neogeocd
(snk )?neo-?geo pocket( colou?r)? = ngp
(nec )?(turbo ?grafx-?16|pc[- ]engine( (duo(-rx?)?|core ?grafx( ii)?|shuttle|gt|lt))?) = pce
(magnavox )?odyssey ?(2|\^2) = odyssey2
(gce |milton bradley )?vectrex = vectrex
(bally )?(professional arcade|astrocade|home library computer) = astrocade
(fairchild )?(channel f( ii)?|video entertainment system) = channelf
(amstrad )?gx4000 = gx4000
(commodore )?(amiga )?cd32 = amigacd32
(commodore )?(amiga )?cdtv = cdtv
(philips )?cd-?i( ?\d+)? = cdi
(bandai )?wonder ?swan = ws
(bandai )?wonder ?swan colou?r = wsc
""".strip().split("\n"))]


def console(raw):
    """a title -> (system, the console's name, region, languages), or None when it isn't a console's own manual"""
    _, region, langs = clean(raw)
    t = html.unescape(raw).replace("\u2019", "'")
    pre = re.match(r"([^:(]{2,40}?) ?\bmanuals?: ", t, re.I)
    if pre:
        if not any(rx.fullmatch(re.sub(r"^console$", "nes", pre[1], flags=re.I)) for rx, _ in CONSOLES):
            return None
        t = t[pre.end():]
    if re.search(r"registration|multi-?cart|repro\b", t, re.I):
        return None
    models = re.findall(r"\b((?:SCPH|CECH|CUH|PCH|DTL|DMG|NTR|TWL|RVL|HVC|NUS|MK|HAA)-\w+)", t)
    t = re.sub(r"[(\[][^()\[\]]*[)\]]", " ", t)
    t = re.sub(r"[_\u00ae\u2122]", " ", t)
    if re.search(r"service|repair|schematic|warranty|technical|parts list|(32x|game gear) hardware", t, re.I):
        return None
    t = re.sub(r"\b(english|german|french|spanish|italian|dutch|japanese|australia\w*|europe\w*|us|usa|uk|pal|ntsc|version|scan|\d+ ?dpi|pdf|rev(ision)? ?\w\b|v\d)\b", " ", t, flags=re.I)
    t = re.sub(r"\b((full|complete|original|official) )?((instructions?|operations?|operating|user'?s?|owner'?s?|set-?up|quick ?(start|setup)|getting started|system setup|safety|health and safety|console|hardware|reference) ?)*"
               r"(manuals?|guides?|booklets?|instructions?|handbook|handbuch|bedienungsanleitung|manuel|mode d'emploi|manuale)\b( system setup)?", " ", t, flags=re.I)
    t = re.sub(r"\b(console|video game console|handheld game system|gaming system|the|for)\b", " ", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" -:,.;/|")
    for rx, system in CONSOLES:
        if rx.fullmatch(t):
            for a, b in (("nintendo", "Nintendo"), ("sega", "Sega"), ("sony", "Sony"), ("microsoft", "Microsoft"), ("atari", "Atari"), ("xbox", "Xbox"), ("play ?station", "PlayStation"),
                         ("game ?boy", "Game Boy"), ("game ?cube", "GameCube"), ("dream ?cast", "Dreamcast"), ("wii", "Wii"), ("saturn", "Saturn"), ("game gear", "Game Gear"),
                         ("master system", "Master System"), ("mega ?drive", "Mega Drive"), ("coleco ?vision", "ColecoVision")):
                t = re.sub(r"\b%s\b" % a, b, t, flags=re.I)
            models = [m for m in dict.fromkeys(models) if m.lower() not in t.lower()]
            return system, t + (" (%s)" % ", ".join(models[:4]) if models else ""), region, langs
    return None


# what else came in the box: kind -> the words that name it, English, German and a few more
EXTRAS = [(k, re.compile(x, re.I)) for k, x in (line.split(" = ", 1) for line in r"""
registration-card = (product )?(registration|regis?ration|warranty|guarantee|survey|reply|feedback|owner'?s) ?-?(cards?|forms?)|(registrier\w*|garantie|feedback|antwort)[ -]?karten?|product regis\w+|registration
advert = (software |product |game )?catalog(ue)?s?( \d{4}(-\d+)?)?|advert(isement)?s?|\bads?\b|flyer|leaflets?|brochures?|pamphlets?|werbung|werbeflyer|order (form|card)|bestell(karte|liste)|produkt.bersicht|(disk|upgrade) offer|promotional booklet
code-wheel = code ?-?wheels?|decoder( wheel)?|dial-a-pirate|copy protection( (sheet|card|codes?))?|(copy |security |secret |protection )*(codes|code ?(cards?|sheets?|books?|tables?))|kopierschutz|security (chart|sheet)
overlay = ((keyboard|keypad|gamepad|controller|joystick)s? )*(overlays?|templates?)( set)?
quick-start = quick ?-?start(er)?( (guides?|cards?|sheets?|manual))?|getting started( (guide|manual|card))?|(set-?up|start-?up|installation( and loading)?|install|loading)( (guides?|cards?|instructions?|manuals?|sheets?))|(schnellstart|installations?|lade)[ -]?anleitung(en)?|ladeanweisung(en)?|read (this|me) first
reference-card = (quick )?((technical )?reference|ref|command( summary)?|control|data|instruction|function|keyboard|key|help|pilot'?s|recognition|summary|recipe|tip)s? ?-?(cards?|sheets?|charts?|summary)|quick ref(erence)?( guide)?|(referenz|hilfs|tasten|befehls|erkennungs|icon-erkennungs-)-?karten?( nr\.? ?\d)?|command summary|cheat ?sheets?|keyboard (commands?|comands|shortcuts|layout)|tastaturbelegung|kurzer .berblick|(ship )?recognition (chart|guide)
hint-book = (official )?((hint|clue|tip)s? ?-?(books?|booklet|guide|sheets?)|hints?( and tips)?|cluebook)
addendum = (manual )?(addend(um|a)|addedum|errata( (card|sheet))?|supplements?|technical (supplement|note)|release notes|korrekturen|anhang|important (notice|info\w*)|technisches begleitheft|troubleshooting tip sheet)
story = (short )?(story ?books?|novell?a|novel|comic( ?books?)?|newspapers?|(adventurer'?s? )?journals?|diary|letter|field guide|bestiary|spell ?books?|grimoire|tour guide|art ?book|passport|dossier)
poster = (fold-?out |map )?posters?
map = (fold-?out |cloth |world |street |subway |island |dungeon |game |all[ -])*(maps?|landkarte)( (poster|sheet|cards?|of [\w ]{3,30}))?|karte
insert = (cd |disc |box |cassette )?(inserts?|inlays?|sleeves?)|stickers?|aufkleber|(score|trading|tarot|game|squad|info|game info|game selection|player intro|extra|bonus|collector'?s?|post)[ -]?cards?|order card
""".strip().split("\n"))]
EXTRA_END = re.compile(r"^(\W|\d|\b(and|scan|pdf|dpi|front|back|both|sides?|part|english|german|french|spanish|deutsch|us|uk|eu|jp|usa|pc|dos|ibm|amiga|c64|mac|atari|st|apple|ii|version|color|the|a|b|small|hq|ocr)\b|\([^)]*\)|\[[^\]]*\])*$", re.I)


def extra(raw, loose=False):
    """a title or file name -> (kind, the game's name) for a map, a card, a poster... or None.
    The words must end the title or stand in its brackets, so "Freaky Flyers" stays a game; loose: they may stand anywhere."""
    t = re.sub(r"_", " ", html.unescape(raw)).replace("\u2019", "'")
    pre = re.match(r"([\w /&-]{2,40}?) ?\b(manuals?|doc|docs|install guide|overlays?): ", t, re.I)
    if pre:
        t = t[pre.end():]
        if re.match("overlay", pre[2], re.I):
            return "overlay", re.sub(r"\(overlay\)", "", t, flags=re.I)
        if re.match("install", pre[2], re.I):
            return "quick-start", t
    if re.search(r"walkthrough|strategy guide|error codes|command summary - |\bbox art\b|\bmagazine\b|game genie|action replay|gameshark|multi-?cart", t, re.I):
        return None
    # "Manual, Poster, Box" is one scan of everything, and stays a manual
    both = re.search(r"\b(manuals?|handbuch|anleitung|booklet)\b", re.sub(r"\[[^\]]*\]|(start(ed)?|start-?up|installation|install|set-?up) (guide|manual)", "", t, flags=re.I), re.I)
    notes = [(m.start(), m[1]) for m in re.finditer(r"[(\[]([^()\[\]]*)[)\]]", t)]
    for kind, rx in EXTRAS:
        for at, note in notes:
            m = re.search(r"(?<![\w-])(?:%s)(?!\w)" % rx.pattern, note, re.I)
            if m and (m[0].strip() == note.strip() or len(note) - len(m[0]) <= 14) and not re.fullmatch(r"\W*(19|20)\d\d.*", note):
                return kind, t[:at] + t[at + len(note) + 2:]
        if both and kind != "addendum":
            continue
        for m in re.finditer(r"(?<!\w)(?:%s)(?!\w)" % rx.pattern, t, re.I):
            if kind in ("map", "story", "insert", "advert", "registration-card") and not loose and not re.search(r"[-:(\[,]\s*$|\)\s*$|\w\s$", t[:m.start()]):
                continue
            if loose or EXTRA_END.match(t[m.end():]):
                return kind, t[:m.start()] + (" " + t[m.end():] if re.match(r"\s*[(\[]", t[m.end():]) else "")
    return None


JUNK_ID = re.compile(r"^(manualzilla|manualzz|manualsonline|manualsbase|adoc)", re.I)
REG = {"us": "US", "usa": "US", "u": "US", "ntsc-u": "US", "ntsc-us": "US", "north america": "US", "e": "EU", "eu": "EU", "eur": "EU", "europe": "EU", "pal": "EU", "uk": "EU",
       "eng": "", "j": "JP", "jp": "JP", "jpn": "JP", "japan": "JP", "ntsc-j": "JP", "au": "AU", "aus": "AU", "australia": "AU", "kr": "KR", "korea": "KR", "world": "World"}
LANG = {"english": "en", "eng": "en", "en": "en", "japanese": "ja", "jpn": "ja", "jp": "ja", "ja": "ja", "french": "fr", "fre": "fr", "fra": "fr", "fr": "fr",
        "german": "de", "ger": "de", "deu": "de", "de": "de", "noe": "de", "spanish": "es", "spa": "es", "es": "es", "esp": "es", "italian": "it", "ita": "it", "it": "it",
        "dutch": "nl", "dut": "nl", "nld": "nl", "nl": "nl", "portuguese": "pt", "por": "pt", "pt": "pt", "br": "pt", "pt-br": "pt", "swedish": "sv", "swe": "sv", "sv": "sv",
        "danish": "da", "dan": "da", "da": "da", "finnish": "fi", "fin": "fi", "fi": "fi", "norwegian": "no", "nor": "no", "no": "no", "polish": "pl", "pol": "pl", "pl": "pl",
        "korean": "ko", "kor": "ko", "ko": "ko", "russian": "ru", "rus": "ru", "ru": "ru", "chinese": "zh", "chi": "zh", "zho": "zh", "zh": "zh", "czech": "cs", "cze": "cs", "cs": "cs", "gr": "el", "gre": "el"}


def aslist(v):
    return v if isinstance(v, list) else [v] if v else []


def slug(t):
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c)).replace("'", "").lower().replace("&", " and ")
    return re.sub(r"^-|-$", "", re.sub(r"[^a-z0-9]+", "-", t))


def the(t):
    """'Show, The' and 'Show, The - Subtitle' -> 'The Show'"""
    m = re.match(r"^(.+?), (The|A|An|Les|Le|La|Die|Der|Das|El|Los)( ?[-:] .*|)$", t)
    return "%s %s%s" % (m[2], m[1], m[3]) if m else t


def clean(raw):
    """a source's title -> (title, region, languages)"""
    t = html.unescape(str(raw)).strip()
    region, langs = "", []
    t = re.sub(r"^(sony |sega |atari |nintendo |3do )?[\w² -]{0,22}manual: ?", "", t, flags=re.I)
    for tag in re.findall(r"[(\[]([^()\[\]]*)[)\]]", t):
        for part in re.split(r"[,/_+]| - ", tag):
            p = part.strip().lower()
            region = region or REG.get(p, "")
            if p in LANG and p not in ("no", "it", "da", "de") or (p in LANG and len(tag) <= 14):
                langs.append(LANG[p])
        m = re.search(r"-(USA|EUR|JPN|NOE|UKV|FRA|FAH|ESP|ITA|AUS)(-\d)?$", tag.strip())
        if m:
            region = region or {"USA": "US", "JPN": "JP", "AUS": "AU"}.get(m[1], "EU")
    t = re.sub(r"\s*[(\[][^()\[\]]*[)\]]", " ", t)
    t = re.sub(r"[(\[].*$", "", t) if t.count("(") != t.count(")") else t
    t = re.sub(r"\s*[-–|:,]*\s*\b(high quality |hq |full |complete |digital |original |instruction |game |video ?game |user'?s? |owner'?s |"
               r"official |us |usa |uk |eu |pal |ntsc |japanese |german |french |spanish |italian |dutch |english |ps[1-4x] |psp |ds |gba |gbc |gb |n64 |wii ?u? |nes |snes |pc |"
               r"xbox ?(360)? |gamecube |playstation ?[1-4]? |nintendo |sega |saturn |dreamcast |genesis |windows |for )*(manual|booklet|instructions|handbuch|manuel|anleitung)s?\b"
               r"( ?(scans?|and|&|cover|box|art|cart|full|only|hq|pdf|usa?|uk|eu|pal|jpn?|\d+ ?dpi|version|english|,|-))*\s*$", "", t, flags=re.I)
    t = re.sub(r"^(manual|instrucciones|manuel)\s*[-:_]\s*", "", t, flags=re.I)
    t = re.sub(r"[_]+", " ", t)
    t = re.sub(r"\s+-\s+(19[6-9]|20[0-2])\d(\s+-\s+.*)?$", "", t)
    t = re.sub(r"(?<=\w{3})\W+((game|instruction|user) )?(manual|booklet|gebrauchsanleitung|handbuch|manuel d|instrucciones|brugervejledning|spielanleitung)\b.*$", "", t, flags=re.I)
    t = re.sub(r"\s*[-–,]\s*(box|cover|cart|card|disc|scans?)( ?(,|and|&|box|cover|cart|card|disc|scans?))*\s*$", "", t, flags=re.I)
    t = re.sub(r"\s*[-–]?\s*(\.pdf|\d{3,4} ?dpi|scans?)\s*$", "", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" -–:,;.")
    if t and t == t.lower():
        t = " ".join(w if w in ("of", "the", "and", "in", "to", "a", "for") and i else w.upper() if re.fullmatch(r"[ivx]+|nba|nfl|nhl|mlb|wwf|wcw|f1|fifa", w) else w[:1].upper() + w[1:]
                     for i, w in enumerate(t.split()))
    if " " in t and len(t) > 6 and t == t.upper():
        t = " ".join(w if re.fullmatch(r"[IVX]+|NBA|NFL|NHL|MLB|WWF|WCW|FIFA|F1|\W*\d\S*", w) else w.lower() if w in ("OF", "THE", "AND", "IN", "TO", "A", "FOR") and i else w[:1] + w[1:].lower()
                     for i, w in enumerate(t.split()))
    return the(t)[:120].strip(), region, sorted(set(langs), key=langs.index)


def system_of(r, name, title, colls):
    """the console an archive.org item is for: its collection says so, else its title, name or tags"""
    system = next((COLL[c] for c in colls if c in COLL), None)
    text = title + " " + r["identifier"].replace("-", " ").replace("_", " ")
    hit = next((a for a, b in WORDS if b.search(title)), None) or next((a for a, b in WORDS if b.search(text)), None)
    if system in ("nes", "pce", "gba", "sms", "msx") and hit in ("fds", "pcecd", "gb", "gbc", "gba", "gamegear", "sgfx"):
        system = hit
    system = system or hit or next((a for a, b in WORDS if b.search(" ; ".join(map(str, aslist(r.get("subject")))))), None)
    if name == "handheld":
        system = system if system == "gameandwatch" else "handheld"
    return system or ("computer" if name == "computer" else None)


def rows_from_archive():
    for name in ("console", "computer", "handheld"):
        for line in open(os.path.join(SRC, name + ".jsonl"), encoding="utf-8"):
            r = json.loads(line)
            i, title = r["identifier"], str(aslist(r.get("title"))[0] if r.get("title") else r["identifier"].replace("_", " "))
            if r.get("mediatype") != "texts":
                yield None, "not a page scan", i, title
                continue
            colls = [c for c in aslist(r.get("collection")) if not c.startswith("fav-")]
            own = console(title)
            if own:
                said = [LANG[x.lower()] for x in map(str, aslist(r.get("language"))) if x.lower() in LANG]
                yield own[0], own[1], own[2], {"archive": i, "about": "console", "lang": own[3] or (["ja"] if own[2] == "JP" else said[:6] or ["en"])}
                continue
            if name != "handheld" and extra(title):
                yield None, "an extra: see extras.py", i, title
                continue
            if JUNK_ID.match(i) or NOT_GAME.search(title) or any(c in SKIP for c in colls):
                yield None, "not a game's manual", i, title
                continue
            system = system_of(r, name, title, colls)
            t, region, langs = clean(title)
            if not system or len(t) < 2:
                yield None, "no console named", i, title
                continue
            said = [LANG[x.lower()] for x in map(str, aslist(r.get("language"))) if x.lower() in LANG]
            if region == "JP" and (not said or said == ["en"]):
                said = ["ja"]  # this source says English for nearly everything
            m = {"archive": i, "lang": langs or said[:6] or ["en"]}
            if r.get("imagecount"):
                m["pages"] = int(r["imagecount"])
            yield system, t, region, m


def packs():
    """names.jsonl: the PDFs inside retrokit's own zips, one line per console"""
    p = os.path.join(HERE, "scripts/import/names.jsonl")
    return {r["system"]: {f[0] for f in r["files"]} for r in map(json.loads, open(p, encoding="utf-8"))} if os.path.exists(p) else {}


def rows_from_retrokit(known):
    names = {}
    for f in glob.glob(os.path.join(RK, "cache/fbneo/*")) + glob.glob(os.path.join(RK, "cache/mame/*.dat")):
        for m in re.finditer(r'<(?:game|machine) name="([^"]+)"[^>]*>\s*(?:<comment>.*?</comment>\s*)?<description>([^<]+)', open(f, encoding="utf-8", errors="ignore").read()):
            names.setdefault(m[1], html.unescape(m[2]))
    md, zips = {}, packs()
    for f in sorted(glob.glob(os.path.join(RK, "data/*.json"))):
        s = os.path.basename(f)[:-5]
        if s in ("ports", "tic80"):
            continue
        system = RKSYS.get(s, s)
        for key, g in json.load(open(f, encoding="utf-8")).items():
            for m in (g or {}).get("manuals") or []:
                langs = [l[:2] for l in m["languages"]]
                langs = sorted(set(langs), key=langs.index)
                title = names.get(key, "") if s == "arcade" else key
                u = re.match(r"https?://(?:www\.)?archive\.org/(?:download|details|stream)/([^/?#]+)/?([^?#]*)", m["url"])
                if s == "arcade" and not title:
                    yield None, "arcade board without a name", key, m["url"]
                    continue
                if s == "mess":
                    w = re.search(r"/\d+_([a-z0-9-]+)_([a-z0-9-]+)_[a-z]+\.zip", m["url"])
                    title = w[1].replace("-", " ").title() if w else ""
                t, region, _ = clean(title)
                if s != "arcade":
                    t = the(re.sub(r"\s*\([^)]*\)", "", title)).strip()[:120]
                file = unquote(u[2]) if u else ""
                region = clean(file.split("/")[-1].rsplit(".", 1)[0])[1] or region or ("JP" if langs == ["ja"] else "EU" if "en-gb" in m["languages"] else "")
                if not t:
                    yield None, "no name", key, m["url"]
                    continue
                out = {"lang": langs}
                inside = {"pack": "%s/%s-compressed.zip" % (s, s), "pdf": "%s (%s).pdf" % (key, ",".join(m["languages"]))}
                if inside["pdf"] not in zips.get(s, ()):
                    inside = {}
                item = u[1] if u else ""
                if u and item not in ("retrokit-manuals", "exov5_2") and not item.startswith(("c64-dreams", "Ultimate_Tape")):
                    p = os.path.join(SRC, "md", item + ".json")
                    if item not in md:
                        md[item] = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
                    d = md[item]
                    if d and (d.get("dark") or not d["files"]) or (not d and item not in known):
                        yield "later", system, key, dict(out, title=t, region=region, url=m["url"], **inside)
                        continue
                    pdfs = [x[0] for x in d["files"] if x[0].lower().endswith(".pdf") and not x[0].lower().endswith("_text.pdf")] if d else []
                    out["archive"] = item
                    out["inside"] = inside
                    if len(pdfs) > 1 and file.lower().endswith(".pdf"):
                        if file not in pdfs:
                            yield "later", system, key, dict(out, title=t, region=region, url=m["url"], **inside)
                            continue
                        if re.search(r"[#%?]", file):
                            yield "later", system, key, dict(out, title=t, region=region, url=m["url"], **inside)
                            continue
                        out["file"] = file
                    elif item in known and known[item].get("pages"):
                        out["pages"] = known[item]["pages"]
                    elif d and d.get("imagecount"):
                        out["pages"] = int(d["imagecount"])
                else:
                    yield "later", system, key, dict(out, title=t, region=region, url=m["url"], **inside)
                    continue
                if s == "arcade":
                    out["serial"] = key
                yield system, t, region, out


# items that hold a whole console's manuals, one PDF for each game
WHOLE = {"AtariSTManuals_201812": "atarist", "Apple2Manuals": "apple2"}


def rows_from_whole():
    p = os.path.join(SRC, "pages.jsonl")
    for line in open(p, encoding="utf-8") if os.path.exists(p) else ():
        r = json.loads(line)
        for f in r["f"] if r["id"] in WHOLE else ():
            if f[0].lower().endswith(".pdf") and f[1] == "original" and not re.search(r"[#%?/]", f[0]) and not NOT_GAME.search(f[0]):
                t, region, langs = clean(f[0][:-4])
                t = re.sub(r"\s*\([^)]*\)", "", t).strip()
                if len(t) > 1:
                    yield WHOLE[r["id"]], t, region, {"archive": r["id"], "file": f[0], "lang": langs or ["en"]}


TOSEC = "tosec-pix-full-2022-07-10"
TOSEC_SYS = {"3DO/3DO Interactive Multiplayer": "3do", "Acorn/Archimedes": "archimedes", "Acorn/BBC": "bbcmicro", "Amstrad/CPC": "cpc", "Amstrad/GX4000": "gx4000",
             "APF/Imagination Machine": "apfimag", "Apple/II": "apple2", "Atari/2600 & VCS": "atari2600", "Atari/5200": "atari5200", "Atari/7800": "atari7800",
             "Atari/8bit": "atari800", "Atari/Jaguar": "jaguar", "Atari/Jaguar CD": "jaguarcd", "Atari/Lynx": "lynx", "Atari/ST": "atarist",
             "Bally/Professional Arcade & Astrocade": "astrocade", "Bandai/Playdia": "playdia", "Coleco/ColecoVision": "coleco", "Coleco/ColecoVision ADAM": "adam",
             "Commodore/Amiga": "amiga", "Commodore/Amiga CD32": "amigacd32", "Commodore/Amiga CDTV": "cdtv", "Commodore/C16, C116 & Plus-4": "plus4",
             "Commodore/C64": "c64", "Commodore/VIC20": "vic20", "Dragon Data/Dragon": "dragon32", "EACA/EG2000 Colour Genie": "cgenie", "Entex/Adventure Vision": "advision",
             "Fairchild/VES & Channel F": "channelf", "IBM/PC Compatibles": "dos", "Mattel/HyperScan": "hyperscan", "Mattel/Intellivision": "intv", "Microsoft/Xbox": "xbox",
             "Microsoft/Xbox 360": "xbox360", "MSX/Palcom": "msx", "Multi-format": "computer", "NEC/PC-Engine & TurboGrafx-16": "pce",
             "NEC/PC-Engine CD & TurboGrafx-16 CD": "pcecd", "Nintendo/3DS": "3ds", "Nintendo/64": "n64", "Nintendo/DS": "nds", "Nintendo/Game Boy Advance": "gba",
             "Nintendo/Super Famicom & Super Entertainment System": "snes", "Nintendo/Virtual Boy": "vb", "Nintendo/Wii": "wii", "Nintendo/Wii U": "wiiu", "Philips/CD-i": "cdi",
             "Sega/32X": "32x", "Sega/Dreamcast": "dreamcast", "Sega/Mark III & Master System": "sms", "Sega/Mega Drive & Genesis": "genesis", "Sega/Mega-CD & Sega CD": "segacd",
             "Sega/Pico": "pico", "Sega/Saturn": "saturn", "SNK/Neo-Geo AES": "neogeo", "Sony/PlayStation": "psx", "Sony/PlayStation Portable": "psp",
             "Tandy Radio Shack/TRS-80 Color Computer": "coco", "Technosys/Aamber Pegasus": "pegasus", "Texas Instruments/TI-73": "ti73", "Texas Instruments/TI-99 4A": "ti99",
             "VTech/V.Flash Home Edutainment System": "vflash", "iQue/Player": "ique"}
TOSEC_PART = re.compile(r"\[[^\]]*(reference|ref card|map|poster|survey|codes?\b|codewheel|newspaper|quick ?start|letter|overlay|inlay|insert|addendum|supplement|data card|cluebook|"
                        r"hint|registration|advert|catalog|sticker|card)[^\]]*\]", re.I)


def bare(t):
    t = slug(t).replace("-", " ")
    return re.sub(r"\b(the|and|a)\b|\s", "", t)


def rows_from_tosec():
    """tosec-pix.jsonl: the PDFs inside TOSEC-PIX's archives, "Title (year)(publisher)(region)[note].pdf" """
    p = os.path.join(HERE, "scripts/import/tosec-pix.jsonl")
    for line in open(p, encoding="utf-8") if os.path.exists(p) else ():
        r = json.loads(line)
        name = r["file"].split("/")[-1][:-4]
        m = re.match(r"(.+?) \((\d\d|\d{4}|[\dx]{4})(?:-\d\d)*\)(.*)$", name)
        system = TOSEC_SYS.get(r["system"])
        if not m or not system:
            yield None, "TOSEC name not understood", r["system"], name
            continue
        if TOSEC_PART.search(m[3]):
            yield None, "TOSEC: a card, map or other part", r["system"], name
            continue
        tags = re.findall(r"\(([^()]*)\)", m[3])
        tags = tags[1:]  # the first is the publisher
        region = next((REG[t.lower()] for t in tags if t.lower() in REG), "") or ("EU" if {"GB", "DE", "FR", "ES", "IT", "NL"} & set(tags) else "")
        langs = [x for t in tags for x in t.split("-") if re.fullmatch("[a-z]{2}(-[a-z]{2})*", t) and x in LANG.values()]
        langs = langs or [{"DE": "de", "FR": "fr", "ES": "es", "IT": "it", "NL": "nl", "JP": "ja", "KR": "ko", "CN": "zh", "BR": "pt"}[t] for t in map(str.upper, tags)
                          if t in ("DE", "FR", "ES", "IT", "NL", "JP", "KR", "CN", "BR")][:1]
        if system == "dos" and m[2] >= "1996":
            system = "pc"
        yield system, the(m[1]).strip()[:120], region, {"archive": TOSEC, "pack": r["archive"], "file": r["file"], "lang": langs or ["en"]}


def with_pages(rows, left):
    """Fills in how many page pictures each scan has; names the file when an item holds several; drops items with nothing to open."""
    p = os.path.join(SRC, "pages.jsonl")
    if not os.path.exists(p):
        for row in rows.values():
            row.pop("inside", None)
        return rows
    info = {}
    for line in open(p, encoding="utf-8"):
        r = json.loads(line)
        info[r["id"]] = r
    out, n = {}, collections.Counter()
    for i, row in rows.items():
        inside = row.pop("inside", {})
        if row.get("pack"):
            n["in a zip"] += 1
            out[i] = row
            continue
        r = info.get(row["archive"])
        if not r:
            n["not asked"] += 1
            out[i] = row
            continue
        zips = {f[0].rsplit("_jp2.", 1)[0]: int(f[3]) for f in r["f"] if re.search(r"_jp2\.(zip|tar)$", f[0]) and f[3]}
        if row.get("file"):
            base = row["file"].rsplit(".", 1)[0]
        elif len(zips) > 1:
            good = [z for z in zips if not re.search(r"[#%?/]", z) and z + ".pdf" in {f[0] for f in r["f"]}
                    and not re.search(r"cartridge|\bbox|cover|label|poster|\bmap\b|install|disc\b|inlay|registration|warranty", z, re.I)]
            named = [z for z in good if re.search(r"manual|manuel|handbuch|booklet|instruction", z, re.I)] or good
            words = set(re.findall(r"[a-z]{4,}|[0-9]{2,}", slug(row["title"]))) - {"manual", "manuals", "nintendo", "sega", "atari", "playstation", "game"}
            if len(zips) > 5:  # many different manuals: only one that is plainly this game's
                named = [z for z in named if words & set(slug(z).split("-"))]
            base = max(named, key=lambda z: zips[z], default=None)
            if not base:
                left["several manuals in one item"].append([row["title"], row["archive"], len(zips)])
                n["several manuals in one item"] += 1
                continue
            if base:
                row["file"] = base + ".pdf"
                n["file named"] += 1
        else:
            base = next(iter(zips), None)
        if base not in zips:
            # archive.org made no page pictures: the PDF can still be downloaded, so the record stays, without a page count
            row.pop("pages", None)
            if inside.get("pdf"):  # retrokit's own copy is sure to be there
                row.pop("others", None)
                row.update(archive="retrokit-manuals", pack=inside["pack"], file=inside["pdf"])
                n["in a zip"] += 1
                out[i] = row
                continue
            pdfs = [f[0] for f in r["f"] if re.search(r"\.(pdf|cb[rz])$", f[0], re.I)]
            if pdfs and (not row.get("file") or row["file"] in pdfs):
                n["only a file"] += 1
                out[i] = row
            else:
                n["nothing to open"] += 1
                left["nothing to open"].append([row["title"], row["archive"], row.get("file")])
            continue
        n["counted"] += 1
        n["count corrected"] += "pages" in row and row["pages"] != zips[base]
        row["pages"] = zips[base]
        out[i] = row
    print(dict(n))
    return out


def main():
    left, later = collections.defaultdict(list), []
    known, sets = {}, collections.defaultdict(dict)
    arch = []
    for system, t, region, m in rows_from_archive():
        if system is None:
            left[t].append([region, m])
        else:
            arch.append((system, t, region, m))
            known[m["archive"]] = m
    # what the catalogue already has, by hand
    have, used = set(), set()
    for f in glob.glob(os.path.join(HERE, "games/*/*.json")):
        r = json.load(open(f, encoding="utf-8"))
        have.add((f.split(os.sep)[-2], r["id"]))
        used.add((r.get("manual", {}).get("archive"), None, r.get("manual", {}).get("file")))
    for f in glob.glob(os.path.join(HERE, "sets/*.json")):
        if os.path.basename(f).startswith("all-"):
            continue
        s = json.load(open(f, encoding="utf-8"))
        for m in s["manuals"]:
            rg = m.get("region") or s.get("region")
            have.add((s["system"], slug(m["title"]) + ("-" + rg.lower() if rg else "")))
            used.add((m.get("archive") or s.get("archive"), None, m.get("file")))
    base = {(s, re.sub(r"-(us|eu|jp|au|kr|world)$", "", i)) for s, i in have}
    n = collections.Counter()

    def add(system, t, region, m, src):
        key = (m["archive"], m.get("pack"), m.get("file"))
        if key in used:
            n["already here"] += 1
            return
        used.add(key)
        i = (slug(t) or slug(m["archive"])) + ("-" + region.lower() if region else "-" + m["lang"][0] if m["lang"] != ["en"] else "")
        if m.get("about"):
            i = "console-" + i
        i = i[:90].strip("-")
        if (system, i) in have or (not region and m["lang"] == ["en"] and (system, slug(t)) in base):
            n["already here"] += 1
            return
        if system != "mame" and not m.get("about") and NOT_FOR_PLAYERS.search(t) and not re.search(r"mechwarrior|skyfox|sega gt|wizardry", t, re.I):
            left["for developers, or the console's own"].append([t, m["archive"]])
            n["not a game's"] += 1
            return
        o = sets[system].get(i)
        if o:
            if len(o.get("others", [])) < 5 and not m.get("file") and re.fullmatch(r"[A-Za-z0-9][\w.-]{1,99}", m["archive"], re.A):
                o.setdefault("others", []).append(m["archive"])
            n["another scan of the same"] += 1
            return
        row = {"id": i, "title": t}
        if region:
            row["region"] = region
        row.update({k: m[k] for k in ("about", "inside", "serial", "others", "archive", "pack", "file", "pages", "lang") if k in m})
        if not re.fullmatch(r"[A-Za-z0-9][\w.-]{1,99}", m["archive"], re.A):
            left["no working address"].append([t, m["archive"]])
            return
        sets[system][i] = row
        n[src] += 1

    for system, t, region, m in rows_from_retrokit(known):
        if system is None:
            left[t].append([region, m])
        elif system == "later":
            later.append([t, region, m])  # t is the console here, region the game's key
        else:
            add(system, t, region, m, "from retrokit")
    for system, t, region, m in rows_from_whole():
        add(system, t, region, m, "from a console's item")
    for system, t, region, m in arch:
        if m["archive"] in WHOLE:
            continue
        add(system, t, region, m, "from archive.org")
    for kind, system, t, region, i, lang, _, _ in mocagh.rows(sys.modules[__name__]):
        if kind == "manual":
            add(system, t, region, {"archive": i, "lang": [lang]}, "from the adventure game museum")
    # last, so that a scan with page pictures wins: PDFs that are only in retrokit's own zips
    for system, key, m in later:
        if not m.get("pdf"):
            left["not in retrokit's zips"].append([m["title"], m["url"]])
            continue
        row = {"archive": "retrokit-manuals", "pack": m["pack"], "file": m["pdf"], "lang": m["lang"]}
        if system == "mame":
            row["serial"] = key
        add(system, m["title"], m["region"], row, "from retrokit's zips")
    # TOSEC-PIX, only what isn't there yet: names differ between sources, so compare them loosely
    there = collections.defaultdict(set)
    group = {"pc": "computers", "dos": "computers", "computer": "computers", "dragon32": "computers", "coco": "computers"}
    for system, rows in sets.items():
        for r in rows.values():
            there[group.get(system, system), bare(r["title"])].add(r.get("region", ""))
    for system, i in have:
        g = re.match(r"(.*?)(?:-(us|eu|jp|au|kr|world))?$", i)
        there[group.get(system, system), bare(g[1])].add({"world": "World"}.get(g[2], (g[2] or "").upper()))
    for system, t, region, m in rows_from_tosec():
        if system is None:
            left[t].append([region, m])
            continue
        seen = there[group.get(system, system), bare(t)]
        if seen and (not region or region in seen or "" in seen):
            n["TOSEC has it too"] += 1
            continue
        add(system, t, region, m, "from TOSEC")
        seen.add(region)
    flat = with_pages({(s, i): r for s, rows in sets.items() for i, r in rows.items()}, left)
    sets = collections.defaultdict(dict)
    for (s, i), r in flat.items():
        sets[s][i] = r
    print(dict(n), "total", sum(map(len, sets.values())))
    print({k: len(v) for k, v in left.items()}, "later", len(later))
    print(sorted(((len(v), k) for k, v in sets.items()), reverse=True))
    json.dump(left, open(os.path.join(SRC, "left.json"), "w"), ensure_ascii=False)
    json.dump(later, open(os.path.join(SRC, "later.json"), "w"), ensure_ascii=False)
    json.dump(sets, open(os.path.join(SRC, "sets.json"), "w"), ensure_ascii=False)
    if "--write" in sys.argv:
        for system, rows in sets.items():
            head = {"system": system, "unseen": True, "manuals": []}
            body = json.dumps(head, ensure_ascii=False)[:-2] + "\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for _, r in sorted(rows.items())) + "\n]}\n"
            open(os.path.join(HERE, "sets", "all-%s.json" % system), "w", encoding="utf-8").write(body)


if __name__ == "__main__":
    main()
