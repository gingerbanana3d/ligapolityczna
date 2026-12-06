#!/usr/bin/env python3
"""
Buduje statyczną wersję serwisu "Poseł na widoku" do katalogu _site/
na podstawie publicznego API Sejmu (https://api.sejm.gov.pl).

Uruchamiane codziennie przez GitHub Actions (.github/workflows/pages.yml).
Lokalnie:  python3 build.py
Test bez sieci:  SEJM_FIXTURES=tests/fixtures python3 build.py
Tylko stdlib, Python 3.9+.
"""
import json, os, re, shutil, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from html import escape
from pathlib import Path

SITE_NAME = os.environ.get("SITE_NAME", "Poseł na widoku")
TERM = int(os.environ.get("SEJM_TERM", "10"))
API = f"https://api.sejm.gov.pl/sejm/term{TERM}"
FIXTURES = os.environ.get("SEJM_FIXTURES", "")
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
WORKERS = int(os.environ.get("WORKERS", "8"))
T0 = time.time()

def log(msg):
    print(f"[{time.time() - T0:6.0f}s] {msg}", flush=True)


UA = "PoselNaWidoku/1.0 (serwis non profit; github.com/gingerbanana3d/posel-na-widoku)"


# ---------- pobieranie ----------

def fetch_bytes(path, retries=2, timeout=25):
    if FIXTURES:
        name = re.sub(r"[^a-zA-Z0-9]+", "_", path).strip("_") + ".json"
        f = Path(FIXTURES) / name
        return f.read_bytes() if f.exists() else None
    req = urllib.request.Request(API + path, headers={"User-Agent": UA, "Accept": "application/json"})
    for i in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            log(f"HTTP {e.code} dla {path} (próba {i + 1})")
            time.sleep(3 * (i + 1))
        except Exception as e:
            log(f"Błąd {type(e).__name__} dla {path} (próba {i + 1}): {e}")
            time.sleep(3 * (i + 1))
    return None


def api(path, default=None):
    raw = fetch_bytes(path)
    if raw is None:
        return default
    try:
        return json.loads(raw)
    except ValueError:
        return default


def all_pages(path, page=500):
    out, off = [], 0
    sep = "&" if "?" in path else "?"
    while True:
        chunk = api(f"{path}{sep}limit={page}&offset={off}", [])
        if not chunk:
            break
        out.extend(chunk)
        if len(chunk) < page:
            break
        off += page
        log(f"  {path}: {len(out)}")
    return out


# ---------- formatowanie ----------

def e(s):
    return escape("" if s is None else str(s), quote=True)

def num(n, d=0):
    s = f"{n:,.{d}f}".replace(",", " ").replace(".", ",")
    return s

