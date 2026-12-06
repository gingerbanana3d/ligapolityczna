"""Jednorazowe rozpoznanie struktury stron Senatu (uruchamiane w GitHub Actions)."""
import re, sys, urllib.request
UA = "LigaPolityczna/1.0 (serwis non profit; github.com/gingerbanana3d/posel-na-widoku)"
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=40)
        b = r.read().decode("utf-8", "replace"); print(f"\n=== {u} -> {r.status}, {len(b)} B"); return b
    except Exception as e:
        print(f"\n=== {u} -> BŁĄD {e}"); return ""
h = get("https://www.senat.gov.pl/sklad/senatorowie/")
links = sorted(set(re.findall(r'href="(/sklad/senatorowie/senator,\d+,11,[^"]+)"', h)))
print(f"linków do senatorów: {len(links)}"); print("\n".join(links[:15]))
if links:
    u = links[0] if links[0].startswith("http") else "https://www.senat.gov.pl" + links[0]
    s = get(u)
    sub = sorted(set(re.findall(r'href="([^"]+)"', s)))
    print("\n".join(x for x in sub if re.search(r"glosow|oswiad|wystap|aktywn|komisj|senator,", x))[:4000])
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)); i = t.find("Klub"); print("TEKST:", t[max(0,i-300):i+1500])
    for x in sub:
        if "glosow" in x:
            g = get(x if x.startswith("http") else "https://www.senat.gov.pl" + x)
            txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", g))
            i = txt.find("łosow"); print(txt[max(0, i - 200): i + 2500]); break
    for x in sub:
        if "oswiad" in x:
            g = get(x if x.startswith("http") else "https://www.senat.gov.pl" + x)
            print("\n".join(sorted(set(re.findall(r'href="([^"]+\.pdf)"', g)))[:10])); break
