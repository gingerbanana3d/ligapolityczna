"""Okno transferowe: przejścia posłów między klubami i kołami.

Źródło: /clubs/{id}/members z API Sejmu (obecni i dawni członkowie z datami joinDate i leaveDate).
Ograniczenie: API zwraca członków klubów, które istnieją dziś. Wyjście z klubu, który się rozwiązał,
nie jest widoczne, dlatego liczymy tylko wyjścia z obecnych klubów."""
from concurrent.futures import ThreadPoolExecutor


def collect(api, clubs, label, log, workers=8):
    """Zwraca listę członkostw: {mid, club, join, leave, expired} dla wszystkich klubów z /clubs."""
    def one(c):
        rows = api(f'/clubs/{c["id"]}/members', []) or []
        return [{"mid": int(r["id"]), "club": label(c["id"]), "join": r.get("joinDate") or "",
                 "leave": r.get("leaveDate") or "", "expired": bool(r.get("mandateExpired"))} for r in rows if r.get("id")]
    with ThreadPoolExecutor(workers) as ex:
        out = [x for lst in ex.map(one, clubs) for x in lst]
    log(f"Członkostwa w klubach: {len(out)}")
    return out


def moves(members):
    """Przejścia: (mid, data wyjścia, z klubu, do klubu albo None), najnowsze pierwsze.
    Liczymy tylko udokumentowane wyjścia z klubu (leaveDate), bez wyjść z powodu wygaśnięcia mandatu."""
    by = {}
    for m in members:
        by.setdefault(m["mid"], []).append(m)
    out = []
    for mid, ms in by.items():
        ms.sort(key=lambda m: m["join"])
        for m in ms:
            if not m["leave"] or m["expired"]:
                continue
            nxt = next((n for n in ms if n is not m and n["join"] >= m["leave"]), None)
            out.append((mid, m["leave"], m["club"], nxt["club"] if nxt else None))
    out.sort(key=lambda x: x[1], reverse=True)
    return out


def plural(n, one, few, many):
    if n == 1:
        return one
    return few if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else many


def per_mp(mv):
    c = {}
    for mid, *_ in mv:
        c[mid] = c.get(mid, 0) + 1
    return c


def board(mv, mps, e, pdate, photos, up=""):
    act = {m["id"]: m for m in mps}
    mv = [x for x in mv if x[0] in act]
    if not mv:
        return ""
    rows = []
    for mid, d, a, b in mv[:8]:
        m = act[mid]
        img = (f'<img src="{up}img/{mid}.jpg" alt="" width="32" height="40" loading="lazy">' if mid in photos
               else f'<img src="{up}assets/brak-zdjecia.svg" alt="" width="32" height="40" loading="lazy">')
        to = e(b) if b else "bez nowego klubu w danych"
        rows.append(f'<li class="tr"><a class="who" href="{up}posel/{mid}.html">{img}<span><b>{e(m["firstName"])} {e(m["lastName"])}</b>'
                    f'<small>{pdate(d)}</small></span></a><span class="tr-path"><span>{e(a)}</span><span class="arr" aria-label="do">→</span><span>{to}</span></span></li>')
    n_mp = len({x[0] for x in mv})
    return f"""<article class="board" id="tablica-transfery">
  <header><h3>Okno transferowe</h3><span class="tag">{len(mv)} {plural(len(mv), "zmiana", "zmiany", "zmian")} klubu</span></header>
  <h4>Ostatnie przejścia</h4><ol class="transfers">{"".join(rows)}</ol>
  <div class="zero"><span class="big">{n_mp}</span><span>{plural(n_mp, "poseł zmienił", "posłów zmieniło", "posłów zmieniło")} w tej kadencji klub albo koło.</span></div>
  <p class="more"><a href="{up}tabela.html?sort=tr">Pełna tabela →</a></p>
  <p class="bnote">Daty wejścia i wyjścia z klubów według API Sejmu. Zmiana klubu bywa skutkiem podziału albo zmiany nazwy klubu. Nie liczymy wyjścia z powodu wygaśnięcia mandatu.</p>
</article>"""
