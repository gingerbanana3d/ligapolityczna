"""Na mównicy: wystąpienia posłów na sali plenarnej, ze stenogramów w API Sejmu.

Dla każdego dnia posiedzenia API podaje listę wypowiedzi: kto mówił (ID posła), jako kto
(funkcja) i od której do której godziny. Z tego liczymy czas i liczbę wystąpień posła.
Listy dni starszych niż tydzień trzymamy w cache/mownica/ (stenogram jest już wtedy ostateczny),
a tematy (punkt porządku dziennego) pobieramy tylko dla kilku ostatnich wystąpień każdego posła.
"""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from html import unescape
from pathlib import Path

# Prowadzenie obrad (marszałek, wicemarszałek) i rola sekretarza to nie są wystąpienia posła.
CHAIR = re.compile(r"marszałek", re.I)
# Cache dni ze starą regułą (secretary=true) pomijał sekretarzy stanu; nowa wersja pliku = nowe nazwy.
CACHE_V = "v2"
MAX_MIN = 180  # pojedyncze wystąpienie dłuższe niż 3 godziny to błąd w danych, pomijamy
LAST_N = 3     # ile ostatnich wystąpień pokazujemy na karcie posła


def _minutes(st):
    try:
        a = datetime.fromisoformat(st["startDateTime"][:19])
        b = datetime.fromisoformat(st["endDateTime"][:19])
    except (KeyError, TypeError, ValueError):
        return None
    m = (b - a).total_seconds() / 60
    return m if 0 <= m <= MAX_MIN else None


def _days(api):
    today = date.today().isoformat()
    out = []
    for p in api("/proceedings", []) or []:
        n = int(p.get("number") or 0)
        if n <= 0:
            continue
        for d in p.get("dates") or []:
            if d <= today:
                out.append((n, d))
    return sorted(out)


def collect(api, log, cache_dir, workers=8):
    """Zwraca listę wystąpień: {s: posiedzenie, d: data, num, mid, f: funkcja, min: minuty}."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    week_ago = (date.today() - timedelta(days=7)).isoformat()
    days = _days(api)

    def one(k):
        s, d = k
        f = cache_dir / f"{CACHE_V}_{s}_{d}.json"
        if f.exists():
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                pass
        data = api(f"/proceedings/{s}/{d}/transcripts", {}, timeout=90) or {}  # długie dni to duże listy
        rows = []
        for st in data.get("statements") or []:
            mid = int(st.get("memberID") or 0)
            fn = st.get("function") or ""
            # Uwaga: API ustawia secretary=true także sekretarzom stanu (ministrom), więc patrzymy na funkcję.
            if not mid or st.get("unspoken") or CHAIR.search(fn) or fn.lower().startswith("sekretarz poseł"):
                continue
            mins = _minutes(st)
            if mins is None:
                continue
            rows.append({"s": s, "d": d, "num": int(st.get("num") or 0), "mid": mid,
                         "f": st.get("function") or "", "min": round(mins, 2)})
        if rows and d < week_ago:
            f.write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        return rows

    with ThreadPoolExecutor(workers) as ex:
        res = list(ex.map(one, days))
    out = [r for day in res for r in day]
    log(f"Na mównicy: {len(days)} dni posiedzeń, {len(out)} wystąpień posłów")
    return out


def summarize(statements):
    """Per poseł: minuty, liczba wystąpień, ostatnie wystąpienia (najnowsze pierwsze)."""
    per = {}
    for r in statements:
        x = per.setdefault(r["mid"], {"min": 0.0, "n": 0, "last": []})
        x["min"] += r["min"]
        x["n"] += 1
        x["last"].append(r)
    for x in per.values():
        x["last"] = sorted(x["last"], key=lambda r: (r["d"], r["num"]), reverse=True)[:LAST_N]
    return per


def _topic(html):
    """Temat wystąpienia z HTML pojedynczej wypowiedzi: linia po nagłówku dnia
    („10. kadencja, 71. posiedzenie…”), z pominięciem „N. punkt porządku dziennego:”,
    a przed nazwiskiem mówcy (linia zakończona dwukropkiem). Np. „Oświadczenia.”"""
    text = unescape(re.sub(r"<[^>]+>", "\n", html or ""))
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    heads = [i for i, l in enumerate(lines) if re.search(r"\d+\. kadencja", l, re.I)]
    for l in lines[(heads[-1] + 1) if heads else 0:]:
        if re.search(r"punkt porządku dziennego", l, re.I):
            continue
        if l.endswith(":"):
            return ""  # doszliśmy do mówcy, tematu nie było
        return (l[:157] + "…") if len(l) > 160 else l
    return ""


def add_topics(per, active_ids, fetch_html, cache_dir, log, workers=8):
    """Dociąga tematy ostatnich wystąpień (cache: cache/mownica/tematy_v2.json)."""
    path = Path(cache_dir) / "tematy_v2.json"  # v2: lepsze wyciąganie tematu
    try:
        cache = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    need = {f'{r["s"]}/{r["d"]}/{r["num"]}' for mid in active_ids for r in per.get(mid, {}).get("last", [])}
    missing = sorted(k for k in need if k not in cache)
    limit = int(os.environ.get("MOWNICA_TEMATY_MAX", "700"))  # reszta dociągnie się w kolejnych budowach
    if len(missing) > limit:
        log(f"Na mównicy: pobieram {limit} z {len(missing)} brakujących tematów, resztę w kolejnych budowach")
        missing = missing[:limit]

    def one(k):
        s, d, n = k.split("/")
        raw = fetch_html(f"/proceedings/{s}/{d}/transcripts/{n}")
        return k, _topic(raw.decode("utf-8", "replace")) if raw else None

    with ThreadPoolExecutor(workers) as ex:
        for k, t in ex.map(one, missing):
            if t is not None:
                cache[k] = t
    path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    for x in per.values():
        for r in x["last"]:
            r["topic"] = cache.get(f'{r["s"]}/{r["d"]}/{r["num"]}', "")
    log(f"Na mównicy: tematów nowych {len(missing)}, razem w cache {len(cache)}")


def fmt_min(m, num):
    m = int(round(m))
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


def wyst(n, num):
    """1 wystąpienie, 2 wystąpienia, 5 wystąpień."""
    if n == 1:
        w = "wystąpienie"
    elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        w = "wystąpienia"
    else:
        w = "wystąpień"
    return f"{num(n)} {w}"


def ranks(per, active_ids):
    vals = {mid: per[mid]["min"] for mid in active_ids if per.get(mid, {}).get("min")}
    srt = sorted(vals.values(), reverse=True)
    return {mid: 1 + sum(1 for x in srt if x > v + 1e-9) for mid, v in vals.items()}


def board(mps, per, e, num, photos, board_row):
    act = [m for m in mps if m.get("active")]
    ranked = sorted([m for m in act if per.get(m["id"], {}).get("min")], key=lambda m: -per[m["id"]]["min"])
    if not ranked:
        return ""
    silent = [m for m in act if not per.get(m["id"], {}).get("n")]
    rows = "".join(board_row(i + 1, m, fmt_min(per[m["id"]]["min"], num), wyst(per[m["id"]]["n"], num), photos, "top")
                   for i, m in enumerate(ranked[:3]))
    tot = sum(per[m["id"]]["n"] for m in act if m["id"] in per)
    silent = sorted(silent, key=lambda m: (m["lastName"].lower(), m["firstName"].lower()))
    silent_list = ('<details class="zlist"><summary>Pokaż, kto to jest ▾</summary><ul>' + "".join(
        f'<li><a href="posel/{m["id"]}.html">{e(m["firstName"])} {e(m["lastName"])}</a> <small>{e(m.get("club", ""))}</small></li>'
        for m in silent) + '</ul></details>') if silent else ""
    return f"""<article class="board" id="tablica-mownica">
  <header><h3>Liga mównicy</h3><span class="tag">{wyst(tot, num)}</span></header>
  <h4>Najdłużej na mównicy</h4><ol class="rows">{rows}</ol>
  <div class="zero"><span class="big">{len(silent)}</span><span>posłów nie zabrało w tej kadencji głosu na sali plenarnej (nie licząc prowadzenia obrad).</span></div>
  {silent_list}
  <p class="bnote">Łączny czas wystąpień ze stenogramów Sejmu. Liczymy też wystąpienia ministrów i wiceministrów, którzy są posłami. Nie liczymy prowadzenia obrad przez marszałka i wicemarszałków. Długość wystąpień nie mówi o ich jakości.</p>
