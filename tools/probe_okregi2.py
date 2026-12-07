import json, urllib.request, urllib.parse, re
UA = {"User-Agent": "LigaPolityczna/1.0 (non profit; github.com/gingerbanana3d/ligapolityczna)"}


def get(u, t=60):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r:
        return r.read().decode()


W = "https://pl.wikipedia.org/w/"
for q in ["Okręg wyborczy nr 13", "Okręg wyborczy nr 1 "]:
    r = json.loads(get(W + "api.php?" + urllib.parse.urlencode({"action": "query", "list": "prefixsearch", "pssearch": q, "format": "json", "pslimit": 20})))
    print(q, [p["title"] for p in r["query"]["prefixsearch"]])
r = json.loads(get(W + "api.php?" + urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": "okręg wyborczy do Sejmu nr 13 Kraków powiat miechowski", "format": "json", "srlimit": 10})))
print("search", [p["title"] for p in r["query"]["search"]])
for t in ["Okręg wyborczy nr 13 (Sejm Rzeczypospolitej Polskiej)", "Okręg wyborczy nr 13 do Sejmu Rzeczypospolitej Polskiej", "Okręgi wyborcze do Sejmu Rzeczypospolitej Polskiej", "Okręgi wyborcze w Polsce"]:
    try:
        x = get(W + "index.php?" + urllib.parse.urlencode({"title": t, "action": "raw"}))
        print("RAW", t, len(x))
        print(x[:3000])
    except Exception as e:
        print("RAW", t, "err", e)
g = get(W + "index.php?title=Lista_gmin_w_Polsce&action=raw")
i = g.find("{|")
print("GMINY table at", i)
print(g[i:i + 2500])
