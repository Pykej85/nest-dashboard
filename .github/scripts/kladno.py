"""Stáhne iCal kalendář zápasů Rytířů Kladno a uloží ho jako data/kladno.json pro dashboard.

Spouští ho GitHub Actions (.github/workflows/kladno.yml). Soubor se přepíše jen když se zápasy změnily,
aby se stránka zbytečně nepřestavovala.
"""
import datetime
import json
import os
import re
import urllib.request

URL = "https://rytirikladno.cz/matches/1/ical"
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "data", "kladno.json")


def unescape(s: str) -> str:
    return s.replace("\\n", "\n").replace("\\N", "\n").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\")


def parse(raw: str) -> list:
    raw = re.sub(r"\r?\n[ \t]", "", raw)  # rozbalit zalomené řádky (RFC 5545)
    matches = []
    for ev in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", raw, re.S):
        f = {}
        for line in ev.strip().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                f[k.split(";")[0].upper()] = unescape(v.strip())
        m = re.match(r"(\d{8})T(\d{6})(Z?)", f.get("DTSTART", ""))
        if not m:
            continue
        dt = datetime.datetime.strptime(m[1] + m[2], "%Y%m%d%H%M%S")
        start = dt.strftime("%Y-%m-%dT%H:%M:%S") + ("Z" if m[3] else "")  # bez Z = místní čas Prahy
        desc = [d.strip() for d in f.get("DESCRIPTION", "").split("\n") if d.strip()]
        comp = desc[1] if len(desc) > 1 else (desc[0] if desc else "")
        comp = re.sub(r"\s*\d{4}\s*[-/]\s*\d{2,4}", "", comp).replace("Tipsport extraliga", "Extraliga").strip()
        rnd = next((d for d in desc if "kolo" in d.lower()), "")
        matches.append({
            "start": start,
            "summary": f.get("SUMMARY", ""),
            "location": f.get("LOCATION", ""),
            "competition": comp,
            "round": rnd,
        })
    matches.sort(key=lambda x: x["start"])
    return matches


def main() -> None:
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (nest-dashboard; +github.com)"})
    raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    matches = parse(raw)
    if not matches:
        raise SystemExit("Kalendář neobsahuje žádné zápasy – nechávám starý soubor.")

    try:
        with open(OUT, encoding="utf-8") as fh:
            if json.load(fh).get("matches") == matches:
                print("Beze změny.")
                return
    except (FileNotFoundError, ValueError):
        pass

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    data = {
        "source": URL,
        "updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "matches": matches,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    print(f"Uloženo {len(matches)} zápasů.")


if __name__ == "__main__":
    main()
