"""Lists what else came in the box (maps, reference cards, posters, overlays...) in extras/all.json. Run it after lists.py and
node scripts/build.js, because it looks up each extra's game in v1/. run.sh does it all in order.

  python3 -I scripts/import/extras.py <folder with the listings> <retrokit checkout> [--write]

It reads the same listings as lists.py. Without page counts in pages.jsonl it writes the items to ask for to extra-ids.json.
"""
import collections
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lists as L  # noqa: E402

COMPUTERS = ["dos", "pc", "computer", "amiga", "c64", "apple2", "atarist", "atari800", "mac"]
WORK = re.compile(r"\bmanuals? and ref|\benvelope\b", re.I)


def games():
    """(system, bare title) -> records, and archive.org item -> records"""
    by, item = collections.defaultdict(list), collections.defaultdict(list)
    for f in glob.glob(os.path.join(L.HERE, "v1", "*.json")):
        system = os.path.basename(f)[:-5]
        if system in ("index", "extras"):
            continue
        for r in json.load(open(f, encoding="utf-8"))["records"]:
            if r.get("retired") or r.get("about"):
                continue
            by[system, L.bare(r["title"])].append(r)
            if r.get("manual") and not r["manual"].get("pack"):
                item[r["manual"]["archive"]].append((system, r))
    return by, item


