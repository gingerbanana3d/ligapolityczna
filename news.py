"""Gorące nagłówki: tytuły z kanałów RSS portali + aktualności Kancelarii Prezydenta.

Pokazujemy tylko tytuł, źródło, godzinę i link do oryginału (bez treści artykułów).
Moduł działa samodzielnie: `python3 news.py KATALOG_STRONY` pobiera świeże nagłówki
i podmienia je w gotowej stronie (index.html, prezydent.html, naglowki.html).
Dzięki temu nagłówki można odświeżać co 2 godziny bez pełnej budowy (30 min).
"""
import html as htmlmod
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

UA = "Mozilla/5.0 (compatible; LigaPolityczna/1.0; serwis non profit; +https://github.com/gingerbanana3d/ligapolityczna)"
PL_TZ = timezone(timedelta(hours=1))  # czas polski zimą; latem różnica 1 h nie zmienia sensu listy

# Portale z publicznymi kanałami RSS (sprawdzone 06.12.2026). Dobór z różnych stron sceny medialnej.
FEEDS = [
    ("Polsat News", "https://www.polsatnews.pl/rss/polska.xml"),
    ("RMF24", "https://www.rmf24.pl/fakty/polityka/feed"),
    ("Rzeczpospolita", "https://www.rp.pl/rss_main"),
    ("Onet", "https://wiadomosci.onet.pl/kraj.feed"),
    ("Wirtualna Polska", "https://wiadomosci.wp.pl/rss.xml"),
    ("Gazeta.pl", "https://rss.gazeta.pl/pub/rss/wiadomosci.xml"),
    ("Niezalezna.pl", "https://niezalezna.pl/feed"),
    ("OKO.press", "https://oko.press/feed"),
]
PREZ = "https://www.prezydent.pl"
PREZ_LISTS = [("aktualności", "/aktualnosci/wydarzenia"), ("weto", "/prawo/ustawy-zawetowane"), ("podpis", "/prawo/ustawy-podpisane")]

POLITICAL = re.compile(
    r"sejm|senat|prezydent|premier|minist|rząd|rzad|posł|posel|poseł|senator|ustaw|weto|wet[oa]|wybor|sondaż|sondaz|"
    r"partii|partia|parti[ię]|koalicj|opozycj|polity|klub|PiS\b|\bKO\b|Lewic|PSL|Polska 2050|Konfederac|Razem|Rozw[óo]j Plus|"
    r"Tusk|Kaczyńsk|Nawrock|Duda|Morawieck|Hołown|Czarzast|Kosiniak|Trzaskowsk|Bosak|Mentzen|Braun|Zandberg|Sikorsk|Ziobr|"
    r"KRS|Trybunał|TK\b|NIK\b|IPN|budżet|referend|europos|UE\b|Bruksel|NATO", re.I)


def log(msg):
    print(f"[nagłówki] {msg}", flush=True)


def get(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/html;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def clean(s):
    s = re.sub(r"<!\[CDATA\[|\]\]>", "", s or "")
    s = htmlmod.unescape(re.sub(r"<[^>]+>", "", s))
    return re.sub(r"\s+", " ", s).strip()


def when(s):
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except Exception:
        try:
            d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except Exception:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)


