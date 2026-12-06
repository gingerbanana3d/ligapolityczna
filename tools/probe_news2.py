"""Rozpoznanie 2: luźne parsowanie RSS, prezydent.pl - struktura wpisów."""
import urllib.request, re, html
UA = "Mozilla/5.0 (compatible; LigaPolityczna/1.0; +https://gingerbanana3d.github.io/posel-na-widoku/)"
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=15)
    return r.read().decode("utf-8", "replace")
FEEDS = ["https://wpolityce.pl/rss", "https://www.pap.pl/rss.xml", "https://polskieradio24.pl/rss",
 "https://niezalezna.pl/rss", "https://niezalezna.pl/feed", "https://dorzeczy.pl/feed",
 "https://www.wprost.pl/rss", "https://tvn24.pl/polska.xml", "https://tvn24.pl/najnowsze.xml",
 "https://www.tvp.info/rss/polityka", "https://tvrepublika.pl/rss.xml", "https://www.gazetaprawna.pl/rss/",
 "https://www.money.pl/rss/rss.xml", "https://www.wnp.pl/rss/serwis_rss.xml", "https://www.polsatnews.pl/rss/polityka.xml",
 "https://www.rmf24.pl/fakty/polityka/feed", "https://wiadomosci.onet.pl/kraj.feed", "https://www.rp.pl/rss/1019",
 "https://wydarzenia.interia.pl/polska/feed", "https://rss.gazeta.pl/pub/rss/wiadomosci.xml", "https://natemat.pl/rss/wszystko"]
for u in FEEDS:
    try:
        t = get(u)
        items = re.findall(r"<item[\s>].*?</item>|<entry[\s>].*?</entry>", t, re.S)
        tit = [html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", (re.search(r"<title[^>]*>(.*?)</title>", i, re.S) or [None, ""])[1])).strip() for i in items[:3]]
        print(f"OK  {u} items={len(items)} len={len(t)} start={t[:80]!r}\n     {tit}")
    except Exception as ex:
        print(f"ERR {u} {type(ex).__name__}: {str(ex)[:80]}")
print("\n== prezydent.pl ==")
for u in ["https://www.prezydent.pl/aktualnosci", "https://www.prezydent.pl/prawo/ustawy-zawetowane", "https://www.prezydent.pl/prawo/ustawy-podpisane"]:
    try:
        h = get(u)
        links = sorted(set(re.findall(r'href="((?:https://www\.prezydent\.pl)?/(?:aktualnosci|prawo)/[^"#?]+/[^"#?]+)"', h)))
        print(f"\n{u}: {len(links)} linków")
        for l in links[:20]: print("  ", l)
        i = h.find(links[-1].replace("https://www.prezydent.pl", "")) if links else -1
        if i > 0: print("KONTEKST:", re.sub(r"\s+", " ", h[i-1200:i+800]))
    except Exception as ex: print("ERR", u, ex)
