"""Pełna tabela ligowa posłów: wszystkie wskaźniki w jednej tabeli, sortowanie po każdej kolumnie,
filtry (klub, województwo, okręg, nazwisko) i strefy jak w lidze sportowej.

Strefy (rozwiązanie bazowe, do doprecyzowania w metodologii):
- strefa awansu: miejsce w pierwszych 10% posłów sklasyfikowanych w danej kolumnie,
- strefa spadkowa: wynik, od którego gorszy ma mniej niż 10% sklasyfikowanych posłów.
Remisy liczymy jak w sporcie (1, 2, 2, 4): ten sam wynik daje to samo miejsce i tę samą strefę.
Miejsce i strefa są zawsze liczone na tle całego Sejmu, także gdy włączony jest filtr.

Tablica pokazuje wyłącznie twarde dane o aktywności z API Sejmu. Wyniki analizy wypowiedzi
(prawda / fałsz / manipulacja) celowo tu nie trafiają."""
import json
from pathlib import Path

ZONE = 0.10  # szerokość strefy awansu i strefy spadkowej (ułamek sklasyfikowanych posłów)


def okr_voivodeships(root):
    """Numer okręgu -> województwo, z mapy gmin (data/okregi.json)."""
    try:
        gm = json.loads((Path(root) / "data" / "okregi.json").read_text(encoding="utf-8"))
        return {int(g[4]): g[3] for g in gm}
    except Exception:
        return {}


def rows(mps, stats, inter, quest, coms, speech, photos, min_votes, week_ago, okr_woj, extra=None):
    """Wiersze tabeli (tylko posłowie z aktywnym mandatem). None = brak klasyfikacji w kolumnie."""
    out = []
    for m in mps:
        if not m.get("active"):
            continue
        mid = m["id"]
        s = stats.get(mid)
        ok = bool(s and s["total"] >= min_votes)
        pok = bool(s and s.get("prev_pct") is not None and s.get("prev_total", 0) >= min_votes)
        i, q = inter.get(mid, []), quest.get(mid, [])
        sp = (speech or {}).get(mid) or {}
        out.append({
            "id": mid, "n": f'{m["firstName"]} {m["lastName"]}', "s": m["lastName"],
            "c": m.get("club") or "niezrzeszeni", "o": m.get("districtNum"), "on": m.get("districtName") or "",
            "w": okr_woj.get(int(m["districtNum"])) if m.get("districtNum") else m.get("voivodeship") or "",
            "ph": mid in photos,
            "pct": round(s["pct"], 2) if ok else None,
            "ub": (s["missed"] - s["excused"]) if ok else None,
            "mis": s["missed"] if ok else None,
            "wt": s.get("wk_total", 0) if s else 0, "wm": s.get("wk_missed", 0) if s else 0, "wu": s.get("wk_unexc", 0) if s else 0,
            "int": len(i), "q": len(q),
            "sp": round(sp.get("min", 0)) if speech is not None else None,
            "kom": len([c for c in coms.get(mid, []) if not c.get("leave")]),
            # stan sprzed tygodnia (strzałki awansu i spadku)
            "p_pct": round(s["prev_pct"], 2) if pok else None,
            "p_int": sum(1 for x in i if (x.get("sentDate") or "9") <= week_ago),
            "p_q": sum(1 for x in q if (x.get("sentDate") or "9") <= week_ago),
        })
        # kolumny informacyjne (bez stref): zgodność z klubem, wstrzymania, zmiany klubu, spóźnione odpowiedzi
        for k, vals in (extra or {}).items():
            out[-1][k] = vals.get(mid) if vals is not None else None
    return out