def pdate(d):
    if not d:
        return ""
    try:
        return datetime.strptime(d[:10], "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return e(d)

def fold(s):
    s = (s or "").lower()
    return s.translate(str.maketrans("ąćęłńóśźż", "acelnoszz"))

def profile_url(mid):
    return f"https://www.sejm.gov.pl/Sejm{TERM}.nsf/posel.xsp?id={int(mid):03d}&type=A"


# ---------- dane ----------

def vote_stats(rows):
    if not rows:
        return None
    t = sum(r.get("numVotings", 0) for r in rows)
    v = sum(r.get("numVoted", 0) for r in rows)
    m = sum(r.get("numMissed", 0) for r in rows)
    ex = sum(r.get("numMissed", 0) for r in rows if r.get("absenceExcuse"))
    days = sorted([r for r in rows if r.get("numMissed", 0) > 0 and r.get("numVoted", 0) == 0],
                  key=lambda r: r.get("date", ""), reverse=True)
    return {"total": t, "voted": v, "missed": m, "excused": ex,
            "pct": 100 * v / t if t else 0.0, "absent_days": days,
            "first": rows[0].get("date"), "last": rows[-1].get("date")}


def collect():
    log(f"Start, API: {API}")
    mps = api("/MP", [])
    if not mps:
        sys.exit("Nie udało się pobrać listy posłów z API Sejmu.")
    log(f"Posłów: {len(mps)}")

    done = [0]
    def one(m):
        r = vote_stats(api(f"/MP/{m['id']}/votings/stats", []))
        done[0] += 1
        if done[0] % 50 == 0:
            log(f"  głosowania: {done[0]}/{len(mps)}")
        return m["id"], r
    with ThreadPoolExecutor(WORKERS) as ex:
        stats = dict(ex.map(one, mps))
    log("Głosowania pobrane")

    committees = api("/committees", []) or []
    coms = {}
    for c in committees:
        for mem in c.get("members") or []:
            coms.setdefault(int(mem.get("id", 0)), []).append({
                "code": c.get("code"), "name": c.get("name"), "function": mem.get("function"),
                "join": mem.get("joinDate"), "leave": mem.get("leaveDate")})

    def by_author(items):
        res = {}
        for it in items:
            for a in it.get("from") or []:
                try:
                    res.setdefault(int(a), []).append(it)
                except ValueError:
                    pass
        for lst in res.values():
            lst.sort(key=lambda x: x.get("sentDate") or "", reverse=True)
        return res

    log("Pobieram interpelacje i zapytania")
    inter = all_pages("/interpellations")
    quest = all_pages("/writtenQuestions")
    log(f"Interpelacji: {len(inter)}, zapytań: {len(quest)}")
    return mps, stats, coms, by_author(inter), by_author(quest)


def averages(mps, stats, inter):
    per = {m["id"]: stats[m["id"]]["pct"] for m in mps if stats.get(m["id"]) and stats[m["id"]]["total"] > 0}
    club = {}
    for m in mps:
        if m["id"] in per and m.get("club"):
            club.setdefault(m["club"], []).append(per[m["id"]])
    ranked = sorted(per.values(), reverse=True)
    rank = {mid: 1 + sum(1 for x in ranked if x > p + 1e-9) for mid, p in per.items()}
    return {
        "mean": sum(per.values()) / len(per) if per else None,
        "club": {c: sum(v) / len(v) for c, v in club.items()},
        "rank": rank, "n": len(per),
        "inter_mean": (sum(len(inter.get(mid, [])) for mid in per) / len(per)) if per else None,
    }


# ---------- szablony ----------

def page(title, body, depth=0, desc=""):
    up = "../" * depth
    desc = desc or "Sprawdź, jak pracuje Twój poseł: głosowania, komisje, interpelacje i oświadczenia majątkowe. Dane z oficjalnego API Sejmu."
    return f"""<!DOCTYPE html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} · {e(SITE_NAME)}</title>
<meta name="description" content="{e(desc)}">
<link rel="stylesheet" href="{up}assets/style.css">
</head>
<body>
<header class="top">
  <a class="brand" href="{up}index.html"><span class="mark" aria-hidden="true"></span>{e(SITE_NAME)}</a>
  <nav><a href="{up}index.html">Szukaj posła</a> <a href="{up}o-serwisie.html">O serwisie</a></nav>
</header>
<main>
{body}
</main>
<footer class="foot">
  <p>{e(SITE_NAME)} to darmowy serwis non profit. Dane pochodzą z <a href="https://api.sejm.gov.pl/">oficjalnego API Sejmu RP</a> i stron <a href="https://www.sejm.gov.pl/">sejm.gov.pl</a>, aktualizacja: {date.today().strftime('%d.%m.%Y')}. Serwis nie jest powiązany z Kancelarią Sejmu ani z żadną partią.</p>
  <p><a href="{up}o-serwisie.html">Jak liczymy</a> · <a href="https://github.com/gingerbanana3d/posel-na-widoku">Kod źródłowy</a></p>
</footer>
</body>
</html>
"""


def photo_tag(mid, has_photo, up, w, h, cls=""):
    src = f"{up}img/{mid}.jpg" if has_photo else f"{up}assets/brak-zdjecia.svg"
    return f'<img{cls} src="{src}" alt="" width="{w}" height="{h}" loading="lazy">'


def render_index(mps, avg, photos):
    active = sorted([m for m in mps if m.get("active")], key=lambda m: (fold(m["lastName"]), fold(m["firstName"])))
    former = sorted([m for m in mps if not m.get("active")], key=lambda m: (fold(m["lastName"]), fold(m["firstName"])))

    def item(m):
        key = fold(f"{m['firstName']} {m['lastName']} {m['lastName']} {m['firstName']} {m.get('districtName','')} {m.get('club','')}")
        return (f'<li data-k="{e(key)}"><a href="posel/{m["id"]}.html">'
                f'{photo_tag(m["id"], m["id"] in photos, "", 56, 70)}'
                f'<span><strong>{e(m["firstName"])} {e(m["lastName"])}</strong>'
                f'<small>{e(m.get("club",""))} · okręg {e(m.get("districtNum",""))} {e(m.get("districtName",""))}'
                f'{" · mandat wygasł" if not m.get("active") else ""}</small></span></a></li>')

    mean = f'<p class="note">Średni udział posłów w głosowaniach w {TERM}. kadencji: <strong>{num(avg["mean"],1)}%</strong>.</p>' if avg["mean"] else ""
    body = f"""<section class="hero">
  <h1>Jak pracuje Twój poseł?</h1>
  <p class="lead">Wpisz nazwisko, miasto okręgu albo klub i zobacz udział w głosowaniach, komisje, interpelacje i oświadczenia majątkowe. Wszystko z oficjalnych danych Sejmu, bez komentarza politycznego.</p>
  <form class="bigsearch" role="search" onsubmit="return false">
    <input id="q" type="search" placeholder="np. Kowalski, Kraków" aria-label="Szukaj posła" autocomplete="off" autofocus>
  </form>
  {mean}
</section>
<section class="results">
  <h2 id="cnt">Posłowie {TERM}. kadencji ({len(active)})</h2>
  <p id="none" class="note" hidden>Nie znaleziono posła. Sprawdź pisownię albo wpisz samo nazwisko.</p>
  <ul class="cards" id="list">{''.join(item(m) for m in active)}</ul>
  {('<details><summary>Byli posłowie tej kadencji (' + str(len(former)) + ')</summary><ul class="cards" id="former">' + ''.join(item(m) for m in former) + '</ul></details>') if former else ''}
</section>
<script>
{{
  const q = document.getElementById('q'), items = [...document.querySelectorAll('.cards li')];
  const none = document.getElementById('none'), cnt = document.getElementById('cnt'), base = cnt.textContent;
  const fold = s => s.toLowerCase().replace(/[ąćęłńóśźż]/g, c => ({{'ą':'a','ć':'c','ę':'e','ł':'l','ń':'n','ó':'o','ś':'s','ź':'z','ż':'z'}})[c]);
  const run = () => {{
    const t = fold(q.value.trim()).split(/\\s+/).filter(Boolean); let n = 0;
    for (const li of items) {{ const ok = t.every(w => li.dataset.k.includes(w)); li.hidden = !ok; if (ok) n++; }}
    none.hidden = n > 0; cnt.textContent = t.length ? 'Znalezieni posłowie (' + n + ')' : base;
    const det = document.querySelector('details'); if (det && t.length) det.open = !!document.querySelector('#former li:not([hidden])');
  }};
  q.addEventListener('input', run);
  q.addEventListener('keydown', ev => {{ if (ev.key === 'Enter') {{ const v = items.filter(li => !li.hidden); if (v.length === 1) location.href = v[0].querySelector('a').href; }} }});
}}
</script>"""
    return page("Sprawdź swojego posła", body)


def render_mp(m, vs, avg, coms, inter, quest, has_photo):
    mid = m["id"]
    name = f'{m["firstName"]} {m["lastName"]}'
    up = "../"
    parts = []
    inactive = ""
    if not m.get("active"):
        inactive = '<p class="warn">Mandat wygasł' + (f': {e(m.get("inactiveCause"))}' if m.get("inactiveCause") else "") + \
                   (f' ({e(m.get("waiverDesc"))})' if m.get("waiverDesc") else "") + '.</p>'
    votes = f' · w wyborach zdobył(a) {num(m["numberOfVotes"])} głosów' if m.get("numberOfVotes") else ""
    prof = f' · {e(m["profession"])}' if m.get("profession") else ""
    parts.append(f"""<section class="band mp">
  {photo_tag(mid, has_photo, up, 112, 140, ' class="portrait"')}
  <div>
    <h1>{e(name)}</h1>
    <p class="meta">{e(m.get("club",""))} · okręg nr {e(m.get("districtNum",""))} ({e(m.get("districtName",""))}), woj. {e(m.get("voivodeship",""))}</p>
    <p class="meta">{('Ślubowanie ' + pdate(m.get("oathDate"))) if m.get("oathDate") else ''}{votes}{prof}</p>
    {inactive}
  </div>
</section>
<nav class="jump scroll"><a href="#glosowania">Głosowania</a><a href="#komisje">Komisje</a><a href="#interpelacje">Interpelacje</a><a href="#zapytania">Zapytania</a><a href="#majatek">Oświadczenia majątkowe</a></nav>""")

    # Głosowania
    if not vs or not vs["total"]:
        g = "<p>Brak danych o głosowaniach.</p>"
    else:
        rank = avg["rank"].get(mid)
        kp = f"""<div class="kpis">
    <div class="kpi big"><span class="v">{num(vs["pct"],1)}%</span><span class="l">głosowań z udziałem posła ({num(vs["voted"])} z {num(vs["total"])})</span></div>
    <div class="kpi"><span class="v">{num(vs["missed"])}</span><span class="l">opuszczonych głosowań, w tym {num(vs["excused"])} z usprawiedliwieniem</span></div>
    {f'<div class="kpi"><span class="v">{rank}.</span><span class="l">miejsce na {avg["n"]} posłów pod względem frekwencji</span></div>' if rank else ''}
  </div>"""
        rows = [(m["lastName"], vs["pct"], "me")]
        if avg["mean"]:
            rows.append(("Średnia Sejmu", avg["mean"], "avg"))
        if m.get("club") in avg["club"]:
            rows.append((f'Średnia klubu {m["club"]}', avg["club"][m["club"]], "avg"))
        bars = '<div class="bars" role="img" aria-label="Porównanie frekwencji posła ze średnią">' + "".join(
            f'<div class="row"><span class="lab">{e(l)}</span><span class="track"><span class="fill {c}" style="width:{p:.2f}%"></span></span><span class="num">{num(p,1)}%</span></div>'
            for l, p, c in rows) + "</div>"
        days = ""
        if vs["absent_days"]:
            trs = "".join(
                f'<tr><td data-l="Data">{pdate(d.get("date"))}</td><td data-l="Posiedzenie">{int(d.get("sitting",0))}</td>'
                f'<td data-l="Opuszczone" class="n">{int(d.get("numMissed",0))}</td><td data-l="Usprawiedl.">{"tak" if d.get("absenceExcuse") else "nie"}</td></tr>'
                for d in vs["absent_days"])
            days = (f'<details><summary>Dni, w których poseł nie oddał żadnego głosu ({len(vs["absent_days"])})</summary>'
                    f'<table class="stack"><thead><tr><th>Data</th><th>Posiedzenie</th><th>Opuszczone głosowania</th><th>Usprawiedliwienie</th></tr></thead><tbody>{trs}</tbody></table></details>')
        g = kp + bars + f'<p class="src">Okres: {pdate(vs["first"])} – {pdate(vs["last"])}. Liczone tylko dla dni, w których poseł sprawował mandat. Źródło: <a href="{e(API)}/MP/{mid}/votings/stats">API Sejmu, statystyki głosowań</a>.</p>' + days
    parts.append(f'<section class="band" id="glosowania"><h2>Udział w głosowaniach</h2>{g}</section>')

    # Komisje
    if coms:
        lis = "".join(
            f'<li><a href="https://www.sejm.gov.pl/Sejm{TERM}.nsf/agent.xsp?symbol=KOMISJAST&amp;NrKadencji={TERM}&amp;KodKom={e(c["code"])}">{e(c["name"])}</a>'
            f'<small>{(e(c["function"]) + " · ") if c.get("function") else ""}od {pdate(c.get("join"))}{(" do " + pdate(c["leave"])) if c.get("leave") else ""}</small></li>'
            for c in coms)
        k = f'<ul class="plain">{lis}</ul>'
    else:
        k = "<p>Poseł nie jest obecnie członkiem żadnej komisji sejmowej.</p>"
    parts.append(f'<section class="band" id="komisje"><h2>Komisje sejmowe</h2>{k}<p class="src">Sejm nie publikuje w otwartych danych list obecności posłów na posiedzeniach komisji, dlatego nie pokazujemy frekwencji w komisjach.</p></section>')

    # Interpelacje
    solo = sum(1 for i in inter if len(i.get("from") or []) == 1)
    years = {}
    for i in inter:
        y = (i.get("sentDate") or "")[:4]
        if y:
            years[y] = years.get(y, 0) + 1
    yhtml = '<p class="years">' + "".join(f"<span><b>{e(y)}</b> {n}</span>" for y, n in sorted(years.items())) + "</p>" if years else ""
    avg_kpi = f'<div class="kpi"><span class="v">{num(avg["inter_mean"])}</span><span class="l">średnio na posła w tej kadencji</span></div>' if avg["inter_mean"] is not None else ""
    last = "".join(
        f'<li><a href="{e(API)}/interpellations/{int(i["num"])}/body">{e(i.get("title") or ("Interpelacja nr " + str(i["num"])))}</a>'
        f'<small>{pdate(i.get("sentDate"))} · do: {e(", ".join(i.get("to") or []))}{(" · współautorów: " + str(len(i["from"]) - 1)) if len(i.get("from") or []) > 1 else ""}</small></li>'
        for i in inter[:8])
    parts.append(f"""<section class="band" id="interpelacje"><h2>Interpelacje</h2>
  <div class="kpis"><div class="kpi big"><span class="v">{num(len(inter))}</span><span class="l">interpelacji, w tym {num(solo)} złożonych samodzielnie</span></div>{avg_kpi}</div>
  {yhtml}
  <p class="src">Interpelacja to pisemne pytanie posła do rządu. Liczymy wszystkie, pod którymi poseł się podpisał, także wspólne z innymi posłami.</p>
  {('<h3>Ostatnie</h3><ul class="plain">' + last + '</ul>') if inter else ''}
</section>""")

    # Zapytania
    lastq = "".join(
        f'<li><a href="{e(API)}/writtenQuestions/{int(i["num"])}/body">{e(i.get("title") or ("Zapytanie nr " + str(i["num"])))}</a><small>{pdate(i.get("sentDate"))}</small></li>'
        for i in quest[:5])
    parts.append(f"""<section class="band" id="zapytania"><h2>Zapytania pisemne</h2>
  <div class="kpis"><div class="kpi big"><span class="v">{num(len(quest))}</span><span class="l">zapytań pisemnych</span></div></div>
  {('<ul class="plain">' + lastq + '</ul>') if quest else ''}
</section>""")

    parts.append(f"""<section class="band" id="majatek"><h2>Oświadczenia majątkowe</h2>
  <p>Posłowie składają oświadczenia majątkowe co roku, a Sejm publikuje je jako skany na stronie posła.</p>
  <p><a class="btn" href="{e(profile_url(mid))}">Otwórz oświadczenia na sejm.gov.pl</a></p>
  <p class="src">Na stronie posła wybierz zakładkę „Oświadczenia majątkowe”. Skany są dokumentem wiążącym. W kolejnej wersji serwisu planujemy pokazywać najważniejsze kwoty odczytane ze skanów.</p>
</section>
<section class="band muted"><h2>Czego tu nie ma</h2>
  <p>Liczby wystąpień na sali plenarnej i podpisów pod projektami ustaw nie pokazujemy, bo API Sejmu nie udostępnia ich w podziale na posłów. Nie da się też zmierzyć, czy poseł czytał projekty ustaw. Pośrednio świadczą o tym udział w debatach i praca w komisjach. Pełny profil posła jest na <a href="{e(profile_url(mid))}">sejm.gov.pl</a>.</p>
</section>""")

    desc = f'Aktywność posła {name} ({m.get("club","")}) w Sejmie {TERM}. kadencji: głosowania, komisje, interpelacje, oświadczenia majątkowe.'
    return page(name, "\n".join(parts), depth=1, desc=desc)


ABOUT = """<section class="band">
  <h1>O serwisie i jak liczymy</h1>
  <p>{site} to darmowy serwis non profit. Chcemy, żeby każdy mógł w minutę sprawdzić, jak pracuje jego poseł. Nie oceniamy posłów i nie komentujemy polityki. Pokazujemy liczby z oficjalnych źródeł i zawsze podajemy, skąd pochodzą.</p>
  <h2>Skąd są dane</h2>
  <ul>
    <li>Dane o posłach, głosowaniach, komisjach, interpelacjach i zapytaniach pochodzą z <a href="https://api.sejm.gov.pl/">publicznego API Sejmu RP</a>. Strona jest przebudowywana automatycznie raz na dobę.</li>
    <li>Oświadczenia majątkowe publikuje Sejm jako skany na stronie każdego posła. Linkujemy do oryginałów.</li>
  </ul>
  <h2>Jak liczymy</h2>
  <ul>
    <li><b>Udział w głosowaniach</b>: liczba głosowań, w których poseł oddał głos, podzielona przez liczbę wszystkich głosowań w dniach, w których sprawował mandat. Usprawiedliwienie nieobecności pokazujemy osobno i nie zmienia ono głównego wyniku.</li>
    <li><b>Średnia Sejmu i klubu</b>: średnia arytmetyczna wyników wszystkich posłów kadencji. Klub to klub, do którego poseł należy dziś.</li>
    <li><b>Interpelacje</b>: wszystkie, pod którymi poseł jest podpisany, także wspólne. Osobno podajemy, ile złożył samodzielnie.</li>
  </ul>
  <h2>Ograniczenia</h2>
  <p>Wysoka frekwencja czy dużo interpelacji nie mówią o jakości pracy posła. Sejm nie udostępnia w otwartych danych obecności na komisjach ani podpisów pod projektami ustaw w podziale na posłów, dlatego ich nie pokazujemy. Pracy w okręgu, spotkań z wyborcami i pracy w partii nie da się zmierzyć z tych danych.</p>
  <p>Serwis jest niezależny od Kancelarii Sejmu i partii politycznych. Kod źródłowy jest otwarty, a błędy można zgłaszać na <a href="https://github.com/gingerbanana3d/posel-na-widoku/issues">GitHubie</a>.</p>
</section>"""

NO_PHOTO = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 56 70"><rect width="56" height="70" fill="#e7e3dd"/><circle cx="28" cy="26" r="11" fill="#c9c2b8"/><path d="M8 70c2-16 11-24 20-24s18 8 20 24z" fill="#c9c2b8"/></svg>'


def main():
    mps, stats, coms, inter, quest = collect()
    avg = averages(mps, stats, inter)

    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "posel").mkdir(parents=True)
    (OUT / "img").mkdir()
    (OUT / "assets").mkdir()
    shutil.copy(ROOT / "static" / "style.css", OUT / "assets" / "style.css")
    (OUT / "assets" / "brak-zdjecia.svg").write_text(NO_PHOTO, encoding="utf-8")
    (OUT / ".nojekyll").write_text("")

    photos = set()
    def photo(m):
        if FIXTURES:
            return None
        try:
            req = urllib.request.Request(f'{API}/MP/{m["id"]}/photo-mini', headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read()
        except Exception:
            return None
        if raw and raw[:2] == b"\xff\xd8":
            (OUT / "img" / f'{m["id"]}.jpg').write_bytes(raw)
            return m["id"]
        return None
    with ThreadPoolExecutor(WORKERS) as ex:
        photos = {x for x in ex.map(photo, mps) if x}
    log(f"Zdjęć: {len(photos)}")

    (OUT / "index.html").write_text(render_index(mps, avg, photos), encoding="utf-8")
    (OUT / "o-serwisie.html").write_text(page("O serwisie i jak liczymy", ABOUT.format(site=e(SITE_NAME))), encoding="utf-8")
    for m in mps:
        mid = m["id"]
        html = render_mp(m, stats.get(mid), avg, coms.get(mid, []), inter.get(mid, []), quest.get(mid, []), mid in photos)
        (OUT / "posel" / f"{mid}.html").write_text(html, encoding="utf-8")

    summary = {"updated": date.today().isoformat(), "term": TERM, "mean_pct": avg["mean"], "club_mean": avg["club"],
               "mps": [{"id": m["id"], "name": f'{m["firstName"]} {m["lastName"]}', "club": m.get("club"),
                        "active": m.get("active"), "pct": round(stats[m["id"]]["pct"], 2) if stats.get(m["id"]) else None,
                        "interpellations": len(inter.get(m["id"], [])), "writtenQuestions": len(quest.get(m["id"], []))}
                       for m in mps]}
    (OUT / "dane.json").write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")
    log(f"Gotowe: {len(mps)} stron posłów w {OUT}")


if __name__ == "__main__":
    main()
