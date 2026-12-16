"""Tablice „najsłabsze wyniki”: wyłącznie twarde dane z API Sejmu, bez ocen i komentarzy.

- Nieobecni bez usprawiedliwienia: najwięcej opuszczonych głosowań bez usprawiedliwienia.
- Nieobecni w tym tygodniu: najwięcej opuszczonych głosowań w ostatnich 7 dniach.
- Puste konto: posłowie bez interpelacji, zapytań i wystąpień na mównicy w tej kadencji.

Dane wejściowe to wiersze pełnej tabeli (tabela.rows)."""


def _rank(vals):
    srt = sorted(vals.values(), reverse=True)
    return {k: 1 + sum(1 for x in srt if x > v) for k, v in vals.items()}


def boards(trows, mps, photos, board_row, e, num, has_speech):
    act = {m["id"]: m for m in mps if m.get("active")}
    rows = [r for r in trows if r["id"] in act]
    out = []

    # 1. nieobecni bez usprawiedliwienia
    cl = [r for r in rows if r.get("ub") is not None]
    if cl:
        worst = sorted(cl, key=lambda r: (-r["ub"], r["s"]))[:5]
        rk = _rank({r["id"]: -r["ub"] for r in cl})  # miejsce w tabeli „mniej = lepiej”
        li = "".join(board_row(rk[r["id"]], act[r["id"]], num(r["ub"]),
                               f'z {num(r["mis"])} opuszczonych', photos, "last") for r in worst)
        zero = sum(1 for r in cl if r["ub"] == 0)
        out.append(f"""<article class="board" id="tablica-bez-usprawiedliwienia">
  <header><h3>Nieobecni bez usprawiedliwienia</h3><span class="tag">strefa spadkowa</span></header>
  <h4>Najwięcej opuszczonych głosowań bez usprawiedliwienia</h4><ol class="rows">{li}</ol>
  <div class="zero"><span class="big">{zero}</span><span>posłów nie ma ani jednego nieusprawiedliwionego opuszczonego głosowania.</span></div>
  <p class="more"><a href="tabela.html?sort=ub&amp;z=down">Cała strefa spadkowa →</a></p>
  <p class="bnote">Liczba głosowań opuszczonych w dniach, w których nieobecność nie została usprawiedliwiona, według API Sejmu. Liczymy posłów z co najmniej 300 głosowaniami. Członkowie rządu często opuszczają głosowania z powodu obowiązków w rządzie.</p>
</article>""")

    # 2. nieobecni w ostatnim tygodniu (głosowania z ostatnich 7 dni)
    wk = [r for r in rows if r.get("wt")]
    if wk and any(r["wm"] for r in wk):
        top = sorted([r for r in wk if r["wm"]], key=lambda r: (-r["wm"], -r["wu"], r["s"]))[:5]
        n_votes = max(r["wt"] for r in wk)
        li = "".join(board_row(i + 1, act[r["id"]], num(r["wm"]),
                               f'z {num(r["wt"])} głosowań, bez uspr. {num(r["wu"])}', photos, "last") for i, r in enumerate(top))
        full = sum(1 for r in wk if not r["wm"])
        out.append(f"""<article class="board" id="tablica-tydzien">
  <header><h3>Nieobecni w tym tygodniu</h3><span class="tag">{num(n_votes)} głosowań w 7 dni</span></header>
  <h4>Najwięcej opuszczonych głosowań w ostatnich 7 dniach</h4><ol class="rows">{li}</ol>
  <div class="zero"><span class="big">{full}</span><span>posłów wzięło udział we wszystkich głosowaniach z ostatnich 7 dni.</span></div>
  <p class="bnote">Głosowania z dni posiedzeń w ostatnim tygodniu według API Sejmu. „Bez uspr.” to opuszczone głosowania w dniach bez usprawiedliwienia (usprawiedliwienie bywa dopisywane z opóźnieniem).</p>
</article>""")

    # 3. puste konto
    empty = [r for r in rows if not r["int"] and not r["q"] and (not has_speech or not r.get("sp"))]
    if rows:
        zs = sorted(empty, key=lambda r: r["s"])
        lst = ('<details class="zlist"><summary>Pokaż, kto to jest ▾</summary><ul>' + "".join(
            f'<li><a href="posel/{r["id"]}.html">{e(r["n"])}</a> <small>{e(r["c"])}</small></li>' for r in zs) + '</ul></details>') if zs else ""
        what = "ani jednej interpelacji, ani jednego zapytania pisemnego i ani jednego wystąpienia na sali plenarnej" if has_speech \
            else "ani jednej interpelacji i ani jednego zapytania pisemnego"
        out.append(f"""<article class="board" id="tablica-puste-konto">
  <header><h3>Puste konto</h3><span class="tag">{len(rows)} posłów w grze</span></header>
  <div class="zero"><span class="big">{len(empty)}</span><span>posłów nie złożyło w tej kadencji {what}.</span></div>
  {lst}
  <p class="bnote">Głosowania i praca w komisjach nie są tu liczone. Członkowie rządu nie składają interpelacji ani zapytań, bo to pytania do rządu. Marszałek i wicemarszałkowie prowadzą obrady, czego nie liczymy jako wystąpień.</p>
</article>""")
    return "\n".join(out)
