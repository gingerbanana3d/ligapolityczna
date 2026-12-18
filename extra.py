"""Dodatkowe tablice: podział mandatów (półkole) i licznik wet prezydenta."""
import math
from concurrent.futures import ThreadPoolExecutor

NAWROCKI_FROM = "2025-08-06"

# Kolory umowne, zbliżone do barw używanych przez kluby w mediach.
COLORS = {
    "KO": "#f68f2d", "PiS": "#2f4fb5", "PSL": "#3fa535", "Polska 2050": "#f9c13c", "Lewica": "#d8001f",
    "Konfederacja": "#6f8fb8", "Konfederacja Korony Polskiej": "#8a5a2b", "Razem": "#870f57",
    "Centrum": "#4aa3df", "Rozwój+": "#7b61c4", "Demokracja": "#9aa5b1", "niezrzeszeni": "#c3c9d0",
    "Trzecia Droga": "#3fa535", "Niezależni": "#c3c9d0", "niezrzeszeni (Senat)": "#c3c9d0",
}
FALLBACK = ["#4aa3df", "#7b61c4", "#e07a5f", "#81b29a", "#f2cc8f", "#9aa5b1"]


def color(name, i):
    return COLORS.get(name) or FALLBACK[i % len(FALLBACK)]


def hemicycle(groups, total=None, width=640, lights=False, label=True):
    """groups: lista (nazwa, liczba). Zwraca SVG półkola z miejscami."""
    n = total or sum(c for _, c in groups)
    if n <= 0:
        return ""
    rows = max(4, round(math.sqrt(n / 2.2)))
    r0, r1 = 0.36, 1.0
    radii = [r0 + (r1 - r0) * i / (rows - 1) for i in range(rows)]
    tot_r = sum(radii)
    per_row = [max(1, round(n * r / tot_r)) for r in radii]
    while sum(per_row) > n:
        per_row[per_row.index(max(per_row))] -= 1
    while sum(per_row) < n:
        per_row[-1] += 1
    seats = []
    for r, k in zip(radii, per_row):
        for j in range(k):
            a = math.pi * (1 - (j / (k - 1) if k > 1 else 0.5))
            seats.append((a, r))
    seats.sort(key=lambda s: (-s[0], -s[1]))
    dot = 0.95 * (r1 - r0) / (rows - 1) / 2 * 0.82
    cols, gi = [], []
    for i, (name, c) in enumerate(groups):
        cols += [color(name, i)] * c
        gi += [i] * c
    cols += ["#e3e6ea"] * (n - len(cols))
    gi += [-1] * (n - len(gi))
    h = width / 2 + 16
    sc = width / 2 - 12
    cx, cy = width / 2, width / 2 + 4
    # lights: miejsca zapalają się po kolei od lewej (styl --i steruje opóźnieniem animacji)
    circles = "".join(
        f'<circle cx="{cx + sc * r * math.cos(a):.1f}" cy="{cy - sc * r * math.sin(a):.1f}" r="{sc * dot:.1f}" fill="{col}"'
        + f' data-g="{g}"' + (f' style="--i:{k}"' if lights else '') + '/>'
        for k, ((a, r), col, g) in enumerate(zip(seats, cols, gi)))
    txt = f'<text x="{cx}" y="{cy - 8}" text-anchor="middle" class="hemi-n">{n}</text>' if label else ''
    cls = "hemi lit" if lights else "hemi"
    return (f'<svg class="{cls}" viewBox="0 0 {width} {h:.0f}" role="img" aria-label="Podział {n} miejsc">'
            f'{circles}{txt}</svg>')


def seats_board(title, groups, total, e, note, anchor):
    legend = "".join(
        f'<li data-g="{i}" tabindex="0"><span class="dot" style="background:{color(g, i)}"></span><span class="lab">{e(g)}</span><span class="num">{c}</span></li>'
        for i, (g, c) in enumerate(groups))
    maj = total // 2 + 1
    return f"""<article class="board wide seats" id="{anchor}">
  <header><h3>{e(title)}</h3><span class="tag">większość: {maj}</span></header>
  <div class="seats-grid"><div class="hemi-box">{hemicycle(groups, total)}</div><ol class="legend">{legend}</ol></div>
  <p class="bnote">{note}</p>
</article>"""


# ---------- weta ----------

def flat_stages(stages, out=None):
    out = [] if out is None else out
    for s in stages or []:
        out.append(s)
        flat_stages(s.get("children"), out)
    return out


