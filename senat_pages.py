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
    body = f"""<section class="hero">
  <p class="kicker">Senat XI kadencji</p>
  <h1>Kto w Senacie naprawdę pracuje?</h1>
  <p class="lead">Frekwencja w głosowaniach, wystąpienia i oświadczenia majątkowe senatorów. Dane ze stron senat.gov.pl, odświeżane codziennie.</p>
  <form class="bigsearch" role="search" onsubmit="return false"><input id="q" type="search" placeholder="Szukaj senatora, np. nazwisko albo klub" aria-label="Szukaj senatora" autocomplete="off"></form>
  <ul class="cards hits" id="hits" hidden></ul><p id="none" class="note" hidden>Nie znaleziono senatora.</p>
</section>
<section class="boards">{boards}</section>
<section class="results" id="wszyscy"><h2>Wszyscy senatorowie ({len(sen)})</h2>
  <ul class="cards grid" id="list">{''.join(item(s) for s in lst)}</ul></section>
<script>
{{
  const q = document.getElementById('q'), hits = document.getElementById('hits'), none = document.getElementById('none');
  const items = [...document.querySelectorAll('#list li')];
  const fold = s => s.toLowerCase().replace(/[ąćęłńóśźż]/g, c => ({{'ą':'a','ć':'c','ę':'e','ł':'l','ń':'n','ó':'o','ś':'s','ź':'z','ż':'z'}})[c]);
  let found = [];
  q.addEventListener('input', () => {{
    const t = fold(q.value.trim()).split(/\\s+/).filter(Boolean);
    found = t.length ? items.filter(li => t.every(w => li.dataset.k.includes(w))) : [];
    hits.replaceChildren(...found.slice(0, 12).map(li => li.cloneNode(true)));
    hits.hidden = !found.length; none.hidden = !t.length || found.length > 0;
  }});
  q.addEventListener('keydown', ev => {{ if (ev.key === 'Enter' && found.length) location.href = found[0].querySelector('a').href; }});
}}
</script>"""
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
