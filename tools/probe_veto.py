import json, urllib.request
A = "https://api.sejm.gov.pl/sejm/term10"
def g(p):
    return json.loads(urllib.request.urlopen(urllib.request.Request(A + p, headers={"Accept": "application/json"}), timeout=60).read())
allp = []
off = 0
while True:
    c = g(f"/processes/passed?limit=500&offset={off}")
    if not c: break
    allp += c; off += 500
    if len(c) < 500: break
print("passed:", len(allp))
from collections import Counter
print(Counter(p.get("documentType") for p in allp).most_common(12))
laws = [p for p in allp if p.get("documentTypeEnum") == "BILL" or "ustawy" in (p.get("documentType") or "")]
print("laws:", len(laws), "z ELI DU:", sum(1 for p in laws if (p.get("ELI") or "").startswith("DU")))
def walk(st, out, depth=0):
    for s in st or []:
        out.append((depth, s.get("stageName"), s.get("stageType"), s.get("date"), s.get("decision")))
        walk(s.get("children"), out, depth + 1)
found = 0
for p in laws[::-1]:
    d = g(f"/processes/{p['number']}")
    flat = []; walk(d.get("stages"), flat)
    if any("VETO" in (x[1] or "").upper() or "Prezydent" in (x[1] or "") for x in flat):
        print("\n=== ", p["number"], p.get("title")[:120], p.get("ELI"))
        print("keys:", sorted(d.keys()))
        print("stage keys:", sorted((d.get("stages") or [{}])[0].keys()))
        for x in flat[-12:]: print("  " * x[0], x[1:])
        found += 1
    if found >= 3: break
# v2
