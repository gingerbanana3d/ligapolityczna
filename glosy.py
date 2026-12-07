"""Jak poseł głosował: imienne wyniki głosowań z API Sejmu.

Każde głosowanie pobieramy raz i trzymamy w cache/glosy/ (w GitHub Actions przez actions/cache),
bo wyniki zakończonych głosowań się nie zmieniają.
"""
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CODES = {"YES": "Y", "NO": "N", "ABSTAIN": "A", "ABSENT": "-"}
LABEL = {"Y": "za", "N": "przeciw", "A": "wstrzymał(a) się", "-": "nieobecny(a)"}
import re
INDEP = re.compile(r"^niez", re.I).match  # posłowie niezrzeszeni nie tworzą klubu, więc nie liczymy im "linii klubu"
MIN_CMP = 300  # do rankingu zgodności z klubem tylko posłowie z co najmniej tyloma głosami


def sejm_link(term, s, n):
    return (f"https://www.sejm.gov.pl/Sejm{term}.nsf/agent.xsp?symbol=glosowania&amp;NrKadencji={term}"
            f"&amp;NrPosiedzenia={s}&amp;NrGlosowania={n}")


def collect(api, log, cache_dir, workers=12, max_new=None):
    """max_new: ile najwyżej nowych głosowań pobrać w jednym przebiegu (najpierw najnowsze),
    żeby pierwsza budowa nie przekroczyła limitu czasu. Reszta dociągnie się w kolejnych dniach."""
    import os
    max_new = int(os.environ.get("GLOSY_MAX", "2500")) if max_new is None else max_new
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    days = api("/votings", []) or []
    keys = [(int(d["proceeding"]), n, d.get("date", "")) for d in days for n in range(1, int(d.get("votingsNum") or 0) + 1)]
    fetched = [0]
    have = {f.stem for f in cache_dir.glob("*.json")}
    missing = [k for k in keys if f"{k[0]}_{k[1]}" not in have]
    skip = set(missing[:-max_new]) if len(missing) > max_new else set()
    if skip:
        log(f"Głosowania imienne: pomijam na razie {len(skip)} starszych, dociągną się w kolejnych budowach")
    keys = [k for k in keys if k not in skip]

    def one(k):
        s, n, day = k
        f = cache_dir / f"{s}_{n}.json"
        if f.exists():
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                pass
        v = api(f"/votings/{s}/{n}")
        if not v or not v.get("votes"):
            return None
        votes = {}
        for x in v["votes"]:
            c = CODES.get(x.get("vote"))
            if c and x.get("MP"):
                votes[str(x["MP"])] = [c, x.get("club") or ""]
        if not votes:
            return None
        rec = {"s": s, "n": n, "d": (v.get("date") or day)[:16], "t": v.get("title") or "", "topic": v.get("topic") or "",
               "y": v.get("yes", 0), "no": v.get("no", 0), "a": v.get("abstain", 0), "v": votes}
        f.write_text(json.dumps(rec, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        fetched[0] += 1
        if fetched[0] % 500 == 0:
            log(f"  nowe głosowania: {fetched[0]}")
        return rec

    with ThreadPoolExecutor(workers) as ex:
        recs = [r for r in ex.map(one, keys) if r]
    recs.sort(key=lambda r: (r["d"], r["s"], r["n"]))
    log(f"Głosowania imienne: {len(recs)} (nowo pobranych {fetched[0]})")
    return recs


def analyse(recs, recent_n=10, rebel_n=5):
    """Zwraca dane per poseł: liczniki głosów, zgodność z klubem, ostatnie głosowania i głosy wbrew klubowi."""
    out = {}
    majors = []
    for r in recs:
        by = {}
        for mid, (c, club) in r["v"].items():
            if c in "YNA" and club and not INDEP(club):
                by.setdefault(club, Counter())[c] += 1
        maj = {}
        for club, cnt in by.items():
            if sum(cnt.values()) < 3:
                continue
            (top, k), *rest = cnt.most_common(2) + [(None, 0)]
            if rest and rest[0][1] == k:
                continue  # remis w klubie: nie ma jednej linii klubu
            maj[club] = top
        majors.append(maj)
        for mid, (c, club) in r["v"].items():
            o = out.setdefault(int(mid), {"Y": 0, "N": 0, "A": 0, "-": 0, "cmp": 0, "agree": 0, "rebels": []})
            o[c] += 1
            if c in "YNA" and club in maj:
                o["cmp"] += 1
                if c == maj[club]:
                    o["agree"] += 1
                else:
                    o["rebels"].append(len(majors) - 1)
    for o in out.values():
        o["agree_pct"] = 100 * o["agree"] / o["cmp"] if o["cmp"] else None
        o["rebels"] = o["rebels"][-rebel_n:][::-1]
        o["n_rebels"] = o["cmp"] - o["agree"]
    recent = list(range(len(recs)))[-recent_n:][::-1]
    return out, majors, recent


def _title(r):
    t = r["t"]
    return t + (f" ({r['topic']})" if r.get("topic") else "")


def _row(r, maj, mid, e, pdate, term):
    c, club = r["v"].get(str(mid), ["", ""])
    cm = maj.get(club)
    mark = f'<span class="vote v{c if c != "-" else "x"}">{LABEL.get(c, "nie był posłem")}</span>' if c else '<span class="vote vx">—</span>'
    clubv = LABEL.get(cm, "brak jednej linii") if cm else "brak jednej linii"
    diff = ' class="rebel"' if c in ("Y", "N", "A") and cm and c != cm else ""
    return (f'<tr{diff}><td data-l="Data">{pdate(r["d"][:10])}</td>'
            f'<td data-l="Głosowanie"><a href="{sejm_link(term, r["s"], r["n"])}">{e(_title(r))}</a></td>'
            f'<td data-l="Głos posła">{mark}</td><td data-l="Klub">{e(clubv)}</td>'
            f'<td data-l="Wynik" class="n">{r["y"]} / {r["no"]} / {r["a"]}</td></tr>')


def mp_section(mid, recs, res, e, num, pdate, term, api_url):
    an, majors, recent = res
    o = an.get(int(mid))
    if not o:
        return ('<section class="band" id="jak-glosowal"><h2>Jak głosował(a)</h2>'
                '<p>Brak imiennych wyników głosowań dla tego posła.</p></section>')
    ap = o["agree_pct"]
    kp = f"""<div class="kpis">
    <div class="kpi big"><span class="v">{num(ap, 1) + '%' if ap is not None else '–'}</span><span class="l">głosów zgodnych z większością własnego klubu ({num(o["agree"])} z {num(o["cmp"])})</span></div>
    <div class="kpi"><span class="v">{num(o["n_rebels"])}</span><span class="l">głosów innych niż większość klubu</span></div>
    <div class="kpi"><span class="v">{num(o["Y"])} / {num(o["N"])} / {num(o["A"])}</span><span class="l">za / przeciw / wstrzymał(a) się</span></div>
  </div>"""
    head = '<thead><tr><th>Data</th><th>Głosowanie</th><th>Głos posła</th><th>Większość klubu</th><th>Za / przeciw / wstrz.</th></tr></thead>'
    rows = "".join(_row(recs[i], majors[i], mid, e, pdate, term) for i in recent)
    reb = "".join(_row(recs[i], majors[i], mid, e, pdate, term) for i in o["rebels"])
    reb_html = (f'<h3>Ostatnie głosy inne niż klub</h3><table class="stack votes">{head}<tbody>{reb}</tbody></table>') if reb else \
        '<p>Poseł nie głosował inaczej niż większość klubu.</p>'
    return f"""<section class="band" id="jak-glosowal"><h2>Jak głosował(a)</h2>
  {kp}
  <h3>Ostatnie głosowania Sejmu</h3>
  <table class="stack votes">{head}<tbody>{rows}</tbody></table>
  {reb_html}
  <p class="src">Większość klubu to głos, który oddała większość obecnych posłów klubu (za, przeciw albo wstrzymanie się). Głos inny niż klub nie jest niczym złym, pokazuje tylko niezależność. Klub liczymy według przynależności w dniu głosowania. Źródło: <a href="{e(api_url)}/votings">API Sejmu, głosowania imienne</a>.</p>
</section>"""


def board(mps, res, e, num, photos, board_row):
    an = res[0]
    act = {m["id"]: m for m in mps if m.get("active")}
    elig = [(mid, o) for mid, o in an.items() if mid in act and o["cmp"] >= MIN_CMP]
    if not elig:
        return ""
    ind = sorted(elig, key=lambda x: (x[1]["agree_pct"], x[0]))[:3]
    rows = "".join(board_row(i + 1, act[mid], f'{num(100 - o["agree_pct"], 1)}%', f'{num(o["n_rebels"])} z {num(o["cmp"])} głosów', photos, "top")
                   for i, (mid, o) in enumerate(ind))
    loyal = sum(1 for _, o in elig if o["n_rebels"] == 0)
    return f"""<article class="board" id="tablica-niezalezni">
  <header><h3>Głosują inaczej niż klub</h3></header>
  <h4>Top 3</h4><ol class="rows">{rows}</ol>
  <div class="zero"><span class="big">{loyal}</span><span>posłów ani razu nie zagłosowało inaczej niż większość ich klubu.</span></div>
  <p class="bnote">Odsetek głosów innych niż większość własnego klubu w tej kadencji. Liczymy posłów z co najmniej {MIN_CMP} głosami.</p>
</article>"""
