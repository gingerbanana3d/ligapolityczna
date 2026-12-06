"""Rozpoznanie: skąd pobrać oświadczenia majątkowe posłów (PDF) i czy da się je odczytać."""
import urllib.request, re, subprocess, os
UAS = ["Mozilla/5.0 (compatible; LigaPolityczna/1.0; +https://ligapolityczna.pl)",
       "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"]
def get(u, ua=0):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UAS[ua]}), timeout=30)
    return r.status, r.headers.get("Content-Type", ""), r.read()
for u in ["https://www.sejm.gov.pl/robots.txt", "https://orka.sejm.gov.pl/robots.txt"]:
    try: print("==", u, "\n", get(u)[2].decode("utf-8", "replace")[:800])
    except Exception as ex: print("ERR", u, ex)
cands = ["https://www.sejm.gov.pl/Sejm10.nsf/posel.xsp?id=150&type=A",
         "https://www.sejm.gov.pl/Sejm10.nsf/posel.xsp?id=150&type=A&view=4",
         "https://www.sejm.gov.pl/Sejm10.nsf/oswiadczenia.xsp?id=150",
         "https://www.sejm.gov.pl/sejm10.nsf/oswiadczeniaMaj.xsp?id=150"]
pdfs = []
for u in cands:
    for ua in (0, 1):
        try:
            st, ct, b = get(u, ua); h = b.decode("utf-8", "replace")
            links = sorted(set(re.findall(r'href="([^"]*(?:\.pdf|ORKA|orka|oswiad|Oswiad|majat)[^"]*)"', h, re.I)))
            print(f"\nOK {u} ua={ua} {st} {len(h)}B links={len(links)}")
            for l in links[:25]: print("  ", l)
            for m in re.finditer(r"(?i)oświadcze[^<]{0,80}", h): print("   txt:", m.group(0)[:100]); break
            pdfs += [l for l in links if ".pdf" in l.lower()]
            break
        except Exception as ex:
            print(f"ERR {u} ua={ua} {ex}")
if pdfs:
    u = pdfs[0] if pdfs[0].startswith("http") else "https://www.sejm.gov.pl" + pdfs[0]
    try:
        st, ct, b = get(u, 1); open("/tmp/o.pdf", "wb").write(b)
        print("\nPDF", u, st, ct, len(b))
        subprocess.run("sudo apt-get -qq install -y poppler-utils tesseract-ocr tesseract-ocr-pol >/dev/null 2>&1; pdfinfo /tmp/o.pdf; pdftotext /tmp/o.pdf - | head -40; pdftoppm -r 200 -f 2 -l 2 -png /tmp/o.pdf /tmp/p; tesseract /tmp/p-*2.png - -l pol 2>/dev/null | head -80", shell=True)
    except Exception as ex: print("ERR pdf", ex)