def parse_feed(raw):
    out = []
    try:
        root = ET.fromstring(raw)
        items = root.findall(".//item")
        for it in items:
            out.append((it.findtext("title"), it.findtext("link"), it.findtext("pubDate") or it.findtext("{http://purl.org/dc/elements/1.1/}date")))
        if not items:
            A = "{http://www.w3.org/2005/Atom}"
            for it in root.findall(f".//{A}entry"):
                ln = it.find(f"{A}link")
                out.append((it.findtext(f"{A}title"), ln.get("href") if ln is not None else "", it.findtext(f"{A}updated")))
    except ET.ParseError:
        pass
    if not out:  # np. RSS 1.0 (RDF) z przestrzenią nazw albo drobne błędy XML
        txt = raw.decode("utf-8", "replace")
        for it in re.findall(r"<item[\s>].*?</item>", txt, re.S):
            f = lambda tag: (re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", it, re.S) or [None, ""])[1]
            out.append((f("title"), f("link"), f("pubDate")))
    res = []
    for t, l, d in out:
        t, l = clean(t), clean(l)
        if t and l.startswith("http"):
            res.append({"t": t, "u": l, "d": when(d)})
    return res


def one_feed(src):
    name, url = src
    try:
        items = parse_feed(get(url))
    except Exception as ex:
        log(f"{name}: błąd {type(ex).__name__}: {ex}")
        return name, []
    now = datetime.now(timezone.utc)
    fresh = [i for i in items if i["d"] and now - i["d"] < timedelta(hours=36)] or items[:15]
    pol = [i for i in fresh if POLITICAL.search(i["t"])]
    pick = (pol if len(pol) >= 3 else fresh)[:6]
    log(f"{name}: {len(items)} pozycji, politycznych {len(pol)}, biorę {len(pick)}")
    return name, [{"t": i["t"], "u": i["u"], "d": i["d"].isoformat() if i["d"] else None} for i in pick]


def president_list(path):
    """Lista wpisów z prezydent.pl (robots.txt zabrania tylko /ajax i /api)."""
    h = get(PREZ + path, timeout=20).decode("utf-8", "replace")
    out = []
    for blk in re.findall(r'<div class="articles-item[ "].*?articles-item__date[^>]*>\s*[^<]*<', h, re.S):
        m = re.search(r'<h2>\s*<a href="([^"]+)"[^>]*>(.*?)</a>', blk, re.S) or \
            re.search(r'<a href="(/[^"]+,\d+)"[^>]*title="([^"]+)"', blk, re.S)
        d = re.search(r'articles-item__date[^>]*>\s*(\d{2})\.(\d{2})\.(\d{4})', blk)
        if not m:
            continue
        u = m.group(1) if m.group(1).startswith("http") else PREZ + m.group(1)
        out.append({"t": clean(m.group(2)), "u": u, "d": f"{d.group(3)}-{d.group(2)}-{d.group(1)}" if d else None})
    seen, res = set(), []
    for i in out:
        if i["u"] not in seen:
            seen.add(i["u"])
            res.append(i)
    return res


def collect():
    data = {"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "portals": [], "president": {}}
    with ThreadPoolExecutor(6) as ex:
        for name, items in ex.map(one_feed, FEEDS):
            if items:
                data["portals"].append({"name": name, "items": items})
    for key, path in PREZ_LISTS:
        try:
            data["president"][key] = president_list(path)[:8]
            log(f"prezydent.pl {key}: {len(data['president'][key])}")
        except Exception as ex:
            log(f"prezydent.pl {key}: błąd {type(ex).__name__}: {ex}")
    return data


# --- kto jest w nagłówkach -------------------------------------------------

# końcówki odmiany nazwisk (bez dowolnych liter, żeby "Jaros" nie łapało "Jarosław")
ENDINGS = "|".join(sorted(["", "a", "y", "i", "u", "e", "ie", "zie", "ą", "ę", "o", "owi", "em", "iem", "ego", "emu", "im", "ym",
                           "ach", "ów", "om", "ami", "owie", "ów"], key=len, reverse=True))


def stem(surname):
    s = surname.split("-")[-1]
    for suf in ("ski", "ska", "cki", "cka", "dzki", "dzka"):
        if s.endswith(suf) and len(s) > 5:
            return s[:-1]          # Kaczyński -> Kaczyńsk (Kaczyńskiego, Kaczyńskim)
    if len(s) > 4 and s[-1] in "aeiouy":
        return s[:-1]              # Hołownia -> Hołowni, Duda -> Dud
    return s                       # Tusk -> Tusk(a)


def mentions(data, people):
    """people: [{"n": imię i nazwisko, "s": nazwisko, "u": link, "k": izba}]. Zwraca listę wg liczby portali."""
    heads = [(p["name"], i["t"]) for p in data["portals"] for i in p["items"]]
    by_surname = {}
    for p in people:
        by_surname.setdefault(p["s"], []).append(p)
    for s, ps in by_surname.items():  # znane osoby spoza parlamentu mają pierwszeństwo (np. Andrzej Duda)
        if any(p.get("k") == "Prezydent" for p in ps):
            by_surname[s] = [p for p in ps if p.get("k") == "Prezydent"]
    res = []
    for s, ps in by_surname.items():
        st = stem(s)
        if len(st) < 4:
            continue
        rx = re.compile(rf"(?<![\w]){re.escape(st)}(?:{ENDINGS})(?![\w])")
        hit = [(src, t) for src, t in heads if rx.search(t)]
        if hit:
            portals = sorted({src for src, _ in hit})
            res.append({"s": s, "people": ps, "count": len(hit), "portals": portals, "ex": hit[0][1]})
    res.sort(key=lambda r: (-len(r["portals"]), -r["count"], r["s"]))
    return res[:5]


# --- HTML ------------------------------------------------------------------

def e(s):
    return htmlmod.escape(str(s if s is not None else ""), quote=True)


def hhmm(iso):
    if not iso:
        return ""
    try:
        d = datetime.fromisoformat(iso)
    except Exception:
        return ""
    if len(iso) == 10:
        return f"{iso[8:10]}.{iso[5:7]}"
    d = d.astimezone(PL_TZ)
    return d.strftime("%H:%M") if (datetime.now(PL_TZ).date() == d.date()) else d.strftime("%d.%m %H:%M")


def stamp(data):
    try:
        return datetime.fromisoformat(data["updated"]).astimezone(PL_TZ).strftime("%d.%m.%Y, %H:%M")
    except Exception:
        return ""


def link(i, extra=""):
    return f'<a href="{e(i["u"])}" rel="noopener nofollow" target="_blank">{e(i["t"])}</a>{extra}'


def hot_html(hot, up):
    if not hot:
        return ""
    rows = []
    for n, h in enumerate(hot, 1):
        p = h["people"][0]
        who = f'<a href="{up}{e(p["u"])}">{e(p["n"])}</a>' if len(h["people"]) == 1 else e(h["s"]) + f' <small>({len(h["people"])} osoby o tym nazwisku)</small>'
        rows.append(f'<li class="br"><span class="pos">{n}</span><span class="nm">{who}<small>{e(", ".join(h["portals"]))}</small></span>'
                    f'<span class="val">{len(h["portals"])} portal{"e" if 2 <= len(h["portals"]) <= 4 else "i" if len(h["portals"]) > 4 else ""}</span></li>')
    return f'<div class="hot"><h4>Kto jest dziś w nagłówkach</h4><ol class="rows">{"".join(rows)}</ol><p class="fine">Liczymy portale, w których nazwisko pojawia się w tytułach. Dopasowanie po nazwisku, więc możliwe są pomyłki przy popularnych nazwiskach.</p></div>'


def board(data, hot, up="", limit=3):
    if not data or not data.get("portals"):
        return ""
    cols = "".join(
        f'<div class="nsrc"><h4>{e(p["name"])}</h4><ul>' +
        "".join(f'<li>{link(i)}<time>{hhmm(i["d"])}</time></li>' for i in p["items"][:limit]) + "</ul></div>"
        for p in data["portals"])
    return f"""<article class="board wide news" id="tablica-naglowki">
  <header><h3>Gorące nagłówki</h3><span class="tag">odświeżane co 2 godziny · {e(stamp(data))}</span></header>
  {hot_html(hot, up)}
  <details class="nfold"><summary>Pokaż nagłówki z {len(data["portals"])} portali ▾</summary>
  <div class="ngrid">{cols}</div>
  </details>
  <p class="more"><a href="{up}naglowki.html">Wszystkie nagłówki →</a></p>
  <p class="fine">Tytuły i linki z publicznych kanałów RSS portali. Treść artykułów jest u wydawców, klikając przechodzisz na ich strony.</p>
</article>"""


def page_body(data, hot):
    if not data:
        return "<section class='band'><h1>Gorące nagłówki</h1><p>Brak danych.</p></section>"
    cols = "".join(
        f'<section class="band"><h2>{e(p["name"])}</h2><ul class="nlist">' +
        "".join(f'<li>{link(i)}<time>{hhmm(i["d"])}</time></li>' for i in p["items"]) + "</ul></section>"
        for p in data["portals"])
    pz = president_html(data, "")
    return f"""<section class="hero small"><p class="kicker">Stan na {e(stamp(data))}</p><h1>Gorące nagłówki</h1>
<p class="lead">Najnowsze tytuły z polityki z kilku portali o różnych profilach, w jednym miejscu. Pokazujemy tylko tytuły i linki, artykuły czytasz u wydawcy.</p></section>
<section class="boards">{('<article class="board wide">' + hot_html(hot, '') + '</article>') if hot else ''}</section>
{cols}
{pz}
<section class="band"><p class="fine">Źródła: kanały RSS portali {e(", ".join(p["name"] for p in data["portals"]))} oraz strona prezydent.pl. Wybieramy wpisy z ostatnich 36 godzin, w których tytule występują słowa związane z polityką. Kolejność portali nie oznacza żadnej oceny.</p></section>"""


def president_html(data, up=""):
    pr = (data or {}).get("president") or {}
    if not any(pr.values()):
        return ""
    lab = {"aktualności": "Aktualności Kancelarii", "weto": "Ustawy zawetowane (komunikaty)", "podpis": "Ustawy podpisane (komunikaty)"}
    cols = "".join(f'<div class="nsrc"><h4>{lab[k]}</h4><ul>' + "".join(f'<li>{link(i)}<time>{hhmm(i["d"])}</time></li>' for i in v[:5]) + "</ul></div>"
                   for k, v in pr.items() if v)
    return f"""<article class="board wide news" id="kancelaria">
  <header><h3>Z Kancelarii Prezydenta</h3><span class="tag">prezydent.pl · {e(stamp(data))}</span></header>
  <div class="ngrid">{cols}</div>
  <p class="fine">Tytuły i linki ze strony <a href="https://www.prezydent.pl/">prezydent.pl</a>.</p>
</article>"""


MARK = re.compile(r"<!--NEWS:(\w+)-->.*?<!--/NEWS:\1-->", re.S)


def slot(name, inner):
    return f"<!--NEWS:{name}-->{inner}<!--/NEWS:{name}-->"


def inject(site, data, page_fn=None):
    """Wstawia nagłówki w gotową stronę. page_fn(title, body) buduje pełną stronę (z build.py);
    bez niej korzystamy z szablonu naglowki.html, który zostawiła pełna budowa."""
    site = Path(site)
    people = []
    pf = site / "osoby.json"
    if pf.exists():
        people = json.loads(pf.read_text(encoding="utf-8"))
    hot = mentions(data, people) if data else []
    frag = {"index": board(data, hot, ""), "senat": board(data, hot, "../"), "prezydent": president_html(data, "")}
    for f in [site / "index.html", site / "senat" / "index.html", site / "prezydent.html"]:
        if f.exists():
            t = f.read_text(encoding="utf-8")
            t = MARK.sub(lambda m: slot(m.group(1), frag.get(m.group(1), "")), t)
            f.write_text(t, encoding="utf-8")
    body = slot("page", page_body(data, hot))
    np = site / "naglowki.html"
    if page_fn:
        np.write_text(page_fn("Gorące nagłówki", body), encoding="utf-8")
    elif np.exists():
        t = np.read_text(encoding="utf-8")
        np.write_text(MARK.sub(lambda m: body if m.group(1) == "page" else m.group(0), t), encoding="utf-8")
    (site / "naglowki.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return hot


def load_or_collect():
    fx = os.environ.get("NEWS_FIXTURE")
    if fx:
        return json.loads(Path(fx).read_text(encoding="utf-8"))
    return collect()


if __name__ == "__main__":
    site = sys.argv[1] if len(sys.argv) > 1 else "_site"
    d = load_or_collect()
    if not d.get("portals"):
        log("Brak nagłówków, zostawiam stronę bez zmian.")
        sys.exit(0)
    hot = inject(site, d)
    log(f"Gotowe: {sum(len(p['items']) for p in d['portals'])} nagłówków z {len(d['portals'])} portali; w nagłówkach: {[h['s'] for h in hot]}")
