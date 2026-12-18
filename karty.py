"""Karty „Najważniejsze teraz” na górze strony głównej (przesuwane palcem na telefonie).

Każda karta to jedna duża liczba z oficjalnych danych i krótka lista. Karta, dla której brak danych,
nie jest pokazywana. Karta „Sprawdzone” to osobna analiza wypowiedzi (nie dane Sejmu): wypełnia ją
przeglądarka z aplikacji MyOwnAi, a gdy nie ma analiz, karta zostaje ukryta."""
import odpowiedzi
from transfery import plural


def _card(cls, kicker, n, title, rows, link, label, extra=""):
    li = "".join(f"<li><span>{a}</span>{b}</li>" for a, b in rows)
    big = " long" if len(str(n)) > 4 else ""
    return (f'<article class="cd {cls}"{extra}><span class="k">{kicker}</span><b class="n{big}">{n}</b><h3>{title}</h3>'
            f'{"<ul>" + li + "</ul>" if li else ""}<a class="go" href="{link}">{label} →</a></article>')


def immunity(imm, e, pdate):
    if not imm:
        return ""
    yes = sum(1 for r in imm if r["status"] == "zgoda Sejmu")
    wait = sum(1 for r in imm if r["status"] == "w toku")
    pill = {"zgoda Sejmu": "z", "w toku": "t"}
    def who(r):
        return f'<a href="posel/{r["mp_id"]}.html">{e(r["mp"])}</a>' if r.get("mp_id") else e(r["mp"] or "poseł")
    rows = [(f'{who(r)}<small>{e(r["kind"])} · {pdate(r["decided"] or r["date"])}</small>',
             f'<span class="pill {pill.get(r["status"], "o")}">{e(r["status"])}</span>') for r in imm[:2]]
    return _card("r", "Immunitety", yes, f'{plural(yes, "zgoda", "zgody", "zgód")} Sejmu na postępowanie wobec posła'
                 f'{f", {wait} w toku" if wait else ""}', rows, "immunitety.html", "Wszystkie sprawy")


def government(all_inter, e, num):
    if not any("answerDelayedDays" in it for it in all_inter or []):
        return ""
    n = sum(1 for it in all_inter if odpowiedzi.late(it))
    if not n:
        return ""
    agg = odpowiedzi.by_recipient(all_inter)
    top = sorted(((k, a) for k, a in agg.items() if a[0]), key=lambda x: (-x[1][0], -x[1][1], x[0]))[:3]
    rows = [(e(k), f"<b>{num(a[0])}</b>") for k, a in top]
    return _card("r", "Praca rządu", num(n), f'{plural(n, "interpelacja", "interpelacje", "interpelacji")} z odpowiedzią po terminie',
                 rows, "#tablica-odpowiedzi", "Kto się spóźnia")


def facts():
    return ('<article class="cd y" id="cd-facts" hidden><span class="k">Sprawdzone · osobna analiza, nie dane Sejmu</span>'
            '<b class="n">0</b><h3>analiz nagłówków w ostatnich 7 dniach</h3><ul></ul>'
            '<a class="go" href="sprawdzone.html">Uzasadnienia i źródła →</a></article>')


def attendance(avg, trows, num, zone=0.10):
    if avg.get("mean") is None:
        return ""
    pct = sorted(r["pct"] for r in trows if r.get("pct") is not None)
    rows = []
    if pct:
        z = max(1, round(len(pct) * zone))
        up = sum(1 for v in pct if sum(1 for x in pct if x > v) < z)
        down = sum(1 for v in pct if sum(1 for x in pct if x < v) < z)
        rows = [("strefa awansu", f"<b>{num(up)} {plural(up, 'poseł', 'posłów', 'posłów')}</b>"),
                ("strefa spadkowa", f"<b>{num(down)} {plural(down, 'poseł', 'posłów', 'posłów')}</b>")]
    return _card("g", "Frekwencja", f'{num(avg["mean"], 1)}%', "średnia frekwencja w głosowaniach Sejmu", rows, "tabela.html", "Pełna tabela")


def transfers(mv, names, labels, e, pdate):
    if not mv:
        return ""
    mid, d, fr, to = mv[0]
    rows = []
    if mid in names:
        rows = [(f'<a href="posel/{mid}.html">{e(names[mid])}</a><small>{pdate(d)}</small>',
                 f'<span class="pill o">{e(labels.get(fr, fr))} → {e(labels.get(to, to)) if to else "poza klubem"}</span>')]
    n = len(mv)
    return _card("", "Transfery", n, f'{plural(n, "zmiana", "zmiany", "zmian")} klubu w tej kadencji', rows, "#tablica-transfery", "Okno transferowe")


def section(cards, sprawdz_url, title="Najważniejsze teraz"):
    cards = [c for c in cards if c]
    if not cards:
        return ""
    dots = '<i class="on"></i>' + "<i></i>" * (len(cards) - 1)
    return f"""<section class="swipe" aria-label="{title}">
  <h2>{title} <span aria-hidden="true">przesuń →</span></h2>
  <div class="deck" tabindex="0">{"".join(cards)}</div>
  <div class="pg" aria-hidden="true">{dots}</div>
</section>
<script>
{{
  const box = document.querySelector('.swipe .deck'), pg = document.querySelector('.swipe .pg');
  const sync = () => {{
    const cs = [...box.children].filter(c => !c.hidden);
    pg.innerHTML = cs.map(() => '<i></i>').join('');
    const x = box.scrollLeft + 8;
    let k = 0; cs.forEach((c, i) => {{ if (c.offsetLeft - box.offsetLeft <= x) k = i; }});
    if (box.scrollLeft + box.clientWidth >= box.scrollWidth - 4) k = cs.length - 1;
    pg.children[k]?.classList.add('on');
    pg.hidden = box.scrollWidth <= box.clientWidth + 4;
  }};
  box.addEventListener('scroll', () => requestAnimationFrame(sync), {{passive: true}});
  addEventListener('resize', sync); sync();
  const V = {{true: ['Prawda', 't'], mostly_true: ['Raczej prawda', 't'], misleading: ['Manipulacja', 'm'], false: ['Fałsz', 'f'], unverifiable: ['Nie do zweryfikowania', 'o']}};
  const E = s => String(s ?? '').replace(/[&<>"']/g, c => ({{'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}})[c]);
  const card = document.getElementById('cd-facts');
  if (card) fetch('{sprawdz_url}/public/sprawdzone.json').then(r => r.ok ? r.json() : {{items: []}}).then(d => {{
    const items = d.items || [];
    if (!items.length) return;
    const wk = items.filter(i => i.decided_at * 1000 > Date.now() - 7 * 864e5).length;
    const n = wk || items.length, pl = n === 1 ? 'analiza' : (n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20)) ? 'analizy' : 'analiz';
    card.querySelector('b.n').textContent = n;
    card.querySelector('h3').textContent = wk ? pl + ' nagłówków w ostatnich 7 dniach' : 'najnowsze analizy nagłówków';
    card.querySelector('ul').innerHTML = items.slice(0, 3).map(i => {{ const v = V[i.verdict] || [i.verdict, 'o'];
      return `<li><span class="t2">${{E(i.title)}}</span><span class="v ${{v[1]}}">${{E(v[0])}}</span></li>`; }}).join('');
    card.hidden = false; sync();
  }}).catch(() => {{}});
}}
</script>"""