</article>"""


def mp_section(mid, per, rank, n_ranked, e, num, pdate, term, api_url):
    x = per.get(mid)
    if not x or not x["n"]:
        return """<section class="band" id="mownica"><h2>Na mównicy</h2>
  <p>Według stenogramów poseł nie zabrał w tej kadencji głosu na sali plenarnej Sejmu (nie liczymy prowadzenia obrad przez marszałka i wicemarszałków ani roli sekretarza).</p></section>"""
    place = f'<div class="kpi"><span class="v">{rank}.</span><span class="l">miejsce na {n_ranked} posłów pod względem czasu na mównicy</span></div>' if rank else ""
    lis = "".join(
        f'<li><a href="{e(api_url)}/proceedings/{r["s"]}/{e(r["d"])}/transcripts/{r["num"]}">{e(r.get("topic") or "Wystąpienie na posiedzeniu Sejmu")}</a>'
        f'<small>{pdate(r["d"])} · {r["s"]}. posiedzenie · {fmt_min(r["min"], num)}{(" · jako " + e(r["f"])) if r["f"] and not r["f"].lower().startswith("pos") else ""}</small></li>'
        for r in x["last"])
    return f"""<section class="band" id="mownica"><h2>Na mównicy</h2>
  <div class="kpis"><div class="kpi big"><span class="v">{fmt_min(x["min"], num)}</span><span class="l">łącznie na sali plenarnej, {wyst(x["n"], num)}</span></div>{place}</div>
  <h3>Ostatnie wystąpienia</h3><ul class="plain">{lis}</ul>
  <p class="src">Źródło: stenogramy w <a href="{e(api_url)}/proceedings">API Sejmu</a>. Link prowadzi do pełnego tekstu wystąpienia. Nie liczymy prowadzenia obrad przez marszałka i wicemarszałków.</p>
</section>"""