def collect_vetoes(api, all_pages, log, workers=8):
    passed = all_pages("/processes/passed")
    laws = [p for p in passed if (p.get("documentType") or "") == "projekt ustawy"]
    log(f"Ustawy uchwalone: {len(laws)}, pobieram etapy")

    def one(p):
        d = api(f"/processes/{p['number']}", {}) or {}
        st = flat_stages(d.get("stages"))
        to_pres = next((s.get("date") for s in st if s.get("stageType") == "ToPresident"), None)
        veto = next((s.get("date") for s in st if s.get("stageType") == "Veto" or "weto" in (s.get("stageName") or "").lower()), None)
        tk = any("Trybuna" in (s.get("stageName") or "") and "Prezydent" in (s.get("stageName") or "") for s in st)
        eli = p.get("ELI") or ""
        if veto:
            status = "weto"
        elif tk:
            status = "TK"
        elif eli.startswith("DU"):
            status = "podpisana"
        elif to_pres:
            status = "czeka"
        else:
            status = "inne"
        when = veto or to_pres or p.get("closureDate")
        who = "Karol Nawrocki" if (when or "") >= NAWROCKI_FROM else "Andrzej Duda"
        return {"number": p["number"], "title": p.get("titleFinal") or p.get("title"), "status": status,
                "date": when, "president": who, "eli": eli, "veto_date": veto}

    with ThreadPoolExecutor(workers) as ex:
        res = list(ex.map(one, laws))
    log(f"Weta: {sum(1 for r in res if r['status'] == 'weto')}, podpisane: {sum(1 for r in res if r['status'] == 'podpisana')}")
    return res


def veto_counts(laws):
    out = {}
    for who in ("Karol Nawrocki", "Andrzej Duda"):
        sub = [l for l in laws if l["president"] == who]
        out[who] = {k: sum(1 for l in sub if l["status"] == k) for k in ("podpisana", "weto", "TK", "czeka")}
    return out


def veto_board(laws, e, num, pdate, up=""):
    c = veto_counts(laws)
    n, d = c["Karol Nawrocki"], c["Andrzej Duda"]
    last = sorted([l for l in laws if l["status"] == "weto"], key=lambda l: l["veto_date"] or "", reverse=True)[:5]
    rows = "".join(f'<li class="vrow"><span class="vdate">{pdate(l["veto_date"])}</span><span class="vt">{e(l["title"])}</span></li>' for l in last)
    share = 100 * n["weto"] / max(1, n["weto"] + n["podpisana"])
    return f"""<article class="board wide" id="tablica-weta">
  <header><h3>Licznik wet prezydenta</h3><span class="tag">ustawy Sejmu X kadencji</span></header>
  <div class="split">
    <div>
      <h4>Karol Nawrocki (od 6.08.2025)</h4>
      <div class="score"><div class="sc down"><span class="big">{num(n["weto"])}</span><span>wet</span></div><div class="sc up"><span class="big">{num(n["podpisana"])}</span><span>podpisanych</span></div><div class="sc"><span class="big">{num(n["czeka"] + n["TK"])}</span><span>czeka lub w TK</span></div></div>
      <p class="bnote">Zawetował {num(share, 0)}% ustaw, o których już zdecydował. Dla porównania Andrzej Duda w tej kadencji Sejmu: {num(d["weto"])} wet i {num(d["podpisana"])} podpisanych.</p>
    </div>
    <div><h4>Ostatnie weta</h4><ol class="vlist">{rows}</ol><p class="bnote"><a href="{up}prezydent.html">Pełna lista ustaw i wet →</a></p></div>
  </div>
</article>"""


