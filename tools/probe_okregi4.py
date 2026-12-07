"""Generuje mapę gmina -> okręg wyborczy do Sejmu z Wikipedii (lista gmin + strony 41 okręgów).
Wynik wypisuje jako JSON w logu (linia OKR_OUT)."""
import json, urllib.request, urllib.parse, re
UA = {"User-Agent": "LigaPolityczna/1.0 (non profit; github.com/gingerbanana3d/ligapolityczna)"}
W = "https://pl.wikipedia.org/w/index.php?"


def raw(t):
    with urllib.request.urlopen(urllib.request.Request(W + urllib.parse.urlencode({"title": t, "action": "raw"}), headers=UA), timeout=60) as r:
        return r.read().decode()


def norm(t):
    return re.sub(r"\s+", " ", t.replace("_", " ")).strip().lower()


target = {}
whole = {}
for n in range(1, 42):
    x = raw(f"Okręg wyborczy nr {n} do Sejmu Rzeczypospolitej Polskiej")
    m = re.search(r"'''Okręg wyborczy nr \d+ do Sejmu Rzeczypospolitej Polskiej'''(.*?)<ref", x, re.S)
    ls = re.findall(r"\[\[([^|\]]+)(?:\|[^\]]*)?\]\]", m.group(1))
    rest = [l for l in ls if not l.lower().startswith("województwo")]
    for l in rest:
        target[norm(l)] = n
    if not rest:
        whole[norm(ls[0]).replace("województwo ", "")] = n
print("targets", len(target))
g = raw("Lista_gmin_w_Polsce")
rows = re.split(r"\n\|-", g)
out, miss = [], []
for r in rows:
    cells = [c.strip() for c in re.findall(r"^\|\s*(.*)$", r, re.M)]
    if len(cells) < 4 or not re.fullmatch(r"\d{7}", cells[0]):
        continue
    lk = lambda c: re.findall(r"\[\[([^|\]]+)(?:\|([^\]]*))?\]\]", c)
    gl, pl, wl = lk(cells[1]), lk(cells[2]), lk(cells[3])
    if not gl:
        continue
    gt, gtxt = gl[0][0], (gl[0][1] or gl[0][0])
    name = re.sub(r"^gmina\s+", "", gtxt).strip("' ")
    kind = re.search(r"\((gmina [^)]*?)(?: w | \(|\))", gt + ")")
    kind = kind.group(1) if kind else ("gmina" if gtxt.startswith("gmina") else "miasto")
    pt = pl[0][0] if pl else ""
    ptxt = (pl[0][1] or pl[0][0]) if pl else ""
    woj = (wl[0][1] or wl[0][0]) if wl else ""
    okr = whole.get(norm(woj).replace("województwo ", "")) or target.get(norm(pt)) or target.get(norm(gt)) or target.get(norm(re.sub(r"\s*\(.*\)$", "", gt)))
    if not okr:
        miss.append((cells[0], gt, pt))
        continue
    out.append([name, kind, ptxt, woj.replace("Województwo ", "").lower(), okr, cells[0]])
print("gmin", len(out), "brak", len(miss))
for x in miss:
    print("MISS", x)
print("OKR_OUT", json.dumps(out, ensure_ascii=False, separators=(",", ":")))
