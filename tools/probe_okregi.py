import re, time, json, urllib.request, html
UA = {"User-Agent": "LigaPolityczna/1.0 (non profit; github.com/gingerbanana3d/ligapolityczna)"}


def get(u, t=60):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r:
        return r.read()


raw = get("https://api.sejm.gov.pl/eli/acts/DU/2022/1277/text.html").decode("utf-8", "replace")
txt = html.unescape(re.sub(r"<[^>]+>", " ", raw))
txt = re.sub(r"[ \t\r\f\v]+", " ", txt)
i = [m.start() for m in re.finditer(r"Załącznik nr 1", txt)]
print("len", len(txt), "zal1 at", i)
st = i[-1] if i else 0
print(txt[st:st + 3500])
print("=== okręg 41")
j = txt.rfind("41")
k = txt.find("Okręg wyborczy nr 41", st)
print(txt[k - 200:k + 1200] if k > 0 else txt[-2500:])
for t in ["Lista_gmin_w_Polsce", "Gminy_w_Polsce"]:
    try:
        r = get(f"https://pl.wikipedia.org/w/index.php?title={t}&action=raw").decode()
        print("WIKI", t, len(r))
        print(r[:1500])
    except Exception as e:
        print("WIKI", t, "err", e)
v = json.loads(get("https://api.sejm.gov.pl/sejm/term10/votings"))
print("dni", len(v), "głosowań", sum(d["votingsNum"] for d in v))
t0 = time.time()
for n in range(1, 21):
    get(f"https://api.sejm.gov.pl/sejm/term10/votings/71/{n}")
print("20 głosowań w", round(time.time() - t0, 1), "s")
x = json.loads(get("https://api.sejm.gov.pl/sejm/term10/votings/71/1"))
print({k: x[k] for k in x if k != "votes"})
print(sorted({vv.get("vote") for vv in x["votes"]}), list(x["votes"][0]))
