"""The scans of the Museum of Computer Adventure Game History (archive.org collection "mocagh").

Their titles are short names such as "ssi: eob2kixx manual". mocagh.txt says which game a short name stands for; the other names
are looked up in titles.json ({bare title: title}, any big list of game titles). A name that neither knows is left out.
"""
import collections
import json
import os
import re

HOME = {"acornsoft": "bbcmicro", "adam": "adam", "ti994a": "ti99", "zenobi": "zx", "radioshack": "trs80"}
MAKER = {"activision": "Activision", "ai": "Adventure International", "broderbund": "Broderbund", "cbm": "Commodore", "datasoft": "Datasoft", "ea": "Electronic Arts", "epyx": "Epyx",
         "infocom": "Infocom", "legend": "Legend Entertainment", "lucasfilm": "Lucasfilm Games", "mastertronic": "Mastertronic", "mindscape": "Mindscape", "origin": "Origin Systems",
         "penguin": "Penguin Software", "rainbird": "Rainbird", "sierra": "Sierra On-Line", "sir-tech": "Sir-Tech", "spinnaker": "Spinnaker", "ssi": "SSI"}
# names that a list of titles knows as something else
NOT_TITLES = set("ds nintendo apple prodigy hitsquad virgin whitelabel synapse bantam access softdisk cinemaware mastertronic origin penguin eacompilation slash imagination "
                 "jukebox antic hq breakers ys mania time legend infocom sierra ssi pod quest wiz west press icon pirates journey".split()) - {"legend", "journey", "time", "icon", "pirates", "quest"}
# the end of a short name: another edition, country or machine -> (console, region, language)
ENDS = [("kixx", ("", "EU", "")), ("mastertronic", ("", "", "")), ("folio", ("", "", "")), ("wl", ("", "", "")), ("canada", ("", "", "")), ("aus", ("", "AU", "")), ("uk", ("", "EU", "")),
        ("jap", ("", "JP", "ja")), ("c64", ("c64", "", "")), ("snes", ("snes", "", "")), ("sfc", ("snes", "JP", "ja")), ("nes", ("nes", "", "")), ("fc", ("nes", "JP", "ja")),
        ("saturn", ("saturn", "JP", "ja")), ("segacd", ("segacd", "", "")), ("pce", ("pcecd", "JP", "ja")), ("ps1", ("psx", "JP", "ja")), ("gba", ("gba", "", "")), ("gb", ("gb", "", "")),
        ("ws", ("ws", "JP", "ja")), ("sms", ("sms", "", "")), ("msx", ("msx", "", "")), ("mac", ("mac", "", "")), ("amiga", ("amiga", "", "")), ("lynx", ("lynx", "", "")), ("ti", ("ti99", "", ""))]
REST = {"c64": "c64", "ibmpc": "dos", "atarist": "atarist", "amiga": "amiga", "mac": "mac", "st": "atarist", "trs80": "trs80", "nes": "nes", "snes": "snes",
        "ap2": "apple2", "apple": "apple2", "ibm": "dos", "dos": "dos", "atari": "atari800", "msx": "msx", "fmtowns": "fmtowns", "coco": "coco", "vic": "vic20", "c16": "plus4"}
TONGUE = {"german": "de", "french": "fr", "spanish": "es", "italian": "it", "japanese": "ja"}
KINDS = [(k, re.compile(x)) for k, x in [
    ("registration-card", r"regcard|warranty|survey"), ("advert", r"catalog|\bad\d*$|ad$|orderform|offer|flyer|brochure|contest|poster ?ad"), ("code-wheel", r"code(book|wheel|s|card)?\d*$|wheel|copyprotection"),
    ("map", r"map"), ("poster", r"poster"), ("hint-book", r"hint|clue|solution"), ("reference-card", r"ref(card|guide|sheet)|command|keyboard|quickref"), ("quick-start", r"install|quickstart|loading|setup"),
    ("addendum", r"addend|errata|note|readme|troubleshoot|supplement|license|update"), ("story", r"journal|comic|story|letter|diary|paper|lore|log$|novel|notebook|spell|paragraph|history|bestiary|dossier|passport|magazine|news"),
    ("overlay", r"overlay"), ("insert", r"inlay|sticker|insert|card|sleeve"), ("manual", r"manual|guide\d?$|instruction|rules|(play|rule|game)?book\w?$|booklet")]]


def rows(L):
    """yields (kind or "manual", console, title, region, item, language, the source's title, whether the game is known) and at the end prints what was left out"""
    src = os.path.join(L.SRC, "mocagh.json")
    if not os.path.exists(src):
        return
    names = dict(line.strip().split(" = ", 1) for line in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mocagh.txt"), encoding="utf-8") if " = " in line and line[0] != "#")
    p = os.path.join(L.SRC, "titles.json")
    known = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}

    def look(maker, name, far=True):
        t = names.get(maker + "/" + name) or names.get(name)
        if not t and far and len(name) > 3 and name not in NOT_TITLES and re.search(r"[a-z]", name):
            t = known.get(name) or known.get(L.bare(name))
            t = t if t and re.fullmatch(r"[ -~]+", t) else None
        return t

    left = collections.Counter()
    for r in json.load(open(src, encoding="utf-8"))["items"]:
        i = r["identifier"]
        part = i.split("_", 2)
        if len(part) < 3 or part[1] == "questbusters" or r.get("mediatype") != "texts":
            continue  # a newsletter, not something from a box
        maker, (name, *rest) = part[1], part[2].lower().split("-")
        system, region, lang = HOME.get(maker, "computer"), "", "en"
        if maker == "ai" and name.startswith("ti") and name in names:
            system = "ti99"  # the TI-99/4A editions of Scott Adams's adventures
        t = look(maker, name)
        if not t:
            for end, (s, rg, lg) in ENDS:
                if name.endswith(end) and look(maker, name[:-len(end)]):
                    t = look(maker, name[:-len(end)])
                    system, region, lang = s or system, rg, lg or lang
                    break
        for w in rest:
            system, lang = REST.get(w, system), TONGUE.get(w, lang)
            if look(maker, w, False) and len(w) > 2 and not any(rx.search(w) for _, rx in KINDS):
                t = look(maker, w, False)  # one game of a collection
        words = [w for w in rest if not re.fullmatch(r"alt\d*|\d+|inside|front|back|cover|outside", w)]
        kind = next((k for w in reversed(words) for k, rx in KINDS if rx.search(w)), "other")
        whose = MAKER.get(maker)
        if not t and whose and kind in ("advert", "registration-card"):
            yield kind, system, whose, region, i, lang, r["title"], False
        elif not t:
            left[kind] += 1
        else:
            yield kind, system, t, region, i, lang, r["title"], True
    print("mocagh: short name not known", dict(left))
