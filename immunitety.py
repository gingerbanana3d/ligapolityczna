"""Immunitety: wnioski o zgodę Sejmu na pociągnięcie posła do odpowiedzialności (API Sejmu, druki i procesy).

Źródło: druki Komisji Regulaminowej, Spraw Poselskich i Immunitetowych oraz przebieg procesu
(czy Sejm wyraził zgodę). Pokazujemy wyłącznie to, co jest w oficjalnych dokumentach Sejmu.
"""
import re
from concurrent.futures import ThreadPoolExecutor

KEY = re.compile(r"pociągnięcie do odpowiedzialności|zatrzymanie|tymczasowe aresztowanie|immunitet", re.I)
NAME = re.compile(r"(?:posła|posłanki|posłów|posłanek)\s+((?:[A-ZŁŚŻŹĆŃÓ][\wąćęłńóśźż-]+\s?){2,4})\.?\s*$")


def kind_of(t):
    tl = t.lower()
    if "aresztowanie" in tl or "zatrzymanie" in tl:
        return "zatrzymanie lub areszt"
    if "wykroczeni" in tl:
        return "wykroczenie"
    if "karnej" in tl:
        return "odpowiedzialność karna"
    return "inne"


ADJ = {"Krajowej": "Krajowa", "Regionalnej": "Regionalna", "Okręgowej": "Okręgowa", "Rejonowej": "Rejonowa"}


def applicant(t):
    """Krótka nazwa wnioskodawcy w mianowniku (instytucja, nie stanowisko)."""
    m = re.search(r"w sprawie wniosk[ua]\s+(.*?)\s+z dnia", t, re.I)
    if not m:
        m = re.search(r"wnios(?:ek|ku|ka)\s+(.*?)\s+o wyrażenie zgody", t, re.I)
    a = m.group(1) if m else ""
    a = re.sub(r"^z dnia\s+.*?\br\.\s*", "", a).strip()
    # osoby prywatne nie są politykami: nie podajemy ich nazwisk
    if re.match(r"oskarżycie", a, re.I):
        return "oskarżyciel prywatny"
    if re.search(r"Europejsk", a):
        return "Prokuratura Europejska"
    p = re.search(r"Prokuratur[yze]+\s+(Krajowej|Regionalnej|Okręgowej|Rejonowej)"
                  r"((?:\s+w\s+[A-ZŁŚŻŹĆ][\wąćęłńóśźż-]+(?:[\s-][A-ZŁŚŻŹĆ][\wąćęłńóśźż-]+)?)?)", a)
    if p:
        return f"Prokuratura {ADJ[p.group(1)]}{p.group(2)}"
    if re.search(r"Prokurator\w*\s+Generaln", a):
        return "Prokurator Generalny"
    if re.search(r"Prokurator", a):
        return "prokuratura"
    if re.search(r"Komend\w*.*Policji", a):
        return "Policja"
    if re.search(r"Straży Miejskiej", a):
        return "Straż Miejska"
    if re.search(r"Sąd", a):
        return "sąd"
    return a[:80] if a else "nie podano w tytule druku"


def _stem(w):
    w = w.lower()
    return w[:-2] if len(w) > 6 else w[:-1] if len(w) > 3 else w


def find_mp(text, mps):
    """Tytuły podają nazwisko w dopełniaczu ("posła Grzegorza Brauna"), więc porównujemy rdzenie."""
    tail = text.lower()[-90:]
    hits = [m for m in mps if _stem(m["lastName"]) in tail and _stem(m["firstName"]) in tail]
    return hits[0] if len(hits) == 1 else None


def collect(api, log, mps=(), workers=6):
    prints = api("/prints", []) or []
    cand = [p for p in prints if KEY.search(p.get("title", "")) and re.search(r"posł", p.get("title", ""))
            and re.search(r"pociągnięcie|zatrzymanie|aresztowanie", p.get("title", ""), re.I)]
    log(f"Immunitety: druków {len(cand)} z {len(prints)}")

    def one(p):
        t = re.sub(r"\s+", " ", p["title"]).strip()
        m = NAME.search(t)
        who = m.group(1).strip() if m else ""
        hit = find_mp(t, mps)
        if hit:
            who = f'{hit["firstName"]} {hit["lastName"]}'
        rec = {"mp_id": hit["id"] if hit else None, "print": p["number"], "date": p.get("documentDate"), "title": t, "mp": who, "kind": kind_of(t),
               "applicant": applicant(t), "status": "w toku", "decided": None, "yes": None, "no": None,
               "process": (p.get("processPrint") or [None])[0]}
        if rec["process"]:
            pr = api(f"/processes/{rec['process']}", {}) or {}
            if pr.get("passed"):
                rec["status"] = "zgoda Sejmu"
                rec["decided"] = pr.get("closureDate")
            elif pr.get("closureDate"):
                rec["status"] = "bez zgody Sejmu"
                rec["decided"] = pr.get("closureDate")
            import extra
            for s in extra.flat_stages(pr.get("stages")):
                v = s.get("voting") or {}
                if v.get("yes") is not None:
                    rec["yes"], rec["no"] = v.get("yes"), v.get("no")
                    rec["decided"] = rec["decided"] or (s.get("date") or "")[:10]
        return rec

    with ThreadPoolExecutor(workers) as ex:
        recs = list(ex.map(one, cand))
    # jeden wiersz na sprawę: wniosek i sprawozdanie komisji mają ten sam proces
    best = {}
    for r in recs:
        k = r["process"] or r["print"]
        if k not in best or r["title"].lower().startswith("sprawozdanie"):
            best[k] = r
    out = sorted(best.values(), key=lambda r: r["date"] or "", reverse=True)
    log(f"Immunitety: spraw {len(out)}, zgód {sum(1 for r in out if r['status'] == 'zgoda Sejmu')}")
    return out


