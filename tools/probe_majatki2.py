"""Rozpoznanie 2: oświadczenia majątkowe senatorów (senat.gov.pl pozwala) - warstwa tekstowa i OCR."""
import sys, subprocess, re
sys.path.insert(0, ".")
import senat
subprocess.run("sudo apt-get -qq update >/dev/null; sudo apt-get -qq install -y poppler-utils tesseract-ocr tesseract-ocr-pol >/dev/null 2>&1", shell=True)
lst = senat.senator_list()
print("senatorów:", len(lst))
for s in lst[:40:13]:
    d = senat.senator_details(s)
    print("\n####", s["name"], len(d["declarations"]), "oświadczeń")
    for x in d["declarations"][:6]: print("   ", x["label"][:90], x["url"])
    if not d["declarations"]: continue
    x = d["declarations"][0]
    raw = senat.get(x["url"], timeout=60)
    open("/tmp/o.pdf", "wb").write(raw or b"")
    subprocess.run("pdfinfo /tmp/o.pdf | grep -E 'Pages|Producer|Creator'; echo '--- pdftotext:'; pdftotext -layout /tmp/o.pdf - | head -60", shell=True)
    subprocess.run("rm -f /tmp/p*.png; pdftoppm -r 250 -f 1 -l 3 -png /tmp/o.pdf /tmp/p; for f in /tmp/p*.png; do echo \"--- OCR $f\"; tesseract $f - -l pol 2>/dev/null | grep -v '^\\s*$' | head -70; done", shell=True)
