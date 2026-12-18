#!/usr/bin/env python3
"""
Buduje statyczną wersję serwisu "Liga Polityczna" do katalogu _site/
na podstawie publicznego API Sejmu (https://api.sejm.gov.pl).

Uruchamiane codziennie przez GitHub Actions (.github/workflows/pages.yml).
Lokalnie:  python3 build.py
Test bez sieci:  SEJM_FIXTURES=tests/fixtures python3 build.py
Tylko stdlib, Python 3.9+.
"""
import json, os, re, shutil, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from html import escape
from pathlib import Path

SITE_NAME = os.environ.get("SITE_NAME", "Liga Polityczna")
SITE_URL = os.environ.get("SITE_URL", "https://ligapolityczna.pl/")
TERM = int(os.environ.get("SEJM_TERM", "10"))
# Ramka „Sprawdzone” na stronie głównej: max 5 analiz zatwierdzonych przez autora w aplikacji MyOwnAi.
SPRAWDZ_URL = os.environ.get("SPRAWDZ_URL", "https://sprawdz.ligapolityczna.pl")
# Profil serwisu na X, np. "https://x.com/LigaPolityczna". Pusty = link ukryty.
X_PROFILE = os.environ.get("X_PROFILE", "https://x.com/ligapolityczna")
API = f"https://api.sejm.gov.pl/sejm/term{TERM}"
FIXTURES = os.environ.get("SEJM_FIXTURES", "")
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
WORKERS = int(os.environ.get("WORKERS", "8"))
T0 = time.time()

def log(msg):
    print(f"[{time.time() - T0:6.0f}s] {msg}", flush=True)


UA = "LigaPolityczna/1.0 (serwis non profit; github.com/gingerbanana3d/ligapolityczna)"


# ---------- pobieranie ----------

def fetch_bytes(path, retries=2, timeout=25, accept="application/json"):
    if FIXTURES:
        name = re.sub(r"[^a-zA-Z0-9]+", "_", path.split("api.sejm.gov.pl")[-1]).strip("_") + ".json"
        f = Path(FIXTURES) / name
        return f.read_bytes() if f.exists() else None
    req = urllib.request.Request(path if path.startswith("https://") else API + path, headers={"User-Agent": UA, "Accept": accept})
    for i in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 406):
                return None
            log(f"HTTP {e.code} dla {path} (próba {i + 1})")
            time.sleep(3 * (i + 1))
        except Exception as e:
            log(f"Błąd {type(e).__name__} dla {path} (próba {i + 1}): {e}")
            time.sleep(3 * (i + 1))
    return None


def api(path, default=None, timeout=25):
    raw = fetch_bytes(path, timeout=timeout)
    if raw is None:
        return default
    try:
        return json.loads(raw)
    except ValueError:
        return default


def all_pages(path, page=500):
    out, off = [], 0
    sep = "&" if "?" in path else "?"
    while True:
        chunk = api(f"{path}{sep}limit={page}&offset={off}", [])
        if not chunk:
            break
        out.extend(chunk)
        if len(chunk) < page:
            break
        off += page
        log(f"  {path}: {len(out)}")
    return out


# ---------- formatowanie ----------

def e(s):
    return escape("" if s is None else str(s), quote=True)

def num(n, d=0):
    s = f"{n:,.{d}f}".replace(",", " ").replace(".", ",")
    return s