def main():
    by, item = games()
    info = {}
    p = os.path.join(L.SRC, "pages.jsonl")
    for line in open(p, encoding="utf-8") if os.path.exists(p) else ():
        r = json.loads(line)
        info[r["id"]] = r
    found, ask, n = [], [], collections.Counter()

    def add(system, kind, name, title, region, m, game=None):
        t = title
        if not game:
            look = [system] + (COMPUTERS if system == "computer" else COMPUTERS[:3] if system in COMPUTERS[:3] else [])
            for s in look:
                same = by.get((s, L.bare(t)), [])
                if same:
                    game = min(same, key=lambda r: (r.get("region", "") != region, r["manual"]["lang"] != m["lang"] if r.get("manual") else True, r["id"]))
                    system = s
                    break
        if len(L.slug(t)) < 2:
            n["no name"] += 1
            return
        row = {"kind": kind, "system": system, "title": game["title"] if game else t}
        if game:
            row["game"] = game["id"]
            n["its game is here"] += 1
        row["name"] = re.sub(r"\s+", " ", name).strip()[:150].strip()
        if region:
            row["region"] = region
        row.update(m)
        found.append(row)

    def pages(r, base=None):
        zips = {f[0].rsplit("_jp2.", 1)[0]: int(f[3]) for f in r["f"] if re.search(r"_jp2\.(zip|tar)$", f[0]) and f[3]}
        return zips if base is None else zips.get(base)

    for name in ("console", "computer"):
        for line in open(os.path.join(L.SRC, name + ".jsonl"), encoding="utf-8"):
            r = json.loads(line)
            i, title = r["identifier"], str(L.aslist(r.get("title"))[0] if r.get("title") else r["identifier"].replace("_", " "))
            if r.get("mediatype") != "texts" or not re.fullmatch(r"[A-Za-z0-9][\w.-]{1,99}", i, re.A) or L.console(title) or i in item:
                continue
            colls = [c for c in L.aslist(r.get("collection")) if not c.startswith("fav-")]
            box = "gamemanuals_ephemera" in colls
            x = ("overlay", title) if "colecovisionoverlays" in colls else L.extra(title, box)
            if not x and box and not WORK.search(title):
                x = "other", title
            if not x:
                continue
            dated = re.match(r"(.{3,}?)\s*\(\s*(19|20)\d\d\)", x[1])
            t, region, langs = L.clean(dated[1] if dated else x[1])
            region = region or L.clean(title)[1]
            langs = langs or L.clean(title)[2]
            said = [L.LANG[v.lower()] for v in map(str, L.aslist(r.get("language"))) if v.lower() in L.LANG]
            m = {"archive": i, "lang": langs or (["ja"] if region == "JP" else said[:6]) or ["en"]}
            if i not in info:
                ask.append(i)
                continue
            zips = pages(info[i])
            pdfs = [f[0] for f in info[i]["f"] if f[1] == "original" and f[0].lower().endswith(".pdf")]
            if len(zips) > 1:
                n["several files in one item"] += 1
                continue
            if zips:
                m["pages"] = next(iter(zips.values()))
            elif not pdfs:
                n["nothing to open"] += 1
                continue
            add("coleco" if "colecovisionoverlays" in colls else L.system_of(r, name, title, colls) or "computer", x[0], title, t, region, m)

    for kind, system, t, region, i, lang, name, _ in L.mocagh.rows(L):
        if kind == "manual":
            continue
        if i not in info:
            ask.append(i)
            continue
        zips = pages(info[i])
        if len(zips) != 1:
            n["nothing to open"] += 1
            continue
        add(system, kind, name, t, region, {"archive": i, "lang": [lang], "pages": next(iter(zips.values()))})

    # an item with a game's manual often holds its map or card as a file of its own
    for i, recs in item.items():
        r = info.get(i)
        pdfs = [f[0] for f in r["f"] if f[1] == "original" and f[0].lower().endswith(".pdf")] if r else []
        if not 1 < len(pdfs) <= 15 or len({L.bare(g["title"]) for _, g in recs}) != 1:
            continue
        taken = {g["manual"].get("file") for _, g in recs}
        for f in pdfs:
            x = f not in taken and not re.search(r"[#%?/]", f) and L.extra(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", f[:-4]).replace("-", " - "))
            if x:
                system, game = recs[0]
                m = {"archive": i, "file": f, "lang": L.clean(f[:-4])[2] or game["manual"]["lang"]}
                if pages(r, f[:-4]):
                    m["pages"] = pages(r, f[:-4])
                add(system, x[0], f[:-4], game["title"], game.get("region", ""), m, game)
                n["beside its manual"] += 1

    for line in open(os.path.join(L.HERE, "scripts/import/tosec-pix.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        name = r["file"].split("/")[-1][:-4]
        system = L.TOSEC_SYS.get(r["system"])
        note = L.TOSEC_PART.search(name)
        x = note and system and L.extra(name, True)
        if not x:
            continue
        t, region, langs = L.clean(re.sub(r" \([\dx]{2,4}.*$", "", name))
        region = L.clean(name)[1]
        lang = re.search(r"\((JP|DE|FR|ES|IT)\)", name)
        lang = {"JP": "ja"}.get(lang[1], lang[1].lower()) if lang else "en"
        if any(y["title"] == t and y["kind"] == x[0] and y["system"] == system for y in found):
            n["TOSEC has it too"] += 1
            continue
        add(system, x[0], name, L.the(t), region or ("EU" if lang in ("de", "fr", "es", "it") else ""), {"archive": L.TOSEC, "pack": r["archive"], "file": r["file"], "lang": [lang]})

    used = collections.Counter()
    for row in sorted(found, key=lambda r: (r["system"], r["archive"], r.get("file", ""))):
        i = ("%s-%s%s" % (L.slug(row["title"])[:80].strip("-"), row["kind"], "-" + row["region"].lower() if row.get("region") else "-" + row["lang"][0] if row["lang"] != ["en"] else ""))
        used[row["system"], i] += 1
        row["id"] = i + ("-%d" % used[row["system"], i] if used[row["system"], i] > 1 else "")
    found.sort(key=lambda r: (r["system"], r["id"]))
    print(len(found), "extras", dict(n), "to ask for", len(ask))
    print(collections.Counter(r["kind"] for r in found).most_common())
    json.dump(ask, open(os.path.join(L.SRC, "extra-ids.json"), "w"))
    if "--write" in sys.argv:
        os.makedirs(os.path.join(L.HERE, "extras"), exist_ok=True)
        order = ["id", "kind", "system", "title", "game", "name", "region", "archive", "pack", "file", "pages", "lang"]
        body = '{"unseen": true, "extras": [\n' + ",\n".join(json.dumps({k: r[k] for k in order if k in r}, ensure_ascii=False) for r in found) + "\n]}\n"
        open(os.path.join(L.HERE, "extras", "all.json"), "w", encoding="utf-8").write(body)


if __name__ == "__main__":
    main()
