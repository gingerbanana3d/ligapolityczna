import json, urllib.request, urllib.parse, re
UA = {"User-Agent": "LigaPolityczna/1.0 (non profit; github.com/gingerbanana3d/ligapolityczna)"}
W = "https://pl.wikipedia.org/w/index.php?"


def raw(t):
    with urllib.request.urlopen(urllib.request.Request(W + urllib.parse.urlencode({"title": t, "action": "raw"}), headers=UA), timeout=60) as r:
        return r.read().decode()


out = {}
for n in range(1, 42):
    x = raw(f"Okręg wyborczy nr {n} do Sejmu Rzeczypospolitej Polskiej")
    m = re.search(r"'''Okręg wyborczy nr \d+ do Sejmu Rzeczypospolitej Polskiej'''(.*?)<ref", x, re.S)
    lead = m.group(1) if m else ""
    links = re.findall(r"\[\[([^|\]]+)(?:\|[^\]]*)?\]\]", lead)
    out[n] = {"lead": re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", lead)[:400], "links": links}
print("OKREGI_JSON", json.dumps(out, ensure_ascii=False))
g = raw("Lista_gmin_w_Polsce")
for off in (8000, 60000, 200000):
    print("=== GMINY @", off)
    print(g[off:off + 1500])