def pdate(d):
    if not d:
        return ""
    try:
        return datetime.strptime(d[:10], "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return e(d)

def fold(s):
    s = (s or "").lower()
    return s.translate(str.maketrans("ąćęłńóśźż", "acelnoszz"))

def profile_url(mid):
    return f"https://www.sejm.gov.pl/Sejm{TERM}.nsf/posel.xsp?id={int(mid):03d}&type=A"


# ---------- dane ----------

CLUB_LABELS = {"niez.": "niezrzeszeni", "Konfederacja_KP": "Konfederacja Korony Polskiej", "PSL-TD": "PSL",
               "RozwojPlus": "Rozwój+", "Polska2050": "Polska 2050"}


from datetime import timedelta
WEEK_AGO = (date.today() - timedelta(days=7)).isoformat()


def vote_stats(rows):
    if not rows:
        return None
    t = sum(r.get("numVotings", 0) for r in rows)
    v = sum(r.get("numVoted", 0) for r in rows)
    m = sum(r.get("numMissed", 0) for r in rows)
    ex = sum(r.get("numMissed", 0) for r in rows if r.get("absenceExcuse"))
    days = sorted([r for r in rows if r.get("numMissed", 0) > 0 and r.get("numVoted", 0) == 0],
                  key=lambda r: r.get("date", ""), reverse=True)
    cut = WEEK_AGO
    pt = sum(r.get("numVotings", 0) for r in rows if (r.get("date") or "") <= cut)
    pv = sum(r.get("numVoted", 0) for r in rows if (r.get("date") or "") <= cut)
    wk = [r for r in rows if (r.get("date") or "") > cut]
    return {"wk_total": sum(r.get("numVotings", 0) for r in wk), "wk_missed": sum(r.get("numMissed", 0) for r in wk),
            "wk_unexc": sum(r.get("numMissed", 0) for r in wk if not r.get("absenceExcuse")),
            "total": t, "voted": v, "missed": m, "excused": ex,
            "pct": 100 * v / t if t else 0.0, "absent_days": days,
            "prev_pct": 100 * pv / pt if pt else None, "prev_total": pt,
            "first": rows[0].get("date"), "last": rows[-1].get("date")}


def collect():
    log(f"Start, API: {API}")
    mps = api("/MP", [])
    if not mps:
        sys.exit("Nie udało się pobrać listy posłów z API Sejmu.")
    log(f"Posłów: {len(mps)}")
    club_names = {c.get("id"): c.get("name") for c in (api("/clubs", []) or [])}
    for m in mps:
        code = m.get("club") or ""
        m["club_code"] = code
        m["club"] = CLUB_LABELS.get(code) or (code if re.fullmatch(r"[A-Za-ząćęłńóśźżŁŚŻŹ]+", code) else club_names.get(code) or code)

    done = [0]
    def one(m):
        r = vote_stats(api(f"/MP/{m['id']}/votings/stats", []))
        done[0] += 1
        if done[0] % 50 == 0:
            log(f"  głosowania: {done[0]}/{len(mps)}")
        return m["id"], r
    with ThreadPoolExecutor(WORKERS) as ex:
        stats = dict(ex.map(one, mps))
    log("Głosowania pobrane")

    committees = api("/committees", []) or []
    coms = {}
    for c in committees:
        for mem in c.get("members") or []:
            coms.setdefault(int(mem.get("id", 0)), []).append({
                "code": c.get("code"), "name": c.get("name"), "function": mem.get("function"),
                "join": mem.get("joinDate"), "leave": mem.get("leaveDate")})

    def by_author(items):
        res = {}
        for it in items:
            for a in it.get("from") or []:
                try:
                    res.setdefault(int(a), []).append(it)
                except ValueError:
                    pass
        for lst in res.values():
            lst.sort(key=lambda x: x.get("sentDate") or "", reverse=True)
        return res

    log("Pobieram interpelacje i zapytania")
    inter = all_pages("/interpellations")
    quest = all_pages("/writtenQuestions")
    log(f"Interpelacji: {len(inter)}, zapytań: {len(quest)}")
    return mps, stats, coms, by_author(inter), by_author(quest)


def averages(mps, stats, inter):
    per = {m["id"]: stats[m["id"]]["pct"] for m in mps if stats.get(m["id"]) and stats[m["id"]]["total"] > 0}
    club = {}
    for m in mps:
        if m["id"] in per and m.get("club"):
            club.setdefault(m["club"], []).append(per[m["id"]])
    ranked = sorted(per.values(), reverse=True)
    rank = {mid: 1 + sum(1 for x in ranked if x > p + 1e-9) for mid, p in per.items()}
    return {
        "mean": sum(per.values()) / len(per) if per else None,
        "club": {c: sum(v) / len(v) for c, v in club.items()},
        "rank": rank, "n": len(per),
        "inter_mean": (sum(len(inter.get(mid, [])) for mid in per) / len(per)) if per else None,
    }


def league(mps, avg, inter, quest, coms):
    """Miejsce w lidze (ranking standardowy 1,2,2,4) wśród posłów z aktywnym mandatem."""
    act = [m["id"] for m in mps if m.get("active")]
    def rk(val):
        vals = {mid: val(mid) for mid in act}
        srt = sorted(vals.values(), reverse=True)
        return {mid: 1 + sum(1 for x in srt if x > v) for mid, v in vals.items() if v > 0}
    pct = {mid: r for mid, r in avg["rank"].items() if mid in set(act)}
    if pct:
        srt = sorted(pct.values())
        pct = {mid: 1 + sum(1 for x in srt if x < r) for mid, r in pct.items()}
    return {"pct": pct,
            "inter": rk(lambda mid: len(inter.get(mid, []))),
            "quest": rk(lambda mid: len(quest.get(mid, []))),
            "coms": rk(lambda mid: len([c for c in coms.get(mid, []) if not c.get("leave")]))}


# ---------- tablice wyników ----------

MIN_VOTES = 300  # do rankingu frekwencji tylko posłowie z co najmniej tyloma głosowaniami


def boards(mps, stats, inter, quest, avg):
    act = [m for m in mps if m.get("active")]
    elig = [m for m in act if stats.get(m["id"]) and stats[m["id"]]["total"] >= MIN_VOTES]
    by_pct = sorted(elig, key=lambda m: (-stats[m["id"]]["pct"], fold(m["lastName"])))
    full = [m for m in by_pct if stats[m["id"]]["voted"] == stats[m["id"]]["total"]]
    worst = sorted(elig, key=lambda m: (stats[m["id"]]["pct"], fold(m["lastName"])))[:5]

    def cnt_board(src):
        ranked = sorted([m for m in act if src.get(m["id"])], key=lambda m: (-len(src[m["id"]]), fold(m["lastName"])))
        zero = [m for m in act if not src.get(m["id"])]
        return ranked[:3], zero

    i_top, i_zero = cnt_board(inter)
    q_top, q_zero = cnt_board(quest)

    # miejsca sprzed tygodnia (do strzałek awansu i spadku)
    pel = [m for m in act if stats.get(m["id"]) and stats[m["id"]].get("prev_pct") is not None
           and stats[m["id"]]["prev_total"] >= MIN_VOTES]
    p_pct = {m["id"]: i + 1 for i, m in enumerate(sorted(pel, key=lambda m: (-stats[m["id"]]["prev_pct"], fold(m["lastName"]))))}

    def prev_cnt(src):
        c = {m["id"]: sum(1 for x in src.get(m["id"], []) if (x.get("sentDate") or "9") <= WEEK_AGO) for m in act}
        r = sorted([m for m in act if c[m["id"]]], key=lambda m: (-c[m["id"]], fold(m["lastName"])))
        return {m["id"]: i + 1 for i, m in enumerate(r)}
    clubs = sorted(avg["club"].items(), key=lambda kv: -kv[1])
    club_size = {}
    for m in act:
        if m.get("club"):
            club_size[m["club"]] = club_size.get(m["club"], 0) + 1
    clubs = [(c, p) for c, p in clubs if club_size.get(c, 0) >= 3]
    return {"top": by_pct[:3], "full": full, "worst": worst, "elig": len(elig),
            "i_top": i_top, "i_zero": i_zero, "q_top": q_top, "q_zero": q_zero, "clubs": clubs,
            "prev": {"pct": p_pct, "inter": prev_cnt(inter), "quest": prev_cnt(quest)}}


def move_tag(cur, prev):
    """Strzałka zmiany miejsca w tabeli względem stanu sprzed tygodnia."""
    if prev is None:
        return '<span class="mv new" title="nowość w tabeli">nowy</span>'
    d = prev - cur
    if d > 0:
        return f'<span class="mv up" title="awans o {d} w ciągu tygodnia">▲{d}</span>'
    if d < 0:
        return f'<span class="mv down" title="spadek o {-d} w ciągu tygodnia">▼{-d}</span>'
    return '<span class="mv same" title="bez zmian od tygodnia">=</span>'


def board_row(pos, m, value, sub, photos, kind, up="", prev=False):
    medal = f' m{pos}' if kind == "top" and pos <= 3 else ""
    mv = move_tag(pos, prev) if prev is not False else ""
    return (f'<li class="br {kind}{medal}"><span class="pos">{pos}{mv}</span>'
            f'<a class="who" href="{up}posel/{m["id"]}.html">{photo_tag(m["id"], m["id"] in photos, up, 40, 50)}'
            f'<span><b>{e(m["firstName"])} {e(m["lastName"])}</b><small>{e(m.get("club",""))} · {e(m.get("districtName",""))}</small></span></a>'
            f'<span class="val">{value}{f"<small>{sub}</small>" if sub else ""}</span></li>')


def render_boards(b, stats, inter, quest, avg, photos):
    pct = lambda m: f'{num(stats[m["id"]]["pct"], 1)}%'
    out = []
    # Frekwencja
    pv = b.get("prev", {})
    top_rows = "".join(board_row(i + 1, m, pct(m), f'{num(stats[m["id"]]["voted"])} głosów', photos, "top", prev=pv.get("pct", {}).get(m["id"])) for i, m in enumerate(b["top"]))
    more = len(b["full"]) - 3
    more_html = f'<p class="bnote">Bez ani jednej nieobecności głosuje {len(b["full"])} posłów. Pokazujemy pierwszych trzech alfabetycznie.</p>' if more > 0 else ""
    n = b["elig"]
    w = list(reversed(b["worst"]))  # najsłabszy na dole tablicy
    worst_rows = "".join(board_row(n - len(w) + 1 + i, m, pct(m),
                         f'{num(stats[m["id"]]["missed"])} nieob., {num(stats[m["id"]]["excused"])} uspr.', photos, "last",
                         prev=pv.get("pct", {}).get(m["id"]))
                         for i, m in enumerate(w))
    out.append(f"""<article class="board wide" id="tablica-frekwencja">
  <header><h3>Frekwencja w głosowaniach</h3><span class="tag">średnia Sejmu {num(avg["mean"] or 0, 1)}%</span></header>
  <div class="split">
    <div><h4>Top 3</h4><ol class="rows">{top_rows}</ol>{more_html}</div>
    <div><h4>Ostatnia piątka</h4><ol class="rows">{worst_rows}</ol>
    <p class="more"><a href="tabela.html">Pełna tabela: wszyscy posłowie, strefa awansu i spadkowa →</a></p>
    <p class="bnote">Strzałki przy miejscu pokazują awans (▲) albo spadek (▼) w tabeli od {pdate(WEEK_AGO)}. Ministrowie i wiceministrowie często głosują rzadziej z powodu obowiązków w rządzie. Przy wyniku: liczba opuszczonych głosowań i ile z nich usprawiedliwiono.</p></div>
  </div>
</article>""")

    def zero_list(zero):
        if not zero:
            return ""
        zs = sorted(zero, key=lambda m: (fold(m["lastName"]), fold(m["firstName"])))
        return ('<details class="zlist"><summary>Pokaż, kto to jest ▾</summary><ul>' + "".join(
            f'<li><a href="posel/{m["id"]}.html">{e(m["firstName"])} {e(m["lastName"])}</a> <small>{e(m.get("club", ""))}</small></li>'
            for m in zs) + '</ul></details>')

    def cnt(title, top, zero, src, noun, anchor, note, pk, sk):
        rows = "".join(board_row(i + 1, m, num(len(src.get(m["id"], []))),
                                 f'{num(sum(1 for x in src.get(m["id"], []) if len(x.get("from") or []) == 1))} samodzielnie', photos, "top",
                                 prev=pv.get(pk, {}).get(m["id"]))
                       for i, m in enumerate(top))
        return f"""<article class="board" id="{anchor}">
  <header><h3>{title}</h3></header>
  <h4>Top 3</h4><ol class="rows">{rows}</ol>
  <div class="zero"><span class="big">{len(zero)}</span><span>posłów nie złożyło w tej kadencji ani {noun}. {note}</span></div>
  {zero_list(zero)}
  <p class="more"><a href="tabela.html?sort={sk}">Pełna tabela →</a></p>
</article>"""
    out.append(cnt("Interpelacje", b["i_top"], b["i_zero"], inter, "jednej interpelacji", "tablica-interpelacje",
                   "Członkowie rządu nie składają interpelacji, bo to pytania do rządu.", "inter", "int"))
    out.append(cnt("Zapytania pisemne", b["q_top"], b["q_zero"], quest, "jednego zapytania", "tablica-zapytania", "", "quest", "q"))

    crow = "".join(f'<li class="cl"><span class="lab">{e(c)}</span><span class="track"><span class="fill" style="width:{p:.2f}%"></span></span><span class="num">{num(p,1)}%</span></li>' for c, p in b["clubs"])
    out.append(f"""<article class="board" id="tablica-kluby">
  <header><h3>Kluby: średnia frekwencja</h3></header>
  <ol class="clubs">{crow}</ol>
  <p class="bnote">Kluby i koła z co najmniej 3 posłami. Średnia z wyników posłów obecnie należących do klubu.</p>
</article>""")
    out.append("""<article class="board soon" id="tablica-majatek">
  <header><h3>Najbogatsi według oświadczeń majątkowych</h3><span class="tag">wkrótce</span></header>
  <p>Oświadczenia Sejm publikuje tylko jako skany. Pracujemy nad odczytem kwot (oszczędności, nieruchomości, dochody), żeby pokazać tu top 3 i porównanie rok do roku. Każda liczba będzie miała link do oryginalnego skanu.</p>
</article>""")
    return "\n".join(out)


# ---------- szablony ----------

SHARE_BAR = """<section class="sharebar" aria-label="Udostępnij">
  <span>Udostępnij tę stronę:</span>
  <a data-net="fb" href="https://www.facebook.com/" target="_blank" rel="noopener">Facebook</a>
  <a data-net="x" href="https://x.com/" target="_blank" rel="noopener">X</a>
  <a data-net="wa" href="https://wa.me/" target="_blank" rel="noopener">WhatsApp</a>
  <a data-net="tg" href="https://t.me/" target="_blank" rel="noopener">Telegram</a>
  <button type="button" data-share>Kopiuj link</button>
</section>"""

SHARE_JS = """<script>
{
  const u = location.href.split('#')[0], t = document.title, E = encodeURIComponent;
  const nets = {fb: 'https://www.facebook.com/sharer/sharer.php?u=' + E(u), x: 'https://x.com/intent/post?url=' + E(u) + '&text=' + E(t),
    wa: 'https://wa.me/?text=' + E(t + ' ' + u), tg: 'https://t.me/share/url?url=' + E(u) + '&text=' + E(t)};
  document.querySelectorAll('[data-net]').forEach(a => a.href = nets[a.dataset.net]);
  const copy = (url, b) => navigator.clipboard.writeText(url).then(() => { const o = b.textContent; b.textContent = 'Skopiowano link'; setTimeout(() => b.textContent = o, 1800); });
  document.querySelectorAll('article.board[id] > header').forEach(h => {
    const b = document.createElement('button'); b.type = 'button'; b.className = 'shr'; b.dataset.share = h.parentElement.id;
    b.title = 'Udostępnij tę tablicę'; b.textContent = 'Udostępnij'; h.appendChild(b);
  });
  // tablice wyników: wjazd wierszy, licznik liczb i paski wypełniane przy pierwszym pokazaniu tablicy
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches && 'IntersectionObserver' in window) {
    const fmt = (v, dec) => v.toLocaleString('pl-PL', {minimumFractionDigits: dec, maximumFractionDigits: dec});
    // liczby „przeskakują” jak na tablicy wyników: każda cyfra to bębenek, który kręci się do swojej wartości
    const count = el => {
      const node = [...el.childNodes].find(n => n.nodeType === 3 && /\d/.test(n.textContent));
      if (!node) return;
      const raw = node.textContent, wrap = document.createElement('span');
      wrap.className = 'odo';
      wrap.setAttribute('aria-label', raw.trim());
      let k = 0;
      wrap.innerHTML = [...raw].map(ch => /\d/.test(ch)
        ? `<span class="od" aria-hidden="true"><span style="--d:${ch};--k:${k++}">0<br>1<br>2<br>3<br>4<br>5<br>6<br>7<br>8<br>9</span></span>`
        : `<span aria-hidden="true">${ch === ' ' ? '&nbsp;' : ch.replace(/[<&]/g, '')}</span>`).join('');
      node.replaceWith(wrap);
      requestAnimationFrame(() => requestAnimationFrame(() => wrap.classList.add('go')));
      setTimeout(() => wrap.replaceWith(document.createTextNode(raw)), 1900);
    };
    document.documentElement.classList.add('anim');
    const io = new IntersectionObserver(es => es.forEach(en => {
      if (!en.isIntersecting) return;
      const b = en.target; io.unobserve(b); b.classList.add('on');
      b.querySelectorAll('.br').forEach((r, i) => r.style.setProperty('--d', i * 70 + 'ms'));
      b.querySelectorAll('.br .val, .sc .n, .seats .legend .num').forEach(count);
    }), {threshold: 0.25});
    document.querySelectorAll('article.board').forEach(b => io.observe(b));
  }
  document.querySelectorAll('[data-share]').forEach(b => b.addEventListener('click', () => {
    // tablice ze strony głównej udostępniamy przez t/<id>.html: własny tytuł i obrazek z wynikiem w podglądzie linku
    const a = b.dataset.share, own = a && b.closest('[data-t]'), url = a ? (own ? new URL('t/' + a + '.html', location.href).href : u + '#' + a) : u;
    const title = a ? (b.closest('article')?.querySelector('h3')?.textContent || t) + ' · ' + t : t;
    if (navigator.share && matchMedia('(pointer: coarse)').matches) navigator.share({title, url}).catch(() => {}); else copy(url, b);
  }));
}
</script>"""


HEAD_JS = """<script>
{
  // wyszukiwarka w górnym menu: posłowie (dane.json, miejsce z liga.json) i miejscowości (gminy.json)
  const f = document.querySelector('.hsearch');
  if (f) {
    const up = f.dataset.up, q = f.querySelector('input'), dd = f.querySelector('.hdrop');
    const fold = s => (s || '').toLowerCase().replace(/[ąćęłńóśźż]/g, c => ({'ą':'a','ć':'c','ę':'e','ł':'l','ń':'n','ó':'o','ś':'s','ź':'z','ż':'z'})[c]);
    const E = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
    const get = async u => { try { const r = await fetch(up + u); return r.ok ? await r.json() : null; } catch { return null; } };
    let mps = null, gm = [], lg = {r: {}}, os = [], sel = 0, links = [];
    const load = async () => {
      if (mps) return;
      const [d, g, l, o] = await Promise.all([get('dane.json'), get('gminy.json'), get('liga.json'), get('osoby.json')]);
      os = (o || []).filter(x => x.k !== 'Sejm').map(x => ({...x, kk: fold(x.n + ' ' + (x.c || '') + ' ' + x.k)}));
      mps = ((d && d.mps) || []).map(m => ({...m, k: fold(m.name + ' ' + (m.club || '') + ' ' + (m.okrn || ''))}));
      gm = g || []; lg = l || {r: {}};
    };
    const pct = v => v.toLocaleString('pl-PL', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + '%';
    const mark = () => links.forEach((a, i) => a.classList.toggle('sel', i === sel));
    const draw = async () => {
      const t = fold(q.value.trim());
      if (t.length < 2) { dd.hidden = true; return; }
      await load();
      if (fold(q.value.trim()) !== t) return;
      const w = t.split(/\\s+/);
      const hit = mps.filter(m => w.every(x => m.k.includes(x))).sort((a, b) => b.active - a.active).slice(0, 6);
      const g = t.length >= 3 ? gm.filter(x => fold(x[0]).startsWith(t)).slice(0, 4) : [];
      const sn = os.filter(x => x.k === 'Senat' && w.every(y => x.kk.includes(y))).sort((a, b) => a.x - b.x).slice(0, 4);
      const pr = os.filter(x => x.k === 'Prezydent' && w.every(y => x.kk.includes(y))).slice(0, 2);
      let h = '';
      if (hit.length) h += '<div class="grp">Posłowie</div>' + hit.map(m => {
        const p = (lg.r || {})[m.id]?.pct;
        const info = [m.club || 'niezrzeszeni', m.okr ? 'okręg ' + m.okr + ' ' + (m.okrn || '') : '',
          p ? 'frekwencja ' + pct(p[0]) + ', ' + (p[2] === 'down' ? 'strefa spadkowa' : p[2] === 'up' ? 'strefa awansu' : p[1] + '. miejsce') : '',
          m.active ? '' : 'mandat wygasł'].filter(Boolean).join(' · ');
        return `<a href="${up}posel/${m.id}.html"><img src="${m.photo ? up + 'img/' + m.id + '.jpg' : up + 'assets/brak-zdjecia.svg'}" alt="" width="28" height="34"><span>${E(m.name)}<small>${E(info)}</small></span></a>`;
      }).join('');
      if (sn.length) h += '<div class="grp">Senatorowie</div>' + sn.map(x => `<a href="${up}${x.u}"><img src="${x.f ? up + x.f : up + 'assets/brak-zdjecia.svg'}" alt="" width="28" height="34"><span>${E(x.n)}<small>${E(['senator', x.c, x.o ? 'okręg ' + x.o : '', x.x ? 'mandat wygasł' : ''].filter(Boolean).join(' · '))}</small></span></a>`).join('');
      if (pr.length) h += '<div class="grp">Prezydent</div>' + pr.map(x => `<a href="${up}${x.u}"><span>${E(x.n)}<small>weta, podpisy i decyzje</small></span></a>`).join('');
      if (g.length) h += '<div class="grp">Miejscowości</div>' + g.map(x => `<a href="${up}index.html?m=${encodeURIComponent(x[0])}#twoi"><span>${E(x[0])}<small>${E(x[1])}, woj. ${E(x[3])}: okręg nr ${x[4]}. Zobacz swoich posłów</small></span></a>`).join('');
      dd.innerHTML = h || '<p class="none">Nic nie znaleziono. Sprawdź pisownię albo wpisz samo nazwisko.</p>';
      dd.hidden = false; links = [...dd.querySelectorAll('a')]; sel = 0; mark();
    };
    q.addEventListener('input', draw);
    q.addEventListener('focus', () => { load(); if (q.value.trim()) draw(); });
    q.addEventListener('keydown', ev => {
      if (dd.hidden) return;
      if (ev.key === 'ArrowDown') { sel = Math.min(sel + 1, links.length - 1); mark(); ev.preventDefault(); }
      else if (ev.key === 'ArrowUp') { sel = Math.max(sel - 1, 0); mark(); ev.preventDefault(); }
      else if (ev.key === 'Enter' && links[sel]) location.href = links[sel].href;
      else if (ev.key === 'Escape') dd.hidden = true;
    });
    document.addEventListener('click', ev => { if (!f.contains(ev.target)) dd.hidden = true; });
    addEventListener('keydown', ev => { if (ev.key === '/' && !/^(input|textarea|select)$/i.test(document.activeElement.tagName)) { ev.preventDefault(); q.focus(); } });
  }
  // wysokość przyklejonego nagłówka (pod nim przyklejają się pasek „Na bieżąco” i skróty do tablic)
  const top = document.querySelector('header.top');
  const hh = () => document.documentElement.style.setProperty('--hh', top.offsetHeight + 'px');
  hh(); addEventListener('resize', hh);
  // półkole: po wskazaniu klubu w legendzie zapalają się tylko jego miejsca
  document.querySelectorAll('.seats').forEach(b => {
    const cs = [...b.querySelectorAll('.hemi circle')];
    const on = g => { b.classList.toggle('hl', g != null); cs.forEach(c => c.classList.toggle('dim', g != null && c.dataset.g !== g)); };
    b.querySelectorAll('.legend li[data-g]').forEach(li => {
      li.addEventListener('mouseenter', () => on(li.dataset.g)); li.addEventListener('focus', () => on(li.dataset.g));
      li.addEventListener('mouseleave', () => on(null)); li.addEventListener('blur', () => on(null));
    });
  });
}
</script>"""


def page(title, body, depth=0, desc="", path=None, image="assets/og-liga.png"):
    up = "../" * depth
    ld = ""
    if path == "":
        ld = "\n<script type=\"application/ld+json\">" + json.dumps({
            "@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": SITE_URL,
            "inLanguage": "pl-PL", "description": desc,
            "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL, "email": "kontakt@ligapolityczna.pl"},
        }, ensure_ascii=False).replace("</", "<\\/") + "</script>"
    canon = f'\n<link rel="canonical" href="{e(SITE_URL + path)}">\n<meta property="og:url" content="{e(SITE_URL + path)}">' if path is not None else ""
    x_nav = f' <a href="{e(X_PROFILE)}" target="_blank" rel="noopener">X</a>' if X_PROFILE else ""
    desc = desc or "Sprawdź, jak pracuje Twój poseł: głosowania, komisje, interpelacje i oświadczenia majątkowe. Dane z oficjalnego API Sejmu."
    return f"""<!DOCTYPE html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} · {e(SITE_NAME)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(SITE_NAME)}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:locale" content="pl_PL">
<meta property="og:image" content="{e(SITE_URL + image)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">{canon}{ld}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Onest:wght@400;500;700&family=Unbounded:wght@500;700;800&display=swap">
<link rel="stylesheet" href="{up}assets/style.css">
</head>
<body>
<header class="top">
  <a class="brand" href="{up}index.html"><span class="mark" aria-hidden="true"></span>{e(SITE_NAME)}</a>
  <form class="hsearch" role="search" onsubmit="return false" data-up="{up}"><input id="hq" type="search" placeholder="Szukaj posła, senatora albo miejscowości" aria-label="Szukaj posła, senatora albo miejscowości" autocomplete="off" aria-controls="hdrop"><kbd aria-hidden="true">/</kbd><div class="hdrop" id="hdrop" hidden></div></form>
  <button class="menu-btn" type="button" aria-expanded="false" aria-controls="mainnav" onclick="const o=this.parentNode.classList.toggle('open');this.setAttribute('aria-expanded',o)"><span aria-hidden="true"></span>Menu</button>
  <nav id="mainnav"><a href="{up}index.html">Sejm</a> <a href="{up}tabela.html">Tabela</a> <a href="{up}senat/index.html">Senat</a> <a href="{up}prezydent.html">Prezydent</a> <a href="{up}pojedynek.html">Pojedynek</a> <a href="{up}naglowki.html">Nagłówki</a> <a href="{up}o-serwisie.html">O serwisie</a> <a href="mailto:kontakt@ligapolityczna.pl">Kontakt</a>{x_nav}</nav>
</header>
<main>
{body}
{SHARE_BAR}
</main>
<footer class="foot">
  <p>{e(SITE_NAME)} to darmowy serwis non profit. Dane pochodzą z <a href="https://api.sejm.gov.pl/">oficjalnego API Sejmu RP</a> i stron <a href="https://www.sejm.gov.pl/">sejm.gov.pl</a>, aktualizacja: {date.today().strftime('%d.%m.%Y')}. Serwis nie jest powiązany z Kancelarią Sejmu ani z żadną partią.</p>
  <p>Serwis prowadzi Marcin Koczan. Kontakt i zgłaszanie błędów w danych: <a href="mailto:kontakt@ligapolityczna.pl">kontakt@ligapolityczna.pl</a></p>
  <p><a href="{up}o-serwisie.html">Jak liczymy</a> · <a href="{up}regulamin.html">Regulamin i prywatność</a> · <a href="https://github.com/gingerbanana3d/ligapolityczna">Kod źródłowy</a></p>
</footer>
{SHARE_JS}
{HEAD_JS}
</body>
</html>
"""


def photo_tag(mid, has_photo, up, w, h, cls="", alt=""):
    src = f"{up}img/{mid}.jpg" if has_photo else f"{up}assets/brak-zdjecia.svg"
    return f'<img{cls} src="{src}" alt="{e(alt)}" width="{w}" height="{h}" loading="lazy">'


def fact_board():
    """Ramka z max 5 analizami, które autor zatwierdził w aplikacji MyOwnAi (sprawdz.ligapolityczna.pl).
    Treść dociąga przeglądarka, więc nowa analiza pojawia się od razu, bez przebudowy strony.
    Gdy nie ma żadnej zatwierdzonej analizy albo aplikacja nie odpowiada, ramki nie widać."""
    follow = (f'<a class="xfollow" href="{e(X_PROFILE)}" target="_blank" rel="noopener">Obserwuj na X</a>' if X_PROFILE else "")
    return f"""<article class="board wide facts" id="tablica-sprawdzone" hidden>
  <header><h3>Sprawdzone: fakty i manipulacje</h3><span class="tag">5 najnowszych analiz</span></header>
  <ol class="factlist" id="factlist"></ol>
  <p class="fine">Nagłówki z portali o różnych profilach, sprawdzone przez asystenta AI na podstawie podanych źródeł i zatwierdzone przez redakcję przed publikacją. AI może się mylić: błąd zgłoś na <a href="mailto:kontakt@ligapolityczna.pl">kontakt@ligapolityczna.pl</a>. {follow}</p>
</article>
<script>
{{
  const V = {{true: 'Prawda', mostly_true: 'Raczej prawda', misleading: 'Manipulacja', false: 'Fałsz', unverifiable: 'Nie do zweryfikowania'}};
  const E = s => String(s ?? '').replace(/[&<>"']/g, c => ({{'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}})[c]);
  const U = s => /^https?:\/\//.test(s || '') ? E(s) : '#';
  fetch('{SPRAWDZ_URL}/public/sprawdzone.json').then(r => r.ok ? r.json() : {{items: []}}).then(d => {{
    const items = (d.items || []).slice(0, 5);
    if (!items.length) return;
    document.getElementById('factlist').innerHTML = items.map(i => `<li class="fact">
      <span class="verdict v-${{E(i.verdict)}}">${{V[i.verdict] || E(i.verdict)}}<small>${{E(i.confidence)}}% pewności</small></span>
      <div><p class="ftitle"><a href="${{U(i.url)}}" target="_blank" rel="noopener">${{E(i.title)}}</a> <small>${{E(i.portal)}}, ${{new Date(i.decided_at * 1000).toLocaleDateString('pl-PL')}}</small></p>
      <p>${{E(i.summary)}}</p>
      ${{i.missing_context ? `<p class="fctx">Brakujący kontekst: ${{E(i.missing_context)}}</p>` : ''}}
      ${{(i.sources || []).length ? `<details><summary>Źródła (${{i.sources.length}})</summary><ul>${{i.sources.map(s => `<li><a href="${{U(s.url)}}" target="_blank" rel="noopener">${{E(s.title)}}</a></li>`).join('')}}</ul></details>` : ''}}
      </div></li>`).join('');
    document.getElementById('tablica-sprawdzone').hidden = false;
    const j = document.getElementById('jump-sprawdzone'); if (j) j.hidden = false;
  }}).catch(() => {{}});
}}
</script>"""


def render_index(mps, avg, photos, board_html, groups=None, kpis=None, ticker=None, front=""):
    active = sorted([m for m in mps if m.get("active")], key=lambda m: (fold(m["lastName"]), fold(m["firstName"])))
    former = sorted([m for m in mps if not m.get("active")], key=lambda m: (fold(m["lastName"]), fold(m["firstName"])))

    def item(m):
        key = fold(f"{m['firstName']} {m['lastName']} {m['lastName']} {m['firstName']} {m.get('districtName','')} {m.get('club','')}")
        return (f'<li data-k="{e(key)}" data-o="{e(m.get("districtNum",""))}"><a href="posel/{m["id"]}.html">'
                f'{photo_tag(m["id"], m["id"] in photos, "", 48, 60)}'
                f'<span><strong>{e(m["firstName"])} {e(m["lastName"])}</strong>'
                f'<small>{e(m.get("club",""))} · okręg {e(m.get("districtNum",""))} {e(m.get("districtName",""))}'
                f'{" · mandat wygasł" if not m.get("active") else ""}</small></span></a></li>')

    kpi_html = ('<div class="kpis4">' + "".join(f'<div class="k"><b class="{cls}">{e(v)}</b><span>{e(l)}</span></div>' for v, l, cls in kpis) + '</div>') if kpis else ""
    tick_html = ""
    if ticker:
        run = "".join(f"<span>{t}</span>" for t in ticker)
        tick_html = f'<div class="ticker" role="region" aria-label="Na bieżąco"><b class="lbl">NA BIEŻĄCO</b><div class="tk-view"><div class="tk-run">{run}<span aria-hidden="true" class="tk-dup">{run}</span></div></div></div>\n'
    body = tick_html + f"""<section class="arena slim">
  <div class="arena-sky" data-depth="0.5" aria-hidden="true"></div>
  <div class="arena-copy">
    <p class="kicker">Sejm {TERM}. kadencji, stan na {date.today().strftime('%d.%m.%Y')}</p>
    <h1>Kto w Sejmie naprawdę pracuje?</h1>
    {"" if front else kpi_html}
  </div>
</section>
<section id="twoi" class="place twoi" hidden aria-live="polite"></section>
{front}
<nav class="jump scroll"><a href="#tablica-immunitety">Immunitety</a><a href="#tablica-odpowiedzi">Rząd spóźniony</a><a href="sprawdzone.html">Sprawdzone</a><a href="#tablica-naglowki">Nagłówki</a><a href="tabela.html"><b>Pełna tabela</b></a><a href="#tablica-frekwencja">Frekwencja</a><a href="#tablica-interpelacje">Interpelacje</a><a href="#tablica-zapytania">Zapytania</a><a href="#tablica-bez-usprawiedliwienia">Bez usprawiedliwienia</a><a href="#tablica-tydzien">Ten tydzień</a><a href="#tablica-puste-konto">Puste konto</a><a href="#tablica-niezalezni">Inaczej niż klub</a><a href="#tablica-transfery">Transfery</a><a href="#tablica-kluby">Kluby</a><a href="#tablica-mandaty">Mandaty</a><a href="#tablica-sondaze">Sondaże</a><a href="#tablica-weta">Weta</a><a href="#tablica-majatek">Majątki</a><a href="#wszyscy">Wszyscy posłowie</a><a href="senat/index.html">Senat →</a></nav>
<section class="boards" data-t>
<!--NEWS:index--><!--/NEWS:index-->
{board_html}
</section>
<section class="results" id="wszyscy">
  <h2>Wszyscy posłowie ({len(active)})</h2>
  <ul class="cards grid" id="list">{''.join(item(m) for m in active)}</ul>
  {('<details><summary>Byli posłowie tej kadencji (' + str(len(former)) + ')</summary><ul class="cards grid" id="former">' + ''.join(item(m) for m in former) + '</ul></details>') if former else ''}
</section>
<script>
{{
  const items = [...document.querySelectorAll('#list li, #former li')];
  const fold = s => s.toLowerCase().replace(/[ąćęłńóśźż]/g, c => ({{'ą':'a','ć':'c','ę':'e','ł':'l','ń':'n','ó':'o','ś':'s','ź':'z','ż':'z'}})[c]);
  // miejscowość -> okręg wyborczy -> posłowie z tego okręgu (gminy z TERYT, okręgi z Kodeksu wyborczego)
  const place = document.getElementById('twoi');
  let gminy = null, liga = null;
  // mini tabela: miejsce posła w Sejmie w każdej dyscyplinie, z kolorem strefy
  const LC = [['pct', 'Frekwencja', v => v.toLocaleString('pl-PL', {{minimumFractionDigits: 1, maximumFractionDigits: 1}}) + '%'], ['ub', 'Bez uspr.', v => v], ['int', 'Interpelacje', v => v], ['q', 'Zapytania', v => v], ['sp', 'Mównica', v => v >= 60 ? Math.floor(v / 60) + ' h ' + String(v % 60).padStart(2, '0') + ' min' : v + ' min']];
  const yours = mp => {{
    const cols = LC.filter(c => liga.n[c[0]]);
    const row = li => {{
      const id = li.querySelector('a').getAttribute('href').match(/(\d+)\.html/)[1], r = liga.r[id] || {{}};
      return `<tr><td class="who">${{li.querySelector('a').outerHTML}}</td>` + cols.map(([k, , f]) => {{
        const x = r[k]; return x ? `<td class="n ${{x[2] ? 'z-' + x[2] : ''}}"><b>${{f(x[0])}}</b><small>${{x[1]}}. z ${{liga.n[k]}}</small></td>` : '<td class="n">–</td>';
      }}).join('') + '</tr>';
    }};
    return `<div class="lg-wrap yours-wrap"><table class="yours"><thead><tr><th>Poseł</th>${{cols.map(c => `<th class="n">${{c[1]}}</th>`).join('')}}</tr></thead><tbody>${{mp.map(row).join('')}}</tbody></table></div>
<p class="bnote"><span class="sw up"></span> strefa awansu (najlepsze 10% Sejmu) <span class="sw down"></span> strefa spadkowa (najsłabsze 10%). Pod wynikiem: miejsce w całym Sejmie.</p>`;
  }};
  const runPlace = async (val) => {{
    const t = fold(val.trim());
    if (t.length < 3) {{ place.hidden = true; return; }}
    if (!gminy) {{ try {{ gminy = await (await fetch('gminy.json')).json(); }} catch {{ gminy = []; }} }}
    const g = gminy.filter(x => fold(x[0]).startsWith(t)).slice(0, 6);
    if (!g.length) {{ place.hidden = true; return; }}
    const exact = g.filter(x => fold(x[0]) === t);
    const pick = exact.length ? exact : g;
    const okrs = [...new Set(pick.map(x => String(x[4])))];
    if (!liga) {{ try {{ liga = await (await fetch('liga.json')).json(); }} catch {{ liga = {{n: {{}}, r: {{}}}}; }} }}
    place.innerHTML = pick.map(x => `<p class="pl-head"><b>${{x[0]}}</b> (${{x[1]}}${{x[2] ? ', powiat ' + x[2] : ''}}, woj. ${{x[3]}}) należy do okręgu wyborczego nr ${{x[4]}}.</p>`).join('') +
      okrs.map(o => {{ const mp = items.filter(li => li.dataset.o === o && li.closest('#list'));
        return `<h3>Twoi posłowie na tle Sejmu: okręg nr ${{o}} (${{mp.length}})</h3>${{yours(mp)}}<p class="more"><a href="tabela.html?o=${{o}}">Okręg nr ${{o}} w pełnej tabeli ligowej →</a></p>`; }}).join('');
    place.innerHTML = `<h2>Twoi posłowie</h2>` + place.innerHTML;
    place.hidden = false;
    if (location.hash === '#twoi') place.scrollIntoView({{block: 'start'}});
  }};
  const m0 = new URLSearchParams(location.search).get('m');
  if (m0) {{ const hq = document.getElementById('hq'); if (hq) hq.value = m0; runPlace(m0); }}
  // skróty do tablic: podświetlony jest ten, którego tablicę widać na ekranie
  const jump = document.querySelector('.jump'), jl = new Map([...jump.querySelectorAll('a[href^="#tablica-"]')].map(a => [a.getAttribute('href').slice(1), a]));
  if ('IntersectionObserver' in window) {{
    const spy = new IntersectionObserver(es => es.forEach(en => {{
      if (!en.isIntersecting) return;
      const a = jl.get(en.target.id); if (!a) return;
      jl.forEach(x => x.classList.remove('on')); a.classList.add('on');
      jump.scrollTo({{left: a.offsetLeft - jump.clientWidth / 2 + a.offsetWidth / 2, behavior: 'smooth'}});
    }}), {{rootMargin: '-35% 0px -60% 0px'}});
    document.querySelectorAll('article.board[id]').forEach(b => spy.observe(b));
  }}
  // paralaksa areny: warstwy przesuwają się wolniej niż strona (wyłączona przy ograniczonym ruchu)
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {{
    const layers = [...document.querySelectorAll('.arena [data-depth]')];
    let tick = false;
    addEventListener('scroll', () => {{
      if (tick) return; tick = true;
      requestAnimationFrame(() => {{
        const y = Math.min(scrollY, innerHeight * 1.2);
        layers.forEach(l => l.style.transform = `translate3d(0, ${{y * l.dataset.depth}}px, 0)`);
        document.documentElement.style.setProperty('--floor', `${{y * 0.6}}px`);
        tick = false;
      }});
    }}, {{passive: true}});
  }}
}}
</script>"""
    return page("Kto w Sejmie naprawdę pracuje?", body, path="")


VOTES = None  # (głosowania, analiza) z glosy.py, ustawiane w main()
SPEECH = None  # (per poseł, miejsca, liczba w rankingu) z mownica.py, ustawiane w main()


def render_mp(m, vs, avg, coms, inter, quest, has_photo):
    mid = m["id"]
    name = f'{m["firstName"]} {m["lastName"]}'
    up = "../"
    parts = []
    inactive = ""
    if not m.get("active"):
        inactive = '<p class="warn">Mandat wygasł' + (f': {e(m.get("inactiveCause"))}' if m.get("inactiveCause") else "") + \
                   (f' ({e(m.get("waiverDesc"))})' if m.get("waiverDesc") else "") + '.</p>'
    votes = f' · w wyborach zdobył(a) {num(m["numberOfVotes"])} głosów' if m.get("numberOfVotes") else ""
    prof = f' · {e(m["profession"])}' if m.get("profession") else ""
    import extra
    team = m.get("club") or "niezrzeszeni"
    tcol = extra.color(team, 0)
    lg = (avg.get("league") or {})
    def place(key):
        r = (lg.get(key) or {}).get(mid)
        return f'<span class="pl">{r}. w lidze</span>' if r else '<span class="pl">poza tabelą</span>'
    pct = f'{num(vs["pct"],1)}<small>%</small>' if vs and vs.get("total") else "–"
    first, last = m["firstName"], m["lastName"]
    since = ""
    if m.get("oathDate"):
        try:
            since = pdate(m["oathDate"])
        except Exception:
            since = e(m["oathDate"])
    bio = "".join(f'<div><dt>{k}</dt><dd>{v}</dd></div>' for k, v in [
        ("Klub", e(team)),
        ("Okręg", f'nr {e(m.get("districtNum",""))} · {e(m.get("districtName",""))}'),
        ("Województwo", e(m.get("voivodeship",""))),
        ("Głosy w wyborach", num(m["numberOfVotes"]) if m.get("numberOfVotes") else "–"),
        ("Zawód", e(m["profession"]) if m.get("profession") else "–"),
        ("Ślubowanie", since or "–"),
    ])
    parts.append(f"""<section class="pcard" style="--team:{tcol}">
  <div class="pcard-in">
    <span class="pcard-num" aria-hidden="true">{e(m.get("districtNum",""))}</span>
    <div class="pcard-photo">
      {photo_tag(mid, has_photo, up, 300, 375, ' class="portrait"', alt=f"{first} {last}, zdjęcie z Sejmu" if has_photo else "")}
    </div>
    <div class="pcard-body">
      <p class="pcard-team"><span class="dot"></span>{e(team)} <span class="season">Sezon {TERM}. kadencji Sejmu</span></p>
      <h1><span class="fn">{e(first)}</span> <span class="ln">{e(last)}</span></h1>
      <dl class="pcard-bio">{bio}</dl>
      <p class="pcard-act"><a class="btn" href="../pojedynek.html?a={mid}">Porównaj w pojedynku</a></p>
      {inactive}
    </div>
  </div>
  <div class="pcard-stats" role="list" aria-label="Statystyki sezonu">
    <div role="listitem"><span class="val">{pct}</span><span class="lab">frekwencja w głosowaniach</span>{place("pct")}</div>
    <div role="listitem"><span class="val">{num(len(inter))}</span><span class="lab">interpelacje</span>{place("inter")}</div>
    <div role="listitem"><span class="val">{num(len(quest))}</span><span class="lab">zapytania pisemne</span>{place("quest")}</div>
    <div role="listitem"><span class="val">{num(len([c for c in coms if not c.get("leave")]))}</span><span class="lab">komisje obecnie</span>{place("coms")}</div>
  </div>
</section>
<nav class="jump scroll"><a href="#glosowania">Frekwencja</a><a href="#jak-glosowal">Jak głosował(a)</a><a href="#mownica">Na mównicy</a><a href="#komisje">Komisje</a><a href="#interpelacje">Interpelacje</a><a href="#zapytania">Zapytania</a><a href="#majatek">Oświadczenia majątkowe</a></nav>""")

    # Głosowania
    if not vs or not vs["total"]:
        g = "<p>Brak danych o głosowaniach.</p>"
    else:
        rank = avg["rank"].get(mid)
        kp = f"""<div class="kpis">
    <div class="kpi big"><span class="v">{num(vs["pct"],1)}%</span><span class="l">głosowań z udziałem posła ({num(vs["voted"])} z {num(vs["total"])})</span></div>
    <div class="kpi"><span class="v">{num(vs["missed"])}</span><span class="l">opuszczonych głosowań, w tym {num(vs["excused"])} z usprawiedliwieniem</span></div>
    {f'<div class="kpi"><span class="v">{rank}.</span><span class="l">miejsce na {avg["n"]} posłów pod względem frekwencji</span></div>' if rank else ''}
  </div>"""
        rows = [(m["lastName"], vs["pct"], "me")]
        if avg["mean"]:
            rows.append(("Średnia Sejmu", avg["mean"], "avg"))
        if m.get("club") in avg["club"]:
            rows.append((f'Średnia klubu {m["club"]}', avg["club"][m["club"]], "avg"))
        bars = '<div class="bars" role="img" aria-label="Porównanie frekwencji posła ze średnią">' + "".join(
            f'<div class="row"><span class="lab">{e(l)}</span><span class="track"><span class="fill {c}" style="width:{p:.2f}%"></span></span><span class="num">{num(p,1)}%</span></div>'
            for l, p, c in rows) + "</div>"
        days = ""
        if vs["absent_days"]:
            trs = "".join(
                f'<tr><td data-l="Data">{pdate(d.get("date"))}</td><td data-l="Posiedzenie">{int(d.get("sitting",0))}</td>'
                f'<td data-l="Opuszczone" class="n">{int(d.get("numMissed",0))}</td><td data-l="Usprawiedl.">{"tak" if d.get("absenceExcuse") else "nie"}</td></tr>'
                for d in vs["absent_days"])
            days = (f'<details><summary>Dni, w których poseł nie oddał żadnego głosu ({len(vs["absent_days"])})</summary>'
                    f'<table class="stack"><thead><tr><th>Data</th><th>Posiedzenie</th><th>Opuszczone głosowania</th><th>Usprawiedliwienie</th></tr></thead><tbody>{trs}</tbody></table></details>')
        g = kp + bars + f'<p class="src">Okres: {pdate(vs["first"])} – {pdate(vs["last"])}. Liczone tylko dla dni, w których poseł sprawował mandat. Źródło: <a href="{e(API)}/MP/{mid}/votings/stats">API Sejmu, statystyki głosowań</a>.</p>' + days
    parts.append(f'<section class="band" id="glosowania"><h2>Udział w głosowaniach</h2>{g}</section>')
    if VOTES:
        import glosy
        parts.append(glosy.mp_section(mid, VOTES[0], VOTES[1], e, num, pdate, TERM, API))
    if SPEECH:
        import mownica
        parts.append(mownica.mp_section(mid, SPEECH[0], SPEECH[1].get(mid), SPEECH[2], e, num, pdate, TERM, API))

    # Komisje
    if coms:
        lis = "".join(
            f'<li><a href="https://www.sejm.gov.pl/Sejm{TERM}.nsf/agent.xsp?symbol=KOMISJAST&amp;NrKadencji={TERM}&amp;KodKom={e(c["code"])}">{e(c["name"])}</a>'
            f'<small>{(e(c["function"]) + " · ") if c.get("function") else ""}od {pdate(c.get("join"))}{(" do " + pdate(c["leave"])) if c.get("leave") else ""}</small></li>'
            for c in coms)
        k = f'<ul class="plain">{lis}</ul>'
    else:
        k = "<p>Poseł nie jest obecnie członkiem żadnej komisji sejmowej.</p>"
    parts.append(f'<section class="band" id="komisje"><h2>Komisje sejmowe</h2>{k}<p class="src">Sejm nie publikuje w otwartych danych list obecności posłów na posiedzeniach komisji, dlatego nie pokazujemy frekwencji w komisjach.</p></section>')

    # Interpelacje
    solo = sum(1 for i in inter if len(i.get("from") or []) == 1)
    years = {}
    for i in inter:
        y = (i.get("sentDate") or "")[:4]
        if y:
            years[y] = years.get(y, 0) + 1
    yhtml = '<p class="years">' + "".join(f"<span><b>{e(y)}</b> {n}</span>" for y, n in sorted(years.items())) + "</p>" if years else ""
    avg_kpi = f'<div class="kpi"><span class="v">{num(avg["inter_mean"])}</span><span class="l">średnio na posła w tej kadencji</span></div>' if avg["inter_mean"] is not None else ""
    last = "".join(
        f'<li><a href="{e(API)}/interpellations/{int(i["num"])}/body">{e(i.get("title") or ("Interpelacja nr " + str(i["num"])))}</a>'
        f'<small>{pdate(i.get("sentDate"))} · do: {e(", ".join(i.get("to") or []))}{(" · współautorów: " + str(len(i["from"]) - 1)) if len(i.get("from") or []) > 1 else ""}</small></li>'
        for i in inter[:8])
    parts.append(f"""<section class="band" id="interpelacje"><h2>Interpelacje</h2>
  <div class="kpis"><div class="kpi big"><span class="v">{num(len(inter))}</span><span class="l">interpelacji, w tym {num(solo)} złożonych samodzielnie</span></div>{avg_kpi}</div>
  {yhtml}
  <p class="src">Interpelacja to pisemne pytanie posła do rządu. Liczymy wszystkie, pod którymi poseł się podpisał, także wspólne z innymi posłami.</p>
  {('<h3>Ostatnie</h3><ul class="plain">' + last + '</ul>') if inter else ''}
</section>""")

    # Zapytania
    lastq = "".join(
        f'<li><a href="{e(API)}/writtenQuestions/{int(i["num"])}/body">{e(i.get("title") or ("Zapytanie nr " + str(i["num"])))}</a><small>{pdate(i.get("sentDate"))}</small></li>'
        for i in quest[:5])
    parts.append(f"""<section class="band" id="zapytania"><h2>Zapytania pisemne</h2>
  <div class="kpis"><div class="kpi big"><span class="v">{num(len(quest))}</span><span class="l">zapytań pisemnych</span></div></div>
  {('<ul class="plain">' + lastq + '</ul>') if quest else ''}
</section>""")

    parts.append(f"""<section class="band" id="majatek"><h2>Oświadczenia majątkowe</h2>
  <p>Posłowie składają oświadczenia majątkowe co roku, a Sejm publikuje je jako skany na stronie posła.</p>
  <p><a class="btn" href="{e(profile_url(mid))}">Otwórz oświadczenia na sejm.gov.pl</a></p>
  <p class="src">Na stronie posła wybierz zakładkę „Oświadczenia majątkowe”. Skany są dokumentem wiążącym. W kolejnej wersji serwisu planujemy pokazywać najważniejsze kwoty odczytane ze skanów.</p>
</section>
<section class="band muted"><h2>Czego tu nie ma</h2>
  <p>Podpisów pod projektami ustaw nie pokazujemy, bo API Sejmu nie udostępnia ich w podziale na posłów. Nie da się też zmierzyć, czy poseł czytał projekty ustaw. Pośrednio świadczą o tym udział w debatach i praca w komisjach. Pełny profil posła jest na <a href="{e(profile_url(mid))}">sejm.gov.pl</a>.</p>
</section>""")

    desc = f'Aktywność posła {name} ({m.get("club","")}) w Sejmie {TERM}. kadencji: głosowania, komisje, interpelacje, oświadczenia majątkowe.'
    return page(name, "\n".join(parts), depth=1, desc=desc, path=f"posel/{mid}.html")


ABOUT = """<section class="band">
  <h1>O serwisie i jak liczymy</h1>
  <p>{site} to darmowy serwis non profit. Chcemy, żeby każdy mógł w minutę sprawdzić, jak pracuje jego poseł albo senator. Nie oceniamy posłów i nie komentujemy polityki. Pokazujemy liczby z oficjalnych źródeł i zawsze podajemy, skąd pochodzą.</p>
  <h2>Skąd są dane</h2>
  <ul>
    <li>Dane o posłach, głosowaniach, komisjach, interpelacjach i zapytaniach pochodzą z <a href="https://api.sejm.gov.pl/">publicznego API Sejmu RP</a>. Strona jest przebudowywana automatycznie raz na dobę.</li>
    <li>Oświadczenia majątkowe publikuje Sejm jako skany na stronie każdego posła. Linkujemy do oryginałów.</li>
    <li>Weta i podpisy prezydenta liczymy z etapów procesu legislacyjnego w API Sejmu. Ustawa jest podpisana, gdy ma adres publikacji w Dzienniku Ustaw.</li>
    <li>Senat nie ma publicznego API. Dane senatorów (głosowania, wystąpienia, komisje, oświadczenia majątkowe) odczytujemy codziennie z tabel na stronach <a href="https://www.senat.gov.pl/sklad/senatorowie/">senat.gov.pl</a>. Senat nie podaje, które nieobecności były usprawiedliwione.</li>
    <li>Sondaże partyjne bierzemy z zestawienia na <a href="https://en.wikipedia.org/wiki/Opinion_polling_for_the_next_Polish_parliamentary_election">Wikipedii</a> (licencja CC BY-SA 4.0), które zbiera wyniki wszystkich pracowni. Średnia to średnia z ostatniego sondażu każdej pracowni z 30 dni.</li>
    <li>Gorące nagłówki to tytuły z publicznych kanałów RSS kilku portali o różnych profilach (Polsat News, RMF24, Rzeczpospolita, Onet, Wirtualna Polska, Gazeta.pl, Niezalezna.pl, OKO.press) oraz ze strony <a href="https://www.prezydent.pl/">prezydent.pl</a>. Odświeżamy je co 2 godziny. Pokazujemy tylko tytuł i link, artykuł czytasz u wydawcy. Część portali (np. TVN24, wPolityce, Do Rzeczy, Wprost) nie udostępnia kanału RSS dla serwisów takich jak nasz, dlatego ich nie ma.</li>
  </ul>
  <h2>Jak liczymy</h2>
  <ul>
    <li><b>Udział w głosowaniach</b>: liczba głosowań, w których poseł oddał głos, podzielona przez liczbę wszystkich głosowań w dniach, w których sprawował mandat. Usprawiedliwienie nieobecności pokazujemy osobno i nie zmienia ono głównego wyniku.</li>
    <li><b>Średnia Sejmu i klubu</b>: średnia arytmetyczna wyników wszystkich posłów kadencji. Klub to klub, do którego poseł należy dziś.</li>
    <li><b>Interpelacje</b>: wszystkie, pod którymi poseł jest podpisany, także wspólne. Osobno podajemy, ile złożył samodzielnie.</li>
    <li><b>Jak głosował</b>: imienne wyniki głosowań z API Sejmu. Większość klubu to głos, który oddała większość obecnych posłów klubu w danym głosowaniu. Przy remisie w klubie głosowania nie liczymy do zgodności.</li>
    <li><b>Na mównicy</b>: łączny czas i liczba wystąpień posła na sali plenarnej, z godzin początku i końca każdej wypowiedzi w stenogramach Sejmu. Nie liczymy prowadzenia obrad przez marszałka i wicemarszałków ani roli sekretarza. Wystąpienia ministrów i wiceministrów, którzy są posłami, liczymy.</li>
    <li><b>Strzałki w tablicach</b>: porównujemy miejsce w tabeli dziś z miejscem liczonym z danych sprzed 7 dni.</li>
    <li><b>Szukanie po miejscowości</b>: wyszukiwarka zna wszystkie gminy (2479). Przypisanie gmin do powiatów pochodzi z rejestru TERYT, w wersji z Wikipedii, a powiatów do okręgów wyborczych z Kodeksu wyborczego. Jeśli twojej wsi nie ma, wpisz nazwę gminy.</li>
    <li><b>Pojedynek</b>: punkt dostaje poseł z wyższym wynikiem w danej kategorii. To porównanie liczb, nie ocena jakości pracy.</li>
  </ul>
  <h2>Ograniczenia</h2>
  <p>Wysoka frekwencja czy dużo interpelacji nie mówią o jakości pracy posła. Sejm nie udostępnia w otwartych danych obecności na komisjach ani podpisów pod projektami ustaw w podziale na posłów, dlatego ich nie pokazujemy. Pracy w okręgu, spotkań z wyborcami i pracy w partii nie da się zmierzyć z tych danych.</p>
  <p>Serwis jest niezależny od Kancelarii Sejmu i partii politycznych. Kod źródłowy jest otwarty.</p>
  <h2 id="kontakt">Kontakt</h2>
  <p>Serwis prowadzi Marcin Koczan. Pytania, propozycje i błędy w danych zgłaszaj na <a href="mailto:kontakt@ligapolityczna.pl"><b>kontakt@ligapolityczna.pl</b></a> albo na <a href="https://github.com/gingerbanana3d/ligapolityczna/issues">GitHubie</a>. Przy błędzie podaj nazwisko posła i link do strony.</p>
</section>"""

NO_PHOTO = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 56 70"><rect width="56" height="70" fill="#e7e3dd"/><circle cx="28" cy="26" r="11" fill="#c9c2b8"/><path d="M8 70c2-16 11-24 20-24s18 8 20 24z" fill="#c9c2b8"/></svg>'


def share_pages():
    """Strony udostępniania t/<id>.html dla każdej tablicy ze strony głównej: własny tytuł i obrazek podglądu
    (og/<id>.png), a dla ludzi przekierowanie do tablicy na stronie głównej. Obrazki robi podglady.py;
    do tego czasu (i gdy się nie uda) leży tam ogólny obrazek serwisu."""
    html = (OUT / "index.html").read_text(encoding="utf-8")
    (OUT / "og").mkdir(exist_ok=True)
    (OUT / "t").mkdir(exist_ok=True)
    ids = []
    for m in re.finditer(r'<article class="board[^"]*" id="(tablica-[a-z0-9-]+)"( hidden)?>.*?<h3>(.*?)</h3>', html, flags=re.S):
        bid, hidden, title = m.group(1), m.group(2), re.sub(r"<[^>]+>", "", m.group(3)).strip()
        if hidden:
            continue  # tablica wypełniana w przeglądarce (np. Sprawdzone): bez własnego podglądu
        ids.append(bid)
        shutil.copy(ROOT / "static" / "og-liga.png", OUT / "og" / f"{bid}.png")
        url = SITE_URL + f"t/{bid}.html"
        img = SITE_URL + f"og/{bid}.png"
        desc = f"{title}: tablica z oficjalnych danych Sejmu RP, stan na {date.today().strftime('%d.%m.%Y')}."
        (OUT / "t" / f"{bid}.html").write_text(f"""<!DOCTYPE html>
<html lang="pl"><head><meta charset="utf-8">
<title>{e(title)} · {e(SITE_NAME)}</title>
<meta name="description" content="{e(desc)}">
<meta name="robots" content="noindex">
<link rel="canonical" href="{e(SITE_URL)}#{bid}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{e(SITE_NAME)}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}"><meta property="og:locale" content="pl_PL">
<meta property="og:image" content="{e(img)}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta http-equiv="refresh" content="0; url=../index.html#{bid}">
</head><body><p><a href="../index.html#{bid}">{e(title)}</a></p><script>location.replace('../index.html#{bid}')</script></body></html>
""", encoding="utf-8")
    shutil.copy(ROOT / "static" / "og-liga.png", OUT / "og" / "tabela.png")
    (OUT / "og" / "lista.txt").write_text("\n".join(ids + ["tabela"]) + "\n", encoding="utf-8")
    log(f"Strony udostępniania tablic: {len(ids)}")


def write_sitemap():
    """sitemap.xml ze wszystkich wygenerowanych stron HTML oraz robots.txt."""
    today = date.today().isoformat()
    urls = []
    for f in sorted(OUT.rglob("*.html")):
        rel = f.relative_to(OUT).as_posix()
        if rel.startswith("t/") or rel.startswith("google"):
            continue  # strony udostępniania tablic przekierowują na stronę główną
        if rel == "index.html":
            rel = ""
        elif rel.endswith("/index.html"):
            rel = rel[: -len("index.html")]
        urls.append(f"  <url><loc>{e(SITE_URL + rel)}</loc><lastmod>{today}</lastmod></url>")
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls) + "\n</urlset>\n", encoding="utf-8")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}sitemap.xml\n", encoding="utf-8")