def mp_link(r, mps_by_name=None, up=""):
    return f'<a href="{up}posel/{r["mp_id"]}.html">{r["mp"]}</a>' if r.get("mp_id") else r["mp"]


def board(recs, e, pdate, mps_by_name):
    if not recs:
        return ""
    n_yes = sum(1 for r in recs if r["status"] == "zgoda Sejmu")
    n_no = sum(1 for r in recs if r["status"] == "bez zgody Sejmu")
    n_open = sum(1 for r in recs if r["status"] == "w toku")
    rows = "".join(
        f'<li class="vrow"><span class="vd">{pdate(r["decided"] or r["date"])}</span><span class="vt"><b>{mp_link(r, mps_by_name)}</b>'
        f'<small>{e(r["kind"])} · wniosek: {e(r["applicant"] or "b.d.")}</small></span>'
        f'<span class="pill {"weto" if r["status"] == "zgoda Sejmu" else "podpisana" if r["status"] == "bez zgody Sejmu" else "czeka"}">{e(r["status"])}</span></li>'
        for r in recs[:5])
    return f"""<article class="board wide" id="tablica-immunitety">
  <header><h3>Immunitety</h3><span class="tag">Sejm X kadencji</span></header>
  <div class="score"><div class="sc"><span class="n">{n_yes}</span><span class="l">razy Sejm zgodził się na pociągnięcie posła do odpowiedzialności</span></div>
  <div class="sc"><span class="n">{n_no}</span><span class="l">wniosków zamkniętych bez zgody (odmowa albo wycofanie)</span></div>
  <div class="sc"><span class="n">{n_open}</span><span class="l">wniosków w toku</span></div></div>
  <h4>Ostatnie sprawy</h4><ul class="vlist">{rows}</ul>
  <p class="bnote">Wnioski prokuratury, oskarżycieli prywatnych i policji (wykroczenia) rozpatrywane przez Komisję Regulaminową. Zgoda Sejmu nie oznacza winy, pozwala tylko prowadzić postępowanie. <a href="immunitety.html">Wszystkie sprawy</a></p>
</article>"""


def votes(r):
    return f" ({r['yes']} za, {r['no']} przeciw)" if r.get("yes") is not None else ""


def page_body(recs, e, pdate, mps_by_name):
    rows = "".join(
        f'<tr><td data-l="Data">{pdate(r["date"])}</td><td data-l="Poseł">{mp_link(r, mps_by_name)}</td><td data-l="Rodzaj">{e(r["kind"])}</td>'
        f'<td data-l="Wnioskodawca">{e(r["applicant"] or "b.d.")}</td><td data-l="Decyzja">{e(r["status"])}{(" " + pdate(r["decided"])) if r["decided"] else ""}'
        f'{votes(r)}</td>'
        f'<td data-l="Dokument"><a href="https://www.sejm.gov.pl/Sejm10.nsf/druk.xsp?nr={e(r["print"])}">druk {e(r["print"])}</a></td></tr>'
        for r in recs)
    return f"""<section class="band">
  <p class="kicker">Komisja Regulaminowa, Spraw Poselskich i Immunitetowych</p>
  <h1>Immunitety posłów</h1>
  <p class="lead">Wnioski o zgodę Sejmu na pociągnięcie posła do odpowiedzialności karnej, za wykroczenie, albo na zatrzymanie. Zgoda Sejmu nie przesądza o winie. Pozwala tylko prowadzić postępowanie przed sądem lub prokuraturą.</p>
  <p class="note">Źródło: druki i przebieg procesów w <a href="https://api.sejm.gov.pl/">API Sejmu</a>. Nie obejmuje spraw, w których poseł sam zrzekł się immunitetu (to nie przechodzi przez głosowanie), ani postępowań, które nie trafiły do Sejmu.</p>
  <table class="ptab"><thead><tr><th>Data wniosku</th><th>Poseł</th><th>Rodzaj</th><th>Wnioskodawca</th><th>Decyzja Sejmu</th><th>Dokument</th></tr></thead><tbody>{rows}</tbody></table>
</section>"""
