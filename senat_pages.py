"""Strony Senatu: tablice wyników i karty senatorów (wywoływane z build.py)."""
import re
from html import escape


def build_senate(out, page, e, num, pdate, fold, sen, photos, log):
    """sen: lista słowników z senat.collect(); photos: zbiór id ze zdjęciem."""
    (out / "senat").mkdir(exist_ok=True)
    act = [s for s in sen if not s["inactive"]]
    per = {s["id"]: s["pct"] for s in sen if s["pct"] is not None and s["votes_total"] > 0}
    mean = sum(per.values()) / len(per) if per else None
    club = {}
    for s in sen:
        if s["id"] in per and not s["inactive"]:
            club.setdefault(s["club"], []).append(per[s["id"]])
    club_mean = {c: sum(v) / len(v) for c, v in club.items() if len(v) >= 3}
    ranked = sorted(per.values(), reverse=True)
    rank = {sid: 1 + sum(1 for x in ranked if x > p + 1e-9) for sid, p in per.items()}

    def img(s, w, h, up="../", cls="", alt=""):
        src = f"{up}img/s{s['id']}.jpg" if s["id"] in photos else f"{up}assets/brak-zdjecia.svg"
        return f'<img{cls} src="{src}" alt="{escape(alt)}" width="{w}" height="{h}" loading="lazy">'

    def row(pos, s, val, sub, kind):
        medal = f" m{pos}" if kind == "top" and pos <= 3 else ""
        return (f'<li class="br {kind}{medal}"><span class="pos">{pos}</span>'
                f'<a class="who" href="{s["id"]}.html">{img(s, 40, 50)}'
                f'<span><b>{e(s["name"])}</b><small>{e(s["club"])} · okręg {e(s["district"] or "")}</small></span></a>'
                f'<span class="val">{val}<small>{sub}</small></span></li>')

    elig = [s for s in act if s["id"] in per and s["votes_total"] >= 300]
    best = sorted(elig, key=lambda s: (-per[s["id"]], fold(s["name"])))[:3]
    worst = list(reversed(sorted(elig, key=lambda s: (per[s["id"]], fold(s["name"])))[:5]))
    n = len(elig)
    pct = lambda s: f"{num(per[s['id']], 1)}%"
    miss = lambda s: f"{num(s['votes_total'] - s['votes_voted'])} nieob."
    sp_top = sorted([s for s in act if s["speeches"]], key=lambda s: (-len(s["speeches"]), fold(s["name"])))[:3]
    sp_zero = [s for s in act if not s["speeches"]]

    import extra
    cnt = {}
    for x in act:
        cnt[x["club"]] = cnt.get(x["club"], 0) + 1
    seats = extra.seats_board("Podział mandatów w Senacie", sorted(cnt.items(), key=lambda kv: -kv[1]), 100, e,
                              "Senatorowie według klubów, na podstawie stron senat.gov.pl.", "senat-mandaty")
    boards = seats + f"""<article class="board wide" id="senat-frekwencja">
  <header><h3>Senat: frekwencja w głosowaniach</h3><span class="tag">średnia Senatu {num(mean or 0, 1)}%</span></header>
  <div class="split">
    <div><h4>Top 3</h4><ol class="rows">{''.join(row(i + 1, s, pct(s), f"{num(s['votes_voted'])} głosów", "top") for i, s in enumerate(best))}</ol></div>
    <div><h4>Ostatnia piątka</h4><ol class="rows">{''.join(row(n - len(worst) + 1 + i, s, pct(s), miss(s), "last") for i, s in enumerate(worst))}</ol>
    <p class="bnote">Strona Senatu nie podaje, które nieobecności usprawiedliwiono. W rankingu tylko senatorowie z co najmniej 300 głosowaniami.</p></div>
  </div>
</article>
<article class="board" id="senat-wystapienia">
  <header><h3>Wystąpienia na sali obrad</h3></header>
  <h4>Top 3</h4><ol class="rows">{''.join(row(i + 1, s, num(len(s["speeches"])), "wystąpień", "top") for i, s in enumerate(sp_top))}</ol>
  <div class="zero"><span class="big">{len(sp_zero)}</span><span>senatorów nie zabrało głosu na posiedzeniu Senatu w tej kadencji.</span></div>
</article>
<article class="board" id="senat-kluby">
  <header><h3>Kluby w Senacie: średnia frekwencja</h3></header>
  <ol class="clubs">{''.join(f'<li class="cl"><span class="lab">{e(c)}</span><span class="track"><span class="fill" style="width:{p:.2f}%"></span></span><span class="num">{num(p, 1)}%</span></li>' for c, p in sorted(club_mean.items(), key=lambda kv: -kv[1]))}</ol>
  <p class="bnote">Kluby z co najmniej 3 senatorami.</p>
</article>"""

    def item(s):
        key = fold(f"{s['name']} {s['club']} okreg {s['district'] or ''}")
        return (f'<li data-k="{e(key)}"><a href="{s["id"]}.html">{img(s, 48, 60)}'
                f'<span><strong>{e(s["name"])}</strong><small>{e(s["club"])} · okręg nr {e(s["district"] or "")}'
                f'{" · mandat wygasł" if s["inactive"] else ""}</small></span></a></li>')

    lst = sorted(sen, key=lambda s: fold(s["name"].split()[-1]))
    from datetime import date
    import karty
    from transfery import plural
    sen_w = lambda k: plural(k, "senator", "senatorów", "senatorów")
    cards = []
    if mean is not None:
        rows = []
        if elig:
            z = max(1, round(len(elig) * 0.10))
            vals = [per[x["id"]] for x in elig]
            up = sum(1 for v in vals if sum(1 for x in vals if x > v) < z)
            down = sum(1 for v in vals if sum(1 for x in vals if x < v) < z)
            rows = [("strefa awansu", f"<b>{num(up)} {sen_w(up)}</b>"), ("strefa spadkowa", f"<b>{num(down)} {sen_w(down)}</b>")]
        cards.append(karty._card("g", "Frekwencja", f"{num(mean, 1)}%", "średnia frekwencja w głosowaniach Senatu", rows, "#senat-frekwencja", "Top 3 i ostatnia piątka"))
    absent = sorted([x for x in elig if x["votes_total"] > x["votes_voted"]], key=lambda x: (-(x["votes_total"] - x["votes_voted"]), fold(x["name"])))
    if absent:
        a0 = absent[0]
        k = a0["votes_total"] - a0["votes_voted"]
        rows = [(f'<a href="{x["id"]}.html">{e(x["name"])}</a><small>{e(x["club"])}</small>', f"<b>{num(x['votes_total'] - x['votes_voted'])}</b>") for x in absent[1:3]]
        cards.append(karty._card("r", "Najwięcej nieobecności", num(k),
                                 f'{plural(k, "głosowanie", "głosowania", "głosowań")} bez udziału: <a href="{a0["id"]}.html">{e(a0["name"])}</a> ({e(a0["club"])})',
                                 rows, "#senat-frekwencja", "Ostatnia piątka"))
    if act:
        rows = [(f'<a href="{x["id"]}.html">{e(x["name"])}</a><small>najwięcej wystąpień</small>', f"<b>{num(len(x['speeches']))}</b>") for x in sp_top[:2]]
        cards.append(karty._card("y", "Na mównicy", num(len(sp_zero)), f"{sen_w(len(sp_zero))} bez wystąpienia na posiedzeniu Senatu", rows, "#senat-wystapienia", "Wystąpienia"))
    if len(club_mean) >= 2:
        cl = sorted(club_mean.items(), key=lambda kv: -kv[1])
        rows = [(e(c), f"<b>{num(p, 1)}%</b>") for c, p in (cl[0], cl[-1])]
        cards.append(karty._card("", "Kluby", f"{num(cl[0][1] - cl[-1][1], 1)} pp",
                                 "różnicy w średniej frekwencji między klubami (najwyższa i najniższa)", rows, "#senat-kluby", "Wszystkie kluby"))
    if act:
        dk = sum(1 for x in act if x["declarations"])
        cards.append(karty._card("", "Oświadczenia majątkowe", f"{num(dk)}/{num(len(act))}",
                                 "senatorów ma oświadczenie na stronie Senatu", [], "#wszyscy", "Karty senatorów"))
    front = karty.section(cards, "", "Senat w liczbach")
    body = f"""<section class="arena slim">
  <div class="arena-sky" data-depth="0.5" aria-hidden="true"></div>
  <div class="arena-copy">
    <p class="kicker">Senat XI kadencji, stan na {date.today().strftime('%d.%m.%Y')}</p>
    <h1>Kto w Senacie naprawdę pracuje?</h1>
  </div>
</section>
{front}
<nav class="jump scroll"><a href="#senat-frekwencja">Frekwencja</a><a href="#senat-wystapienia">Na mównicy</a><a href="#senat-kluby">Kluby</a><a href="#senat-mandaty">Mandaty</a><a href="#wszyscy">Wszyscy senatorowie</a><a href="../index.html">← Sejm</a></nav>
<section class="boards">{boards}</section>
<section class="results" id="wszyscy"><h2>Wszyscy senatorowie ({len(sen)})</h2>
  <ul class="cards grid" id="list">{''.join(item(s) for s in lst)}</ul></section>"""
    (out / "senat" / "index.html").write_text(page("Kto w Senacie naprawdę pracuje?", body, depth=1, path="senat/"), encoding="utf-8")

    for s in sen:
        sid = s["id"]
        p = per.get(sid)
        bars = ""
        if p is not None:
            rows = [(s["name"].split()[-1], p, "me")]
            if mean:
                rows.append(("Średnia Senatu", mean, "avg"))
            if s["club"] in club_mean:
                rows.append((f"Średnia klubu {s['club']}", club_mean[s["club"]], "avg"))
            bars = '<div class="bars">' + "".join(
                f'<div class="row"><span class="lab">{e(l)}</span><span class="track"><span class="fill {c}" style="width:{v:.2f}%"></span></span><span class="num">{num(v, 1)}%</span></div>' for l, v, c in rows) + "</div>"
            absent = [d for d in s["days"] if d["total"] and d["voted"] == 0]
            gl = f"""<div class="kpis">
    <div class="kpi big"><span class="v">{num(p, 1)}%</span><span class="l">głosowań z udziałem senatora ({num(s["votes_voted"])} z {num(s["votes_total"])})</span></div>
    <div class="kpi"><span class="v">{num(s["votes_total"] - s["votes_voted"])}</span><span class="l">opuszczonych głosowań</span></div>
    <div class="kpi"><span class="v">{rank[sid]}.</span><span class="l">miejsce na {len(per)} senatorów pod względem frekwencji</span></div>
  </div>{bars}
  <p class="src">Źródło: <a href="https://www.senat.gov.pl/sklad/senatorowie/aktywnosc-glosowania,{sid},11.html">senat.gov.pl, głosowania senatora</a>. Senat nie podaje, które nieobecności były usprawiedliwione.</p>"""
            if absent:
                gl += ('<details><summary>Dni, w których senator nie oddał żadnego głosu (' + str(len(absent)) + ')</summary><table class="stack"><thead><tr><th>Data</th><th>Posiedzenie</th><th>Opuszczone głosowania</th></tr></thead><tbody>'
                       + "".join(f'<tr><td data-l="Data">{pdate(d["date"])}</td><td data-l="Posiedzenie">{d["sitting"]}</td><td data-l="Opuszczone" class="n">{d["total"]}</td></tr>' for d in reversed(absent))
                       + "</tbody></table></details>")
        else:
            gl = "<p>Brak danych o głosowaniach.</p>"

        com = ("<ul class=\"plain\">" + "".join(f"<li>{e(c)}</li>" for c in s["committees"]) + "</ul>") if s["committees"] else "<p>Brak danych o komisjach.</p>"
        sp = s["speeches"]
        sp_html = "".join(f'<li>{e(x["topic"])}<small>{pdate(x["date"])} · posiedzenie {x["sitting"]}{(" · " + e(dedupe(x["stage"]))) if x["stage"] else ""}</small></li>' for x in sp[:8])
        decl = "".join(f'<li><a href="{e(d["url"])}">{e(d["label"])}</a></li>' for d in s["declarations"])
        body = f"""<section class="band mp">
  {img(s, 112, 140, cls=' class="portrait"', alt=(s["name"] + ", zdjęcie z Senatu") if s["id"] in photos else "")}
  <div><h1>{e(s["name"])}</h1>
    <p class="meta">Senator XI kadencji · {e(s["club_full"] or s["club"])} · okręg wyborczy nr {e(s["district"] or "")}</p>
    {'<p class="warn">Mandat wygasł.</p>' if s["inactive"] else ''}
  </div>
</section>
<nav class="jump scroll"><a href="#glosowania">Głosowania</a><a href="#komisje">Komisje</a><a href="#wystapienia">Wystąpienia</a><a href="#majatek">Oświadczenia majątkowe</a></nav>
<section class="band" id="glosowania"><h2>Udział w głosowaniach</h2>{gl}</section>
<section class="band" id="komisje"><h2>Komisje senackie</h2>{com}</section>
<section class="band" id="wystapienia"><h2>Wystąpienia na posiedzeniach Senatu</h2>
  <div class="kpis"><div class="kpi big"><span class="v">{num(len(sp))}</span><span class="l">wystąpień w tej kadencji</span></div></div>
  {('<h3>Ostatnie</h3><ul class="plain">' + sp_html + '</ul>') if sp else ''}
  <p class="src">Źródło: <a href="https://www.senat.gov.pl/sklad/senatorowie/aktywnosc,{sid},11.html">senat.gov.pl, aktywność senatora</a>. Senat oznacza tę funkcję jako testową.</p>
</section>
<section class="band" id="majatek"><h2>Oświadczenia majątkowe</h2>
  {('<ul class="plain">' + decl + '</ul>') if decl else '<p>Brak oświadczeń na stronie Senatu.</p>'}
  <p class="src">Skany publikuje Senat. W kolejnej wersji planujemy pokazywać najważniejsze kwoty.</p>
</section>"""
        (out / "senat" / f"{sid}.html").write_text(page(s["name"], body, depth=1, desc=f"Aktywność senatora {s['name']} w Senacie XI kadencji.", path=f"senat/{sid}.html"), encoding="utf-8")
    log(f"Senat: {len(sen)} stron, średnia {mean and round(mean, 1)}%")
    return {"mean": mean, "n": len(sen)}


def dedupe(stage):
    w = stage.split()
    half = len(w) // 2
    return " ".join(w[:half]) if len(w) % 2 == 0 and w[:half] == w[half:] else stage