def index_strip(mps, avg, stats, mv, all_inter, trows):
    """Cztery liczby pod nagłówkiem i pasek „Na bieżąco” na stronie głównej. Tylko dane z API, bez ocen."""
    import odpowiedzi
    kpis = []
    if avg.get("mean") is not None:
        kpis.append((f'{num(avg["mean"], 1)}%', "średnia frekwencja w głosowaniach", "y"))
    tot = max((s["total"] for s in stats.values() if s), default=0)
    if tot:
        kpis.append((num(tot), "głosowań w tej kadencji", ""))
    pct = [r["pct"] for r in trows if r.get("pct") is not None]
    if pct:
        zone = max(1, round(len(pct) * 0.1))
        srt = sorted(pct)
        down = sum(1 for v in pct if sum(1 for x in srt if x < v) < zone)
        kpis.append((num(down), "posłów w strefie spadkowej frekwencji", "r"))
    if any("answerDelayedDays" in it for it in all_inter):
        kpis.append((num(sum(1 for it in all_inter if odpowiedzi.late(it))), "interpelacji z odpowiedzią po terminie", ""))
    names = {m["id"]: f'{m["firstName"]} {m["lastName"]}' for m in mps}
    tick = []
    if VOTES and VOTES[0]:
        v = VOTES[0][-1]
        t = v.get("t") or "głosowanie"
        tick.append(f'<b>Ostatnie głosowanie ({e(pdate(v.get("d")))}):</b> {e(t[:110] + ("…" if len(t) > 110 else ""))}: '
                    f'za {num(v.get("y", 0))}, przeciw {num(v.get("no", 0))}, wstrz. {num(v.get("a", 0))}')
    if all_inter:
        it = max(all_inter, key=lambda x: x.get("sentDate") or "")
        au = next((names.get(int(a)) for a in it.get("from") or [] if str(a).isdigit() and int(a) in names), None)
        to = (it.get("to") or [""])[0]
        if au:
            tick.append(f'<b>Nowa interpelacja ({e(pdate(it.get("sentDate")))}):</b> {e(au)}' + (f', do: {e(to)}' if to else ""))
    if mv:
        mid, d, fr, to = mv[0]
        if mid in names:
            tick.append(f'<b>Zmiana klubu ({e(pdate(d))}):</b> {e(names[mid])}, {e(CLUB_LABELS.get(fr, fr))} → '
                        + (e(CLUB_LABELS.get(to, to)) if to else "poza klubem"))
    wk = sorted((r for r in trows if r.get("wt")), key=lambda r: (-r["wm"], r["s"]))
    if wk and wk[0]["wm"] > 0:
        r = wk[0]
        tick.append(f'<b>Najwięcej opuszczonych głosowań w ostatnim tygodniu:</b> {e(r["n"])} ({e(r["c"])}), '
                    f'{num(r["wm"])} z {num(r["wt"])}')
    return kpis, tick


