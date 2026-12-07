"""Pojedynek dwóch posłów: porównanie kart obok siebie, w przeglądarce, z danych dane.json."""

BODY = """<section class="duel" aria-labelledby="duel-h">
  <h1 id="duel-h">Pojedynek posłów</h1>
  <p class="lead">Wybierz dwóch posłów i porównaj ich pracę w tej kadencji. Punkt dostaje ten, kto ma lepszy wynik w danej kategorii.</p>
  <form class="duel-pick" onsubmit="return false">
    <label>Pierwszy poseł <input list="duel-list" id="duel-a" autocomplete="off" placeholder="np. nazwisko"></label>
    <span class="vs" aria-hidden="true">VS</span>
    <label>Drugi poseł <input list="duel-list" id="duel-b" autocomplete="off" placeholder="np. nazwisko"></label>
    <button type="button" id="duel-rand">Losuj parę</button>
    <datalist id="duel-list"></datalist>
  </form>
  <div id="duel-out" aria-live="polite"></div>
  <p class="src">Dane: API Sejmu, stan na <span id="duel-date"></span>. Frekwencja to udział w głosowaniach w dniach sprawowania mandatu. Zgodność głosów liczymy tylko w głosowaniach, w których obaj posłowie oddali głos (za, przeciw albo wstrzymanie się).</p>
</section>
<script>
(async () => {
  const $ = s => document.querySelector(s);
  const d = await (await fetch('dane.json')).json();
  $('#duel-date').textContent = d.updated.split('-').reverse().join('.');
  const mps = d.mps.filter(m => m.active);
  const label = m => `${m.name} (${m.club || 'niezrzeszeni'})`;
  $('#duel-list').innerHTML = mps.map(m => `<option value="${label(m).replace(/"/g, '&quot;')}">`).join('');
  const byLabel = new Map(mps.map(m => [label(m), m]));
  const byId = new Map(d.mps.map(m => [String(m.id), m]));
  const fmt = (v, dec = 0) => v == null ? '–' : Number(v).toLocaleString('pl-PL', {minimumFractionDigits: dec, maximumFractionDigits: dec});
  const cats = [
    ['Frekwencja w głosowaniach', m => m.pct, v => v == null ? '–' : fmt(v, 1) + '%'],
    ['Interpelacje', m => m.interpellations, v => fmt(v)],
    ['Zapytania pisemne', m => m.writtenQuestions, v => fmt(v)],
    ['Komisje obecnie', m => m.kom, v => fmt(v)],
    ['Głosy w wyborach', m => m.votes, v => fmt(v)],
  ];
  const vec = {};
  async function votes(id) {
    if (!(id in vec)) { try { const r = await fetch('glosy/' + id + '.txt'); vec[id] = r.ok ? await r.text() : ''; } catch { vec[id] = ''; } }
    return vec[id];
  }
  const img = m => m.photo ? `img/${m.id}.jpg` : 'assets/brak-zdjecia.svg';
  async function show(a, b) {
    if (!a || !b) return;
    history.replaceState(null, '', `?a=${a.id}&b=${b.id}`);
    $('#duel-a').value = label(a); $('#duel-b').value = label(b);
    let sa = 0, sb = 0;
    const rows = cats.map(([name, get, f]) => {
      const x = get(a), y = get(b);
      let wa = '', wb = '';
      if (x != null && y != null && x !== y) { if (x > y) { wa = ' win'; sa++; } else { wb = ' win'; sb++; } }
      return `<div class="drow"><span class="dv${wa}">${f(x)}</span><span class="dn">${name}</span><span class="dv${wb}">${f(y)}</span></div>`;
    }).join('');
    const [va, vb] = await Promise.all([votes(a.id), votes(b.id)]);
    let same = 0, both = 0;
    for (let i = 0; i < Math.min(va.length, vb.length); i++) {
      const p = va[i], q = vb[i];
      if ('YNA'.includes(p) && 'YNA'.includes(q)) { both++; if (p === q) same++; }
    }
    const agree = both ? `<p class="dagree">Głosowali tak samo w <b>${fmt(100 * same / both, 1)}%</b> głosowań (${fmt(same)} z ${fmt(both)}).</p>` : '';
    const card = (m, s, w) => `<a class="dcard${w ? ' lead' : ''}" href="posel/${m.id}.html" style="--team:${m.color || '#FFC233'}">
      <img src="${img(m)}" alt="" width="120" height="150"><span class="dscore">${s}</span>
      <b>${m.name}</b><small>${m.club || 'niezrzeszeni'} · okręg ${m.okr || ''} ${m.okrn || ''}</small></a>`;
    $('#duel-out').innerHTML = `<div class="dhead">${card(a, sa, sa > sb)}<span class="dvs">${sa}:${sb}</span>${card(b, sb, sb > sa)}</div>
      <div class="dtable">${rows}</div>${agree}
      <p class="dshare"><button type="button" data-share>Kopiuj link do tego pojedynku</button></p>`;
    $('#duel-out [data-share]').onclick = e => { navigator.clipboard?.writeText(location.href); e.target.textContent = 'Skopiowano link'; };
  }
  const pick = () => show(byLabel.get($('#duel-a').value), byLabel.get($('#duel-b').value));
  $('#duel-a').addEventListener('change', pick); $('#duel-b').addEventListener('change', pick);
  const rnd = () => mps[Math.floor(Math.random() * mps.length)];
  $('#duel-rand').onclick = () => { const a = rnd(); let b = rnd(); while (b === a) b = rnd(); show(a, b); };
  const q = new URLSearchParams(location.search);
  const a = byId.get(q.get('a')), b = byId.get(q.get('b'));
  if (a && b) show(a, b);
  else if (a) { let b2 = rnd(); while (b2.id === a.id) b2 = rnd(); show(a, b2); }
  else $('#duel-rand').click();
})();
</script>"""