def body(data, e, updated, week_ago_txt, mean_pct, has_speech=True):
    has = lambda k: any(r.get(k) is not None for r in data)
    cols = [
        # klucz, nagłówek, lepiej = większa (1) / mniejsza (-1) / kolumna informacyjna bez stref (0), opis
        ("pct", "Frekwencja", 1, "Udział w głosowaniach w tej kadencji"),
        ("ub", "Bez uspr.", -1, "Opuszczone głosowania bez usprawiedliwienia (mniej = lepiej)"),
        ("int", "Interpelacje", 1, "Złożone interpelacje"),
        ("q", "Zapytania", 1, "Złożone zapytania pisemne"),
    ]
    if has_speech:
        cols.append(("sp", "Mównica", 1, "Łączny czas wystąpień na sali plenarnej"))
    cols.append(("kom", "Komisje", 1, "Komisje, w których poseł zasiada obecnie"))
    info = [("agree", "Zgodność z klubem", "Odsetek głosów zgodnych z większością własnego klubu. Kolumna informacyjna: ani wysoka, ani niska zgodność nie jest lepsza."),
            ("abst", "Wstrzymał się", "Ile razy poseł wstrzymał się od głosu. Kolumna informacyjna."),
            ("tr", "Zmiany klubu", "Ile razy poseł wyszedł z klubu albo koła w tej kadencji. Kolumna informacyjna."),
            ("late", "Czeka na odp.", "Interpelacje posła, na które rząd spóźnia się z odpowiedzią. To dane o pracy rządu, nie posła.")]
    cols += [(k, t, 0, h) for k, t, h in info if has(k)]
    js_cols = json.dumps([{"k": k, "t": t, "d": d} for k, t, d, _ in cols], ensure_ascii=False)
    ths = "".join(f'<th scope="col" class="n{" info" if d == 0 else ""}"><button type="button" data-k="{k}" title="{e(h)}">{e(t)}</button></th>' for k, t, d, h in cols)
    clubs = sorted({r["c"] for r in data}, key=lambda c: (-sum(1 for r in data if r["c"] == c), c))
    wojs = sorted({r["w"] for r in data if r["w"]})
    opt = lambda xs: "".join(f'<option value="{e(x)}">{e(x)}</option>' for x in xs)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f"""<section class="league" aria-labelledby="lg-h">
  <p class="kicker">Stan na {e(updated)} · {len(data)} posłów z aktywnym mandatem</p>
  <h1 id="lg-h">Tabela ligowa Sejmu</h1>
  <p class="lead">Wszyscy posłowie w jednej tabeli. Kliknij nagłówek kolumny, żeby ułożyć tabelę według tej dyscypliny. Miejsce i strefa liczone są zawsze na tle całego Sejmu. Kolumny oznaczone kropką są informacyjne: można według nich ułożyć tabelę, ale nie mają stref.</p>
  <form class="lg-filters" onsubmit="return false">
    <label>Szukaj<input type="search" id="lg-q" placeholder="nazwisko" autocomplete="off"></label>
    <label>Twoja miejscowość<input type="search" id="lg-m" placeholder="np. Gromadka" autocomplete="off"><small id="lg-mh" class="lg-mh" aria-live="polite"></small></label>
    <label>Klub<select id="lg-c"><option value="">wszystkie</option>{opt(clubs)}</select></label>
    <label>Województwo<select id="lg-w"><option value="">wszystkie</option>{opt(wojs)}</select></label>
    <label>Okręg<select id="lg-o"><option value="">wszystkie</option></select></label>
    <div class="lg-zones" role="group" aria-label="Strefa">
      <button type="button" data-z="" aria-pressed="true">Wszyscy</button>
      <button type="button" data-z="up" aria-pressed="false">Strefa awansu</button>
      <button type="button" data-z="down" aria-pressed="false">Strefa spadkowa</button>
    </div>
  </form>
  <p class="lg-legend"><span><span class="sw up"></span> strefa awansu: najlepsze 10% w wybranej dyscyplinie</span> <span><span class="sw down"></span> strefa spadkowa: najsłabsze 10%</span> <span class="lg-count" id="lg-count" aria-live="polite"></span></p>
  <div class="lg-wrap">
  <table class="lg" id="lg">
    <thead><tr><th scope="col" class="pos">#</th><th scope="col" class="who">Poseł</th>{ths}</tr></thead>
    <tbody></tbody>
  </table>
  </div>
  <p class="src">Dane: API Sejmu RP, stan na {e(updated)}. Średnia frekwencja Sejmu: {e(mean_pct)}. Strzałki przy miejscu: awans (▲) albo spadek (▼) od {e(week_ago_txt)} (frekwencja, interpelacje, zapytania). Frekwencję i nieobecności bez usprawiedliwienia klasyfikujemy tylko u posłów, którzy mieli co najmniej 300 głosowań; pozostali mają kreskę. Remis: ten sam wynik daje to samo miejsce. Ministrowie i wiceministrowie głosują rzadziej z powodu obowiązków w rządzie i nie składają interpelacji. Liczby nie mówią o jakości pracy. Szczegóły: <a href="o-serwisie.html">jak liczymy</a>.</p>
</section>
<script>
{{
  const D = {payload};
  const C = {js_cols};
  const Z = {ZONE};
  const $ = s => document.querySelector(s);
  const fold = s => (s || '').toLowerCase().replace(/[ąćęłńóśźż]/g, c => ({{'ą':'a','ć':'c','ę':'e','ł':'l','ń':'n','ó':'o','ś':'s','ź':'z','ż':'z'}})[c]);
  const E = s => String(s ?? '').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}})[c]);
  const nf = (v, d = 0) => v.toLocaleString('pl-PL', {{minimumFractionDigits: d, maximumFractionDigits: d}});
  const fmt = (k, v) => v == null ? '–' : k === 'pct' || k === 'agree' ? nf(v, 1) + '%' : k === 'sp' ? (v >= 60 ? Math.floor(v / 60) + ' h ' + String(v % 60).padStart(2, '0') + ' min' : v + ' min') : nf(v);
  // miejsca (1, 2, 2, 4) i strefy dla każdej kolumny, na tle całego Sejmu
  const R = {{}};
  const rankOf = (key, dir) => {{
    const vals = D.filter(r => r[key] != null).map(r => r[key] * dir).sort((a, b) => b - a);
    const n = vals.length, zone = Math.max(1, Math.round(n * Z));
    const better = v => {{ let lo = 0, hi = n; while (lo < hi) {{ const m = (lo + hi) >> 1; if (vals[m] > v) lo = m + 1; else hi = m; }} return lo; }};
    const worse = v => {{ let lo = 0, hi = n; while (lo < hi) {{ const m = (lo + hi) >> 1; if (vals[m] >= v) lo = m + 1; else hi = m; }} return n - lo; }};
    return {{n, zone, better, worse}};
  }};
  for (const c of C) {{
    const dir = c.d || 1, cur = rankOf(c.k, dir), prevKey = 'p_' + c.k, hasPrev = D.some(r => prevKey in r);
    const prev = hasPrev ? rankOf(prevKey, c.d) : null;
    const m = new Map();
    for (const r of D) {{
      if (r[c.k] == null) continue;
      const v = r[c.k] * dir, pos = cur.better(v) + 1, w = cur.worse(v);
      let mv = null;
      if (prev && c.d) mv = r[prevKey] == null ? 'new' : (prev.better(r[prevKey] * dir) + 1) - pos;
      m.set(r.id, {{pos, z: !c.d ? '' : pos <= cur.zone ? 'up' : w < cur.zone ? 'down' : '', mv}});
    }}
    R[c.k] = m;
  }}
  const st = {{k: 'pct', asc: false, c: '', w: '', o: '', q: '', z: ''}};
  const P = new URLSearchParams(location.search);
  if (C.some(c => c.k === P.get('sort'))) st.k = P.get('sort');
  st.asc = P.get('dir') === 'rev';
  for (const f of ['c', 'w', 'o', 'z']) if (P.get(f)) st[f] = P.get(f);
  const okrs = () => {{
    const xs = [...new Map(D.filter(r => !st.w || r.w === st.w).map(r => [String(r.o), r.on])).entries()].sort((a, b) => a[0] - b[0]);
    $('#lg-o').innerHTML = '<option value="">wszystkie</option>' + xs.map(([o, on]) => `<option value="${{o}}">${{o}}. ${{E(on)}}</option>`).join('');
    if (!xs.some(x => x[0] === st.o)) st.o = '';
    $('#lg-o').value = st.o;
  }};
  const mv = x => x == null ? '' : x === 'new' ? '<span class="mv new" title="nowość w tabeli">nowy</span>' : x > 0 ? `<span class="mv up" title="awans o ${{x}} w ciągu tygodnia">▲${{x}}</span>` : x < 0 ? `<span class="mv down" title="spadek o ${{-x}} w ciągu tygodnia">▼${{-x}}</span>` : '<span class="mv same" title="bez zmian od tygodnia">=</span>';
  let lastSort = null;
  const draw = () => {{
    const col = C.find(c => c.k === st.k), rk = R[st.k], t = fold(st.q).split(/\\s+/).filter(Boolean);
    let rows = D.filter(r => (!st.c || r.c === st.c) && (!st.w || r.w === st.w) && (!st.o || String(r.o) === st.o)
      && t.every(w => fold(r.n).includes(w)) && (!st.z || rk.get(r.id)?.z === st.z));
    const pos = r => rk.get(r.id)?.pos;
    rows.sort((a, b) => (pos(a) == null) - (pos(b) == null) || (st.asc ? -1 : 1) * ((pos(a) ?? 0) - (pos(b) ?? 0)) || fold(a.s).localeCompare(fold(b.s)));
    let lastZ = null;
    // FLIP: przy zmianie sortowania wiersze widoczne na ekranie przesuwają się na nowe miejsca
    const flip = st.k + st.asc !== lastSort && lastSort !== null && !matchMedia('(prefers-reduced-motion: reduce)').matches;
    lastSort = st.k + st.asc;
    const before = new Map();
    if (flip) for (const tr of $('#lg tbody').rows) {{ const y = tr.getBoundingClientRect().top; if (y > -200 && y < innerHeight + 200 && tr.dataset.id) before.set(tr.dataset.id, y); }}
    $('#lg tbody').innerHTML = rows.map(r => {{
      const x = rk.get(r.id), z = x?.z || '';
      const cut = lastZ !== null && z !== lastZ ? ' cut' : '';
      lastZ = z;
      return `<tr data-id="${{r.id}}" class="${{z ? 'z-' + z : ''}}${{cut}}"><td class="pos">${{x ? x.pos : '–'}}${{mv(x?.mv)}}</td>
<td class="who"><a href="posel/${{r.id}}.html"><img src="${{r.ph ? 'img/' + r.id + '.jpg' : 'assets/brak-zdjecia.svg'}}" alt="" width="32" height="40" loading="lazy"><span><b>${{E(r.n)}}</b><small>${{E(r.c)}} · okręg ${{r.o}}<i> ${{E(r.on)}}</i></small></span></a></td>
${{C.map(c => `<td class="n${{c.k === st.k ? ' on' : ''}}">${{fmt(c.k, r[c.k])}}</td>`).join('')}}</tr>`;
    }}).join('') || `<tr><td colspan="${{C.length + 2}}" class="empty">Nikt nie spełnia wybranych warunków.</td></tr>`;
    if (before.size) {{
      let n = 0;
      for (const tr of $('#lg tbody').rows) {{
        const y = tr.getBoundingClientRect().top;
        if (y > innerHeight + 200 || y < -200) continue;
        const y0 = before.get(tr.dataset.id), dy = y0 == null ? 40 : y0 - y;
        if (n++ > 60 || !dy) continue;
        tr.animate([{{transform: `translateY(${{dy}}px)`, opacity: y0 == null ? 0 : 1}}, {{transform: 'none', opacity: 1}}],
          {{duration: 520, easing: 'cubic-bezier(.2,.8,.2,1)', delay: Math.min(n * 6, 200)}});
      }}
    }}
    document.querySelectorAll('#lg th button').forEach(b => {{
      const on = b.dataset.k === st.k;
      b.closest('th').setAttribute('aria-sort', on ? (st.asc === ((col.d || 1) > 0) ? 'ascending' : 'descending') : 'none');
      b.classList.toggle('on', on);
    }});
    document.querySelectorAll('.lg-zones button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.z === st.z)));
    $('#lg-count').textContent = `Pokazano ${{rows.length}} z ${{D.length}} · ułożone według: ${{col.t}}${{st.asc ? ' (od końca)' : ''}}${{col.d ? '' : ' (kolumna informacyjna, bez stref)'}}`;
    const u = new URLSearchParams();
    if (st.k !== 'pct') u.set('sort', st.k);
    if (st.asc) u.set('dir', 'rev');
    for (const f of ['c', 'w', 'o', 'z']) if (st[f]) u.set(f, st[f]);
    history.replaceState(null, '', location.pathname + (u.toString() ? '?' + u : '') + location.hash);
  }};
  document.querySelectorAll('#lg th button').forEach(b => b.addEventListener('click', () => {{
    if (st.k === b.dataset.k) st.asc = !st.asc; else {{ st.k = b.dataset.k; st.asc = false; }}
    draw();
  }}));
  document.querySelectorAll('.lg-zones button').forEach(b => b.addEventListener('click', () => {{ st.z = b.dataset.z; draw(); }}));
  $('#lg-c').value = st.c; $('#lg-w').value = st.w; okrs();
  $('#lg-c').addEventListener('change', ev => {{ st.c = ev.target.value; draw(); }});
  $('#lg-w').addEventListener('change', ev => {{ st.w = ev.target.value; okrs(); draw(); }});
  $('#lg-o').addEventListener('change', ev => {{ st.o = ev.target.value; draw(); }});
  $('#lg-q').addEventListener('input', ev => {{ st.q = ev.target.value; draw(); }});
  // miejscowość -> okręg wyborczy (gminy z TERYT, okręgi z Kodeksu wyborczego)
  let gminy = null;
  $('#lg-m').addEventListener('input', async ev => {{
    const t = fold(ev.target.value.trim()), hint = $('#lg-mh');
    if (t.length < 3) {{ hint.textContent = ''; return; }}
    if (!gminy) {{ try {{ gminy = await (await fetch('gminy.json')).json(); }} catch {{ gminy = []; }} }}
    if (fold(ev.target.value.trim()) !== t) return;
    const g = gminy.filter(x => fold(x[0]).startsWith(t)), ex = g.filter(x => fold(x[0]) === t), pick = ex.length ? ex : g;
    const okr = [...new Set(pick.map(x => String(x[4])))];
    if (okr.length === 1) {{
      st.w = pick[0][3]; $('#lg-w').value = st.w; okrs(); st.o = okr[0]; $('#lg-o').value = st.o;
      hint.textContent = `${{pick[0][0]}}: okręg nr ${{okr[0]}}, woj. ${{pick[0][3]}}`; draw();
    }} else hint.textContent = okr.length ? `Pasuje kilka okręgów (${{okr.join(', ')}}): wpisz dokładniej albo wybierz okręg.` : 'Nie znaleziono takiej gminy.';
  }});
  draw();
}}
</script>"""


SCORED = [("pct", 1), ("ub", -1), ("int", 1), ("q", 1), ("sp", 1), ("kom", 1)]


def ranks_json(data):
    """Miejsca i strefy w każdej punktowanej kolumnie (te same reguły co w tabeli, liczone w Pythonie),
    dla wyszukiwarki „Twoi posłowie” na stronie głównej: {"n": {kol: liczba}, "r": {id: {kol: [wartość, miejsce, strefa]}}}."""
    out, ns = {}, {}
    for k, d in SCORED:
        vals = sorted((r[k] * d for r in data if r.get(k) is not None), reverse=True)
        n = len(vals)
        if not n:
            continue
        ns[k] = n
        zone = max(1, round(n * ZONE))
        for r in data:
            if r.get(k) is None:
                continue
            v = r[k] * d
            pos = 1 + sum(1 for x in vals if x > v)
            worse = sum(1 for x in vals if x < v)
            z = "up" if pos <= zone else "down" if worse < zone else ""
            out.setdefault(str(r["id"]), {})[k] = [r[k], pos, z]
    return {"n": ns, "r": out}
