"""Rozpoznanie struktury stron Senatu (uruchamiane w GitHub Actions)."""
import re, urllib.request
UA = "LigaPolityczna/1.0 (serwis non profit; github.com/gingerbanana3d/posel-na-widoku)"
B = "https://www.senat.gov.pl"
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=40)
        b = r.read().decode("utf-8", "replace"); print(f"\n=== {u} -> {r.status}, {len(b)} B"); return b
    except Exception as e:
        print(f"\n=== {u} -> BŁĄD {e}"); return ""
def txt(h): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", h)))
def around(t, key, a=200, b=1500):
    i = t.find(key); print(f"--- [{key}] @{i}:", t[max(0, i - a): i + b] if i >= 0 else "BRAK")
h = get(B + "/sklad/senatorowie/")
i = h.find("senator,1043,11"); print("HTML wokół linku:", h[max(0, i - 600): i + 600])
s = get(B + "/sklad/senatorowie/senator,1043,11,grzegorz-schetyna.html")
t = txt(s); around(t, "Jesteś tutaj", 0, 2500)
print("linki:", "\n".join(sorted(set(x for x in re.findall(r'href="([^"]+)"', s) if re.search(r"1043|komisj|klub|okreg", x)))))
a = get(B + "/sklad/senatorowie/aktywnosc,1043,11.html"); around(txt(a), "Sylwetki -->", 0, 2500)
o = get(B + "/sklad/senatorowie/oswiadczenia,1043,11.html"); around(txt(o), "Sylwetki -->", 0, 1200)
print("pdf:", sorted(set(re.findall(r'href="([^"]+\.pdf)"', o)))[:8])
k = get(B + "/sklad/kluby-i-kola/"); around(txt(k), "Kluby i koła", 0, 1500)
