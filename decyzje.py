"""Decyzje prezydenta ogłaszane w Monitorze Polskim (postanowienia), z API ELI Sejmu.

Źródło: https://api.sejm.gov.pl/eli/acts/search?publisher=MP&type=Postanowienie&year=RRRR
Zostawiamy tylko akty, których wydawcą (releasedBy) jest Prezydent RP. Kategorie to proste
dopasowanie słów w tytule aktu; wszystko, co nie pasuje, trafia do „inne”."""
import re
from datetime import date

ELI = "https://api.sejm.gov.pl/eli"
CATS = [
    ("dyplomacja", "Dyplomacja", ("ambasador", "przedstawiciel", "konsul")),
    ("rzad", "Rząd", ("rady ministrów", "ministra", "wiceprezesa", "prezesa rady")),
    ("wojsko", "Wojsko", ("sił zbrojnych", "kontyngent", "generał", "admirał", "stopni", "obrony")),
    ("sedziowie", "Sędziowie", ("sędzi", "sądu", "asesor")),
    ("odznaczenia", "Odznaczenia", ("order", "odznacz", "krzyż", "medal")),
]


def category(title):
    t = (title or "").lower()
    for key, _, words in CATS:
        if any(w in t for w in words):
            return key
    return "inne"


def short(title):
    """„Postanowienie Prezydenta RP z dnia … w sprawie X” → „W sprawie X”."""
    t = re.sub(r"\s+", " ", title or "").strip()
    m = re.search(r"\b((?:w sprawie|o)\s+.*)$", t)
    t = m.group(1) if m and t.lower().startswith("postanowienie") else t
    return t[:1].upper() + t[1:]


def collect(api, log, years=None, page=200):
    years = years or [date.today().year, date.today().year - 1]
    out = []
    for y in years:
        off = 0
        while True:
            d = api(f"{ELI}/acts/search?publisher=MP&year={y}&type=Postanowienie&limit={page}&offset={off}", {}) or {}
            items = d.get("items") or []
            for a in items:
                if not any("PREZYDENT" in (r or "").upper() for r in a.get("releasedBy") or []):
                    continue
                out.append({"address": a.get("address", ""), "pos": a.get("pos"), "year": a.get("year", y),
                            "title": a.get("title", ""), "date": a.get("announcementDate") or a.get("promulgation"),
                            "published": a.get("promulgation"), "cat": category(a.get("title"))})
            off += len(items)
            if not items or off >= (d.get("totalCount") or 0):
                break
    out.sort(key=lambda a: (a["date"] or "", a["pos"] or 0), reverse=True)
    log(f"Decyzje prezydenta (Monitor Polski): {len(out)}")
    return out


def link(a):
    return f"https://isap.sejm.gov.pl/isap.nsf/DocDetails.xsp?id={a['address']}"


def board(acts, e, num, pdate, limit=10):
    if not acts:
        return ""
    y = acts[0]["date"][:4] if acts[0].get("date") else str(date.today().year)
    cur = [a for a in acts if (a["date"] or "").startswith(y)]
    cnt = {k: sum(1 for a in cur if a["cat"] == k) for k, _, _ in CATS}
    cnt["inne"] = sum(1 for a in cur if a["cat"] == "inne")
    names = {k: n for k, n, _ in CATS} | {"inne": "Inne"}
    chips = "".join(f'<li><b>{num(v)}</b><span>{names[k]}</span></li>' for k, v in cnt.items() if v)
    rows = "".join(
        f'<li><span class="pill o">{names[a["cat"]]}</span><a href="{link(a)}">{e(short(a["title"]))}</a>'
        f'<small>{pdate(a["date"])} · M.P. {a["year"]} poz. {a["pos"]}</small></li>' for a in acts[:limit])
    return f"""<article class="board wide" id="tablica-decyzje">
  <header><h3>Decyzje prezydenta w Monitorze Polskim</h3><span class="tag">{num(len(cur))} w {y} r.</span></header>
  <ul class="dcats">{chips}</ul>
  <ol class="dlist">{rows}</ol>
  <p class="bnote">Postanowienia Prezydenta RP ogłoszone w Monitorze Polskim, z <a href="{ELI}/acts/search?publisher=MP&amp;type=Postanowienie&amp;year={y}">API ELI Sejmu</a>. Kategorie przypisujemy według słów w tytule aktu. Data to dzień wydania postanowienia. Nie wszystkie decyzje prezydenta są ogłaszane w Monitorze Polskim (np. ułaskawienia nie są).</p>
</article>"""
