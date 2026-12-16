"""Interpelacje bez odpowiedzi w terminie.

Źródło: lista /interpellations z API Sejmu. Pole answerDelayedDays mówi, o ile dni odpowiedź jest
spóźniona (0, gdy odpowiedź przyszła albo termin jeszcze nie minął). recipientDetails podaje
to samo dla każdego adresata osobno, a replies[].prolongation oznacza prośbę o przedłużenie terminu.
To dane o pracy rządu (adresatów), a nie posła: poseł nie ma wpływu na termin odpowiedzi."""


def late(it):
    return int(it.get("answerDelayedDays") or 0) > 0


def per_mp(inter):
    """Poseł -> liczba jego interpelacji, na które odpowiedź jest dziś spóźniona."""
    return {mid: sum(1 for it in items if late(it)) for mid, items in inter.items()}


def by_recipient(all_inter):
    """Adresat -> (liczba spóźnionych odpowiedzi, najdłuższe opóźnienie w dniach, liczba wszystkich)."""
    agg = {}
    for it in all_inter:
        for r in it.get("recipientDetails") or []:
            name = (r.get("name") or "").strip()
            if not name:
                continue
            a = agg.setdefault(name, [0, 0, 0])
            a[2] += 1
            d = int(r.get("answerDelayedDays") or 0)
            if d > 0:
                a[0] += 1
                a[1] = max(a[1], d)
    return agg


def board(all_inter, e, num):
    if not any("answerDelayedDays" in it for it in all_inter):
        return ""  # lista z API nie ma pola opóźnienia: nie pokazujemy tablicy
    agg = by_recipient(all_inter)
    top = sorted(((n, a) for n, a in agg.items() if a[0]), key=lambda x: (-x[1][0], -x[1][1], x[0]))[:5]
    n_late = sum(1 for it in all_inter if late(it))
    if not top:
        return ""
    mx = top[0][1][0]
    rows = "".join(f'<li class="cl"><span class="lab">{e(n)}</span><span class="track"><span class="fill" style="width:{100 * a[0] / mx:.1f}%"></span></span>'
                   f'<span class="num">{num(a[0])}</span></li>' for n, a in top)
    return f"""<article class="board" id="tablica-odpowiedzi">
  <header><h3>Rząd spóźnia się z odpowiedzią</h3><span class="tag">{num(n_late)} {"interpelacja" if n_late == 1 else "interpelacje" if n_late % 10 in (2, 3, 4) and n_late % 100 not in (12, 13, 14) else "interpelacji"} po terminie</span></header>
  <h4>Najwięcej spóźnionych odpowiedzi</h4><ol class="clubs late">{rows}</ol>
  <p class="more"><a href="tabela.html?sort=late">Pełna tabela: czyje pytania czekają →</a></p>
  <p class="bnote">Interpelacje, na które odpowiedź jest dziś po terminie, według pola „answerDelayedDays” w API Sejmu. Liczba przy adresacie to spóźnione odpowiedzi tego adresata. To dane o pracy rządu, nie posła.</p>
</article>"""