def main():
    mps, stats, coms, inter, quest = collect()
    avg = averages(mps, stats, inter)

    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "posel").mkdir(parents=True)
    (OUT / "img").mkdir()
    (OUT / "assets").mkdir()
    shutil.copy(ROOT / "static" / "style.css", OUT / "assets" / "style.css")
    shutil.copy(ROOT / "static" / "og-liga.png", OUT / "assets" / "og-liga.png")
    for f in (ROOT / "static").glob("google*.html"):  # weryfikacja Google Search Console
        shutil.copy(f, OUT / f.name)
    (OUT / "assets" / "brak-zdjecia.svg").write_text(NO_PHOTO, encoding="utf-8")
    (OUT / ".nojekyll").write_text("")

    photos = set()
    def photo(m):
        if FIXTURES:
            return None
        try:
            req = urllib.request.Request(f'{API}/MP/{m["id"]}/photo-mini', headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read()
        except Exception:
            return None
        if raw and raw[:2] == b"\xff\xd8":
            (OUT / "img" / f'{m["id"]}.jpg').write_bytes(raw)
            return m["id"]
        return None
    with ThreadPoolExecutor(WORKERS) as ex:
        photos = {x for x in ex.map(photo, mps) if x}
    log(f"Zdjęć: {len(photos)}")

    import extra
    seats_html = veto_html = ""
    sejm_groups = None
    cl = []
    try:
        cl = api("/clubs", []) or []
        groups = sorted([(CLUB_LABELS.get(c["id"], c["id"]), int(c.get("membersCount") or 0)) for c in cl if c.get("membersCount")], key=lambda g: -g[1])
        sejm_groups = groups
        seats_html = extra.seats_board("Podział mandatów w Sejmie", groups, 460, e,
            "Liczba posłów w klubach i kołach według API Sejmu. Wolne mandaty zaznaczamy na szaro.", "tablica-mandaty")
    except Exception as ex:
        log(f"UWAGA: mandaty pominięte: {ex}")
    try:
        laws = extra.collect_vetoes(api, all_pages, log)
        veto_html = extra.veto_board(laws, e, num, pdate)
        dec_html = ""
        try:
            import decyzje
            dec_html = decyzje.board(decyzje.collect(api, log), e, num, pdate)
        except Exception as ex:
            log(f"UWAGA: decyzje prezydenta pominięte: {type(ex).__name__}: {ex}")
        pres = extra.president_page(laws, e, num, pdate, "<!--NEWS:prezydent--><!--/NEWS:prezydent-->" + dec_html)
        (OUT / "prezydent.html").write_text(page("Weta, podpisy i decyzje prezydenta", pres, path="prezydent.html"), encoding="utf-8")
    except Exception as ex:
        log(f"UWAGA: weta pominięte: {type(ex).__name__}: {ex}")
    imm_html = ""
    imm = []
    try:
        import immunitety
        imm = immunitety.collect(api, log, mps)
        imm_html = immunitety.board(imm, e, pdate, None)
        (OUT / "immunitety.html").write_text(page("Immunitety posłów", immunitety.page_body(imm, e, pdate, None), path="immunitety.html"), encoding="utf-8")
    except Exception as ex:
        log(f"UWAGA: immunitety pominięte: {type(ex).__name__}: {ex}")
    polls_html = ""
    try:
        import polls as pollsmod
        pl, _aggs = pollsmod.collect(log)
        cache = ROOT / "data" / "polls.json"
        if pl:
            cache.parent.mkdir(exist_ok=True)
            cache.write_text(json.dumps(pl[:200], ensure_ascii=False), encoding="utf-8")
        elif cache.exists():
            pl = json.loads(cache.read_text(encoding="utf-8"))
        polls_html = pollsmod.board(pollsmod.summary(pl), e, num, pdate, extra.color)
    except Exception as ex:
        log(f"UWAGA: sondaże pominięte: {type(ex).__name__}: {ex}")
    seats_html += polls_html
    global VOTES
    votes_html = ""
    try:
        import glosy
        vrecs = glosy.collect(api, log, ROOT / "cache" / "glosy", max(WORKERS, 12))
        if vrecs:
            VOTES = (vrecs, glosy.analyse(vrecs))
            votes_html = glosy.board(mps, VOTES[1], e, num, photos, board_row)
    except Exception as ex:
        log(f"UWAGA: głosowania imienne pominięte: {type(ex).__name__}: {ex}")
    global SPEECH
    speech_html = ""
    try:
        import mownica
        cdir = ROOT / "cache" / "mownica"
        per = mownica.summarize(mownica.collect(api, log, cdir, WORKERS))
        if per:
            act_ids = [m["id"] for m in mps if m.get("active")]
            mownica.add_topics(per, act_ids, lambda path: fetch_bytes(path, accept="text/html,*/*;q=0.8"), cdir, log, WORKERS)
            rk = mownica.ranks(per, act_ids)
            SPEECH = (per, rk, len(rk))
            speech_html = mownica.board(mps, per, e, num, photos, board_row)
    except Exception as ex:
        log(f"UWAGA: wystąpienia (mównica) pominięte: {type(ex).__name__}: {ex}")
    b = boards(mps, stats, inter, quest, avg)
    # okno transferowe (zmiany klubów) i interpelacje bez odpowiedzi w terminie
    import odpowiedzi
    tr_html = late_html = ""
    tr_count = None
    mv, all_inter, trows = [], [], []
    try:
        import transfery
        mv = transfery.moves(transfery.collect(api, cl, lambda cid: CLUB_LABELS.get(cid, cid), log, WORKERS))
        tr_count = transfery.per_mp(mv)
        tr_html = transfery.board(mv, [m for m in mps if m.get("active")], e, pdate, photos)
    except Exception as ex:
        log(f"UWAGA: transfery pominięte: {type(ex).__name__}: {ex}")
    try:
        all_inter = list({it.get("num"): it for lst in inter.values() for it in lst}.values())
        late_html = odpowiedzi.board(all_inter, e, num)
    except Exception as ex:
        log(f"UWAGA: odpowiedzi na interpelacje pominięte: {type(ex).__name__}: {ex}")
    naj_html = ""
    try:
        import tabela
        import glosy as _gl
        an = VOTES[1][0] if VOTES else None
        extra_cols = {
            "agree": {mid: round(o["agree_pct"], 1) for mid, o in an.items() if o["agree_pct"] is not None and o["cmp"] >= _gl.MIN_CMP} if an else None,
            "abst": {mid: o["A"] for mid, o in an.items()} if an else None,
            "tr": ({m["id"]: tr_count.get(m["id"], 0) for m in mps} if tr_count is not None else None),
            "late": ({m["id"]: odpowiedzi.per_mp(inter).get(m["id"], 0) for m in mps} if late_html else None),
        }
        trows = tabela.rows(mps, stats, inter, quest, coms, SPEECH[0] if SPEECH else None, photos, MIN_VOTES, WEEK_AGO,
                            tabela.okr_voivodeships(ROOT), extra_cols)
        import najgorsze
        naj_html = najgorsze.boards(trows, mps, photos, board_row, e, num, bool(SPEECH))
        (OUT / "liga.json").write_text(json.dumps(tabela.ranks_json(trows), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        (OUT / "tabela.html").write_text(page("Tabela ligowa Sejmu", tabela.body(trows, e, date.today().strftime('%d.%m.%Y'), pdate(WEEK_AGO),
            f'{num(avg["mean"] or 0, 1)}%', has_speech=bool(SPEECH)),
            desc="Wszyscy posłowie w jednej tabeli: frekwencja, nieobecności bez usprawiedliwienia, interpelacje, zapytania, wystąpienia i komisje. Sortowanie, filtry, strefa awansu i strefa spadkowa.",
            path="tabela.html", image="og/tabela.png"), encoding="utf-8")
    except Exception as ex:
        log(f"UWAGA: pełna tabela pominięta: {type(ex).__name__}: {ex}")
    wealth_html = ""
    try:
        import majatki
        wrecs, wrates = majatki.load()
        if wrecs:
            wealth_html = majatki.board(wrecs, e, num)
            (OUT / "majatki.html").write_text(page("Majątki według oświadczeń", majatki.page_body(wrecs, wrates, e, num), path="majatki.html"), encoding="utf-8")
            log(f"Majątki: {len(wrecs)} oświadczeń, czytelnych {sum(1 for r in wrecs if r.get('readable'))}")
    except Exception as ex:
        log(f"UWAGA: majątki pominięte: {type(ex).__name__}: {ex}")
    kpis, ticker = index_strip(mps, avg, stats, mv, all_inter, trows)
    front = ""
    try:
        import karty
        names = {m["id"]: f'{m["firstName"]} {m["lastName"]}' for m in mps}
        front = karty.section([karty.immunity(imm, e, pdate), karty.government(all_inter, e, num), karty.facts(),
                               karty.attendance(avg, trows, num), karty.transfers(mv, names, CLUB_LABELS, e, pdate)], SPRAWDZ_URL)
    except Exception as ex:
        log(f"UWAGA: karty Najważniejsze teraz pominięte: {type(ex).__name__}: {ex}")
    (OUT / "sprawdzone.html").write_text(page("Sprawdzone: fakty i manipulacje", '<section class="boards">' + fact_board().replace(' hidden>', '>', 1) + '</section>',
        desc="Nagłówki z portali sprawdzone na podstawie podanych źródeł: werdykt, uzasadnienie, brakujący kontekst i źródła.", path="sprawdzone.html"), encoding="utf-8")
    (OUT / "index.html").write_text(render_index(mps, avg, photos, imm_html + late_html + seats_html + (re.sub(r'<article class="board soon" id="tablica-majatek">.*?</article>', lambda m: wealth_html, render_boards(b, stats, inter, quest, avg, photos), flags=re.S) if wealth_html else render_boards(b, stats, inter, quest, avg, photos)) + naj_html + votes_html + tr_html + speech_html + veto_html, sejm_groups, kpis, ticker, front), encoding="utf-8")
    (OUT / "o-serwisie.html").write_text(page("O serwisie i jak liczymy", ABOUT.format(site=e(SITE_NAME)), path="o-serwisie.html"), encoding="utf-8")
    import regulamin
    (OUT / "regulamin.html").write_text(page("Regulamin", regulamin.page_body(SITE_NAME, e), desc=f"Regulamin serwisu {SITE_NAME}: zasady korzystania, źródła danych, analizy wspomagane AI i prywatność.", path="regulamin.html"), encoding="utf-8")
    avg["league"] = league(mps, avg, inter, quest, coms)
    for m in mps:
        mid = m["id"]
        html = render_mp(m, stats.get(mid), avg, coms.get(mid, []), inter.get(mid, []), quest.get(mid, []), mid in photos)
        (OUT / "posel" / f"{mid}.html").write_text(html, encoding="utf-8")

    summary = {"updated": date.today().isoformat(), "term": TERM, "mean_pct": avg["mean"], "club_mean": avg["club"],
               "mps": [{"id": m["id"], "name": f'{m["firstName"]} {m["lastName"]}', "club": m.get("club"),
                        "active": m.get("active"), "pct": round(stats[m["id"]]["pct"], 2) if stats.get(m["id"]) else None,
                        "interpellations": len(inter.get(m["id"], [])), "writtenQuestions": len(quest.get(m["id"], [])),
                        "kom": len([c for c in coms.get(m["id"], []) if not c.get("leave")]), "votes": m.get("numberOfVotes"),
                        "okr": m.get("districtNum"), "okrn": m.get("districtName"), "photo": m["id"] in photos,
                        "color": extra.color(m.get("club") or "niezrzeszeni", 0),
                        "agree": round(VOTES[1][0][m["id"]]["agree_pct"], 1) if VOTES and m["id"] in VOTES[1][0] and VOTES[1][0][m["id"]]["agree_pct"] is not None else None}
                       for m in mps]}
    (OUT / "dane.json").write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")
    if VOTES:
        (OUT / "glosy").mkdir(exist_ok=True)
        for m in mps:
            k = str(m["id"])
            (OUT / "glosy" / f"{k}.txt").write_text("".join(r["v"].get(k, ".")[0] for r in VOTES[0]), encoding="utf-8")
    try:
        gm = json.loads((ROOT / "data" / "okregi.json").read_text(encoding="utf-8"))
        gm = [[g[0], "gmina" if g[1].startswith("gmina w ") else g[1], g[2], g[3], g[4]] for g in gm]
        (OUT / "gminy.json").write_text(json.dumps(gm, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    except Exception as ex:
        log(f"UWAGA: mapa gmin pominięta: {type(ex).__name__}: {ex}")
    import pojedynek
    (OUT / "pojedynek.html").write_text(page("Pojedynek posłów", pojedynek.BODY,
        desc="Porównaj dwóch posłów: frekwencja, interpelacje, zapytania, komisje i zgodność głosów.", path="pojedynek.html"), encoding="utf-8")
    # Senat (osobne źródło; błąd nie blokuje publikacji Sejmu)
    try:
        import senat, senat_pages
        if os.environ.get("SENAT_FIXTURE"):
            sen = json.loads(Path(os.environ["SENAT_FIXTURE"]).read_text(encoding="utf-8"))
        else:
            sen = senat.collect(log=log)
        sphotos = set()
        def sphoto(x):
            if not x.get("photo") or os.environ.get("SENAT_FIXTURE"):
                return None
            raw = senat.get(x["photo"], timeout=20)
            if raw and raw[:2] == b"\xff\xd8":
                (OUT / "img" / f's{x["id"]}.jpg').write_bytes(raw)
                return x["id"]
            return None
        with ThreadPoolExecutor(WORKERS) as ex:
            sphotos = {x for x in ex.map(sphoto, sen) if x}
        if sen:
            senat_pages.build_senate(OUT, page, e, num, pdate, fold, sen, sphotos, log)
    except Exception as ex:
        log(f"UWAGA: Senat pominięty: {type(ex).__name__}: {ex}")
        sen = []
    # Gorące nagłówki (RSS portali + prezydent.pl); odświeża je też co 2 h workflow news.yml
    try:
        import news
        people = [{"n": f'{m["firstName"]} {m["lastName"]}', "s": m["lastName"], "u": f'posel/{m["id"]}.html', "k": "Sejm"} for m in mps if m.get("active")]
        people += [{"n": x["name"], "s": x["name"].split()[-1], "u": f'senat/{x["id"]}.html', "k": "Senat", "c": x.get("club") or "",
                    "o": x.get("district") or "", "f": f'img/s{x["id"]}.jpg' if x["id"] in sphotos else "", "x": 1 if x.get("inactive") else 0}
                   for x in sen if x.get("name")]
        people.append({"n": "Karol Nawrocki", "s": "Nawrocki", "u": "prezydent.html", "k": "Prezydent"})
        people.append({"n": "Andrzej Duda (były prezydent)", "s": "Duda", "u": "prezydent.html", "k": "Prezydent"})
        (OUT / "osoby.json").write_text(json.dumps(people, ensure_ascii=False), encoding="utf-8")
        hot = news.inject(OUT, news.load_or_collect(), page_fn=page)
        log(f"Nagłówki gotowe, w nagłówkach: {[h['s'] for h in hot]}")
    except Exception as ex:
        log(f"UWAGA: nagłówki pominięte: {type(ex).__name__}: {ex}")
    share_pages()
    write_sitemap()
    log(f"Gotowe: {len(mps)} stron posłów w {OUT}")


if __name__ == "__main__":
    main()