def president_page(laws, e, num, pdate, decisions_html="", today=None):
    """Strona prezydenta: karty na górze, filtr decyzji nad tabelą ustaw, tablica postanowień z Monitora Polskiego."""
    import karty
    from datetime import date
    from transfery import plural
    today = today or date.today()
    c = veto_counts(laws)
    order = {"weto": 0, "TK": 1, "czeka": 2, "podpisana": 3, "inne": 4}
    lbl = {"weto": "weto", "TK": "skierowana do TK", "czeka": "czeka na decyzję", "podpisana": "podpisana", "inne": "w toku"}
    key = lambda l: (order[l["status"]], -(int((l["date"] or "0000-00-00").replace("-", ""))))
    rows = "".join(
        f'<tr class="st-{l["status"]}"><td data-l="Data">{pdate(l["date"])}</td><td data-l="Ustawa"><a href="https://www.sejm.gov.pl/Sejm10.nsf/PrzebiegProc.xsp?nr={e(l["number"])}">{e(l["title"])}</a></td>'
        f'<td data-l="Prezydent">{e(l["president"])}</td><td data-l="Decyzja"><span class="pill {l["status"]}">{lbl[l["status"]]}</span></td></tr>'
        for l in sorted(laws, key=key) if l["status"] != "inne")
    n, d = c["Karol Nawrocki"], c["Andrzej Duda"]
    nw = sorted([l for l in laws if l["president"] == "Karol Nawrocki"], key=lambda l: l["date"] or "", reverse=True)
    law = lambda l: f'<a href="https://www.sejm.gov.pl/Sejm10.nsf/PrzebiegProc.xsp?nr={e(l["number"])}">{e(l["title"])}</a>'

    def days(l):
        try:
            return (today - date.fromisoformat(l["date"][:10])).days
        except (TypeError, ValueError):
            return None

    cards = []
    vet = [l for l in nw if l["status"] == "weto"]
    cards.append(karty._card("r", "Weta", num(n["weto"]), f'{plural(n["weto"], "weto", "weta", "wet")} Karola Nawrockiego (od 6.08.2025)',
                             [(f'{law(l)}<small>{pdate(l["date"])}</small>', '<span class="pill weto">weto</span>') for l in vet[:2]],
                             "#ustawy", "Wszystkie weta"))
    sig = [l for l in nw if l["status"] == "podpisana"]
    cards.append(karty._card("g", "Podpisy", num(n["podpisana"]), f'{plural(n["podpisana"], "ustawa podpisana", "ustawy podpisane", "ustaw podpisanych")} przez Karola Nawrockiego',
                             [(f'{law(l)}<small>do podpisu {pdate(l["date"])}</small>', "") for l in sig[:2]], "#ustawy", "Lista ustaw"))
    wait = sorted([l for l in laws if l["status"] == "czeka" and days(l) is not None], key=lambda l: -days(l))
    if wait:
        w0 = days(wait[0])
        cards.append(karty._card("y", "Czeka na decyzję", num(len(wait)), f'{plural(len(wait), "ustawa czeka", "ustawy czekają", "ustaw czeka")} na podpis albo weto',
                                 [(f'{law(l)}<small>od {pdate(l["date"])}</small>', f'<b>{num(days(l))} {plural(days(l), "dzień", "dni", "dni")}</b>') for l in wait[:2]],
                                 "#ustawy", f"Najdłużej: {num(w0)} {plural(w0, 'dzień', 'dni', 'dni')}"))
    tk = [l for l in laws if l["status"] == "TK"]
    if tk:
        cards.append(karty._card("", "Trybunał Konstytucyjny", num(len(tk)), f'{plural(len(tk), "ustawa skierowana", "ustawy skierowane", "ustaw skierowanych")} do TK przez prezydenta',
                                 [(f'{law(l)}<small>{e(l["president"])}</small>', "") for l in sorted(tk, key=lambda l: l["date"] or "", reverse=True)[:2]], "#ustawy", "Lista ustaw"))
    front = karty.section(cards, "", "Najważniejsze teraz")
    cnt = {k: sum(1 for l in laws if l["status"] == k) for k in ("weto", "czeka", "TK", "podpisana")}
    chips = '<a href="#ustawy" data-f="" class="on">Wszystkie</a>' + "".join(
        f'<a href="#ustawy" data-f="{k}">{t} <small>{num(cnt[k])}</small></a>'
        for k, t in (("weto", "Weta"), ("czeka", "Czeka na decyzję"), ("TK", "Trybunał"), ("podpisana", "Podpisane")) if cnt[k])
    return f"""<section class="arena slim">
  <div class="arena-sky" data-depth="0.5" aria-hidden="true"></div>
  <div class="arena-copy">
    <p class="kicker">Kancelaria Prezydenta · stan na {today.strftime('%d.%m.%Y')}</p>
    <h1>Weta, podpisy i decyzje prezydenta</h1>
  </div>
</section>
{front}
<nav class="jump scroll"><a href="#ustawy">Ustawy</a><a href="#tablica-decyzje">Decyzje w Monitorze Polskim</a><a href="index.html">← Sejm</a></nav>
<section class="band" id="ustawy">
  <h2>Ustawy Sejmu X kadencji u prezydenta</h2>
  <p class="src">Andrzej Duda w tej kadencji Sejmu: {num(d["weto"])} {plural(d["weto"], "weto", "weta", "wet")}, {num(d["podpisana"])} {plural(d["podpisana"], "podpis", "podpisy", "podpisów")}. Źródło: etapy procesu legislacyjnego w <a href="https://api.sejm.gov.pl/">API Sejmu</a> (etap „Wniosek Prezydenta (weto)”). Ustawę uznajemy za podpisaną, gdy ma adres publikacji w Dzienniku Ustaw. Prezydenta przypisujemy według daty weta albo przekazania ustawy do podpisu. Liczba dni oczekiwania liczona od przekazania ustawy prezydentowi (Konstytucja daje 21 dni, art. 122).</p>
  <nav class="fchips" aria-label="Filtr decyzji">{chips}</nav>
  <table class="stack vtable"><thead><tr><th>Data</th><th>Ustawa</th><th>Prezydent</th><th>Decyzja</th></tr></thead><tbody>{rows}</tbody></table>
</section>
<section class="boards">{decisions_html}</section>
<script>
{{
  const ch = [...document.querySelectorAll('.fchips a')], tr = [...document.querySelectorAll('.vtable tbody tr')];
  ch.forEach(a => a.addEventListener('click', ev => {{
    ev.preventDefault(); const f = a.dataset.f;
    ch.forEach(x => x.classList.toggle('on', x === a));
    tr.forEach(r => r.hidden = !!f && !r.classList.contains('st-' + f));
  }}));
}}
</script>"""
