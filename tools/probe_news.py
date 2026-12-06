"""Rozpoznanie: kanały RSS portali informacyjnych i strona prezydent.pl."""
import urllib.request, urllib.robotparser, re, xml.etree.ElementTree as ET
UA = "LigaPolityczna/1.0 (+https://gingerbanana3d.github.io/posel-na-widoku/)"
FEEDS = {
 "PAP": ["https://www.pap.pl/rss.xml", "https://www.pap.pl/kraj/rss.xml"],
 "Polsat News": ["https://www.polsatnews.pl/rss/polska.xml", "https://www.polsatnews.pl/rss/wszystkie.xml"],
 "TVN24": ["https://tvn24.pl/polska.xml", "https://tvn24.pl/najnowsze.xml"],
 "RMF24": ["https://www.rmf24.pl/fakty/polska/feed", "https://www.rmf24.pl/feed"],
 "Rzeczpospolita": ["https://www.rp.pl/rss_main", "https://www.rp.pl/rss/1019"],
 "Onet": ["https://wiadomosci.onet.pl/.feed", "https://wiadomosci.onet.pl/kraj.feed"],
 "Interia": ["https://wydarzenia.interia.pl/polska/feed", "https://wydarzenia.interia.pl/feed"],
 "WP": ["https://wiadomosci.wp.pl/rss.xml"],
 "Gazeta.pl": ["https://wiadomosci.gazeta.pl/pub/rss/wiadomosci_kraj.htm", "https://rss.gazeta.pl/pub/rss/wiadomosci.xml"],
 "Wprost": ["https://www.wprost.pl/rss", "https://www.wprost.pl/rss/polityka"],
 "Do Rzeczy": ["https://dorzeczy.pl/feed", "https://dorzeczy.pl/rss"],
 "wPolityce": ["https://wpolityce.pl/rss", "https://wpolityce.pl/polityka.rss"],
 "OKO.press": ["https://oko.press/feed"],
 "Gazeta Prawna": ["https://www.gazetaprawna.pl/rss.xml"],
 "Bankier": ["https://www.bankier.pl/rss/wiadomosci.xml"],
 "Polskie Radio 24": ["https://polskieradio24.pl/rss", "https://www.polskieradio.pl/Rss/1"],
 "TVP Info": ["https://www.tvp.info/rss", "https://tvp.info/rss/polska"],
 "Republika": ["https://tvrepublika.pl/rss", "https://tvrepublika.pl/feed"],
 "Notes from Poland": ["https://notesfrompoland.com/feed/"],
 "Sejm (komunikaty)": ["https://www.sejm.gov.pl/sejm10.nsf/rss.xsp"],
 "prezydent.pl": ["https://www.prezydent.pl/rss", "https://www.prezydent.pl/aktualnosci/rss"],
}
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=15)
    return r.status, r.headers.get("Content-Type", ""), r.read()
for name, urls in FEEDS.items():
    for u in urls:
        try:
            st, ct, b = get(u)
            root = ET.fromstring(b)
            items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
            t = [ (i.findtext("title") or i.findtext("{http://www.w3.org/2005/Atom}title") or "").strip() for i in items[:3]]
            d = items[0].findtext("pubDate") or items[0].findtext("{http://www.w3.org/2005/Atom}updated") if items else ""
            print(f"OK  {name:18} {u} items={len(items)} first={d!r}\n      {t}")
            break
        except Exception as ex:
            print(f"ERR {name:18} {u} {type(ex).__name__}: {str(ex)[:80]}")
print("\n== prezydent.pl ==")
for u in ["https://www.prezydent.pl/robots.txt"]:
    try: print(get(u)[2].decode("utf-8","replace")[:1500])
    except Exception as ex: print("ERR", ex)
for u in ["https://www.prezydent.pl/aktualnosci", "https://www.prezydent.pl/prawo/ustawy-podpisane", "https://www.prezydent.pl/prawo/ustawy-zawetowane", "https://www.prezydent.pl/aktualnosci/wydarzenia"]:
    try:
        st, ct, b = get(u); h = b.decode("utf-8", "replace")
        links = re.findall(r'<a[^>]+href="(/[^"]+)"[^>]*>\s*([^<]{25,160})', h)
        print(f"\nOK {u} {st} {len(h)}B\n", "\n ".join(f"{a} | {t.strip()}" for a, t in links[:25]))
        for m in re.findall(r'<(?:time|span)[^>]*class="[^"]*date[^"]*"[^>]*>([^<]+)', h)[:5]: print("  data:", m)
    except Exception as ex: print("ERR", u, ex)
