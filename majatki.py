"""Oświadczenia majątkowe: pobranie PDF, OCR (tesseract, język polski), odczyt kwot, zapis do bazy.

Baza to plik data/majatki.json w repozytorium (klucz: adres PDF). Każde oświadczenie czytamy raz,
kolejne uruchomienia przetwarzają tylko nowe pliki. Uruchamia go workflow majatki.yml.

Ręczne poprawki (np. dla oświadczeń pisanych odręcznie) wpisujemy w data/majatki_reczne.json:
{"<adres PDF>": {"cash_pln": 100000, "foreign": [[5000, "EUR"]], "securities_pln": 0, "realestate_pln": 800000}}
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "data" / "majatki.json"
MANUAL = ROOT / "data" / "majatki_reczne.json"
OCR_DIR = ROOT / "data" / "ocr"
CUR = {"eur": "EUR", "euro": "EUR", "€": "EUR", "usd": "USD", "dolar": "USD", "dolarów": "USD", "dolary": "USD", "$": "USD",
       "chf": "CHF", "frank": "CHF", "franków": "CHF", "gbp": "GBP", "funt": "GBP", "funtów": "GBP", "nok": "NOK", "sek": "SEK",
       "dkk": "DKK", "czk": "CZK", "cad": "CAD", "aud": "AUD", "jpy": "JPY", "huf": "HUF", "uah": "UAH"}


def log(m):
    print(f"[majątki] {m}", flush=True)


# --- odczyt kwot ---------------------------------------------------------------

NUM = re.compile(r"(?<![\d])(\d{1,3}(?:[  .]\d{3})+|\d+)(?:,(\d{1,2}))?(?:\s*(mln|tys\.?|tyś\.?))?", re.I)


def amount(s):
    """Pierwsza kwota w tekście, np. 'ok. 405000,00 zł' -> 405000.0, '1,2 mln' -> 1200000."""
    s = s.replace("O0", "00")
    m = re.search(r"(\d+),(\d+)\s*mln", s, re.I)
    if m:
        return float(f"{m.group(1)}.{m.group(2)}") * 1e6
    for m in NUM.finditer(s):
        v = float(re.sub(r"[  .]", "", m.group(1)) + ("." + m.group(2) if m.group(2) else ""))
        mult = (m.group(3) or "").lower()
        if mult.startswith("mln"):
            v *= 1e6
        elif mult.startswith("ty"):
            v *= 1e3
        # małe liczby bez "zł" to zwykle śmieci z OCR pisma odręcznego
        if v >= 1000 or re.match(r"\s*(zł|zl|pln|złotych)", s[m.end():m.end() + 10], re.I):
            return v
    return None


def amounts(s):
    out = []
    for m in NUM.finditer(s):
        v = float(re.sub(r"[  .]", "", m.group(1)) + ("." + m.group(2) if m.group(2) else ""))
        mult = (m.group(3) or "").lower()
        v *= 1e6 if mult.startswith("mln") else 1e3 if mult.startswith("ty") else 1
        out.append((v, m.end()))
    return out


def after(text, label, stop=None):
    i = text.lower().find(label)
    if i < 0:
        return ""
    t = text[i + len(label):]
    if stop:
        j = min([k for k in (t.lower().find(x) for x in stop) if k >= 0] or [len(t)])
        t = t[:j]
    return t


NONE = re.compile(r"nie dotyczy|nie posiadam|brak|^\W*-?\W*$", re.I)


def parse(text):
    t = re.sub(r"[ \t]+", " ", text)
    low = t.lower()
    res = {"cash_pln": None, "foreign": [], "securities_pln": None, "realestate_pln": None, "readable": False}
    # I. zasoby pieniężne
    pl = after(t, "walucie polskiej", ["walucie obcej", "papiery"])
    if pl:
        a = amount(pl)
        if a is not None:
            res["cash_pln"] = a
        elif NONE.search(pl[:60]):
            res["cash_pln"] = 0.0
    fx = after(t, "walucie obcej", ["papiery", "\nii", "\nil"])
    if fx and not NONE.match(fx.strip(" :.-")[:20] or "-"):
        for m in re.finditer(r"(\d[\d  .]*(?:,\d{1,2})?)\s*(?:tys\.?\s*)?([A-Za-zśćłóż€$]+)", fx):
            cur = CUR.get(m.group(2).lower().strip("."))
            v = amounts(m.group(1))
            v = v[0][0] if v else None
            if cur and v:
                res["foreign"].append([v, cur])
    sec = after(t, "na kwotę", ["\n1.", "dom", "mieszkanie"])
    a = amount(sec[:80]) if sec else None
    res["securities_pln"] = a if a else 0.0
    # II. nieruchomości: wszystkie "o wartości" między zasobami a sekcją III (spółki)
    start = low.find("papiery warto")
    end = low.find("uczestniczę w spółce")
    region = t[start:end] if start >= 0 and end > start else ""
    vals, empty = [], 0
    pos = [m.end() for m in re.finditer(r"o warto[śs]ci\s*:?", region, re.I)]
    for k, a0 in enumerate(pos):
        seg = region[a0:(pos[k + 1] if k + 1 < len(pos) else a0 + 200)][:200]
        seg = re.split(r"tytu[łl]|rodzaj|powierzchni", seg, flags=re.I)[0]
        if NONE.search(seg[:25]) and not re.search(r"\d", seg[:25]):
            empty += 1
            continue
        # kilka pozycji w jednej linii: "1) 200 000 zł, 2) ok. 100 000 zł"
        seg = re.sub(r"\b\d\)\s*", " ", seg)
        seg = re.sub(r"pkt\.?\s*[IVX\d.]+", " ", seg)
        for v, _ in amounts(seg):
            if v >= 1000:  # pomijamy powierzchnie i numery punktów
                vals.append(v)
    if vals:
        res["realestate_pln"] = sum(vals)
    elif pos and empty == len(pos):
        res["realestate_pln"] = 0.0
    res["readable"] = res["cash_pln"] is not None and (res["realestate_pln"] is not None)
    return res


# --- kursy NBP -----------------------------------------------------------------

def nbp_rates():
    try:
        with urllib.request.urlopen("https://api.nbp.pl/api/exchangerates/tables/A?format=json", timeout=20) as r:
            tab = json.load(r)[0]
        rates = {x["code"]: x["mid"] for x in tab["rates"]}
        rates["_date"] = tab["effectiveDate"]
        return rates
    except Exception as ex:
        log(f"NBP niedostępne: {ex}")
        return {"EUR": 4.25, "USD": 3.65, "CHF": 4.55, "GBP": 4.9, "_date": "szacunek"}


def totals(rec, rates):
    fx = sum(v * rates.get(c, 0) for v, c in rec.get("foreign", []))
    rec["foreign_pln"] = round(fx)
    parts = [rec.get("cash_pln") or 0, fx, rec.get("securities_pln") or 0, rec.get("realestate_pln") or 0]
    rec["total_pln"] = round(sum(parts))
    return rec


# --- pobranie i OCR ----------------------------------------------------------------

def ocr_pdf(raw, max_pages=8):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "o.pdf"
        p.write_bytes(raw)
        txt = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True).stdout
        if len(re.sub(r"\s", "", txt)) > 400:
            return txt, "tekst"
        subprocess.run(["pdftoppm", "-r", "220", "-l", str(max_pages), "-gray", "-png", str(p), f"{d}/p"], check=True)
        out = []
        for img in sorted(Path(d).glob("p*.png")):
            out.append(subprocess.run(["tesseract", str(img), "-", "-l", "pol", "--psm", "4"], capture_output=True, text=True).stdout)
        return "\n".join(out), "ocr"


def pick_latest(decl):
    """Najnowsze oświadczenie: 'wg stanu na dzień 31.12.RRRR' z największym rokiem, inaczej pierwsze."""
    best, by = None, -1
    for x in decl:
        m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", x["label"])
        y = int(m.group(3)) if m else 0
        if y > by:
            best, by = x, y
    return best, (by if by > 0 else None)


def senate_jobs():
    import senat
    jobs = []
    for s in senat.senator_list():
        oh = (senat.get(f"/sklad/senatorowie/oswiadczenia,{s['id']},{senat.TERM}.html") or b"").decode("utf-8", "replace")
        decl = []
        for href, label in re.findall(r'(?is)<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>', oh):
            lab = senat.text(label)
            if "/osw/" in href or "majątk" in lab.lower():
                decl.append({"url": href if href.startswith("http") else senat.B + href, "label": lab or "Oświadczenie majątkowe"})
        latest, year = pick_latest(decl)
        if latest:
            jobs.append({"chamber": "senat", "id": s["id"], "name": s["name"], "url": latest["url"], "label": latest["label"], "year": year})
    return jobs, senat.get


def run(limit=None):
    db = json.loads(DB.read_text(encoding="utf-8")) if DB.exists() else {}
    jobs, getter = senate_jobs()
    log(f"oświadczeń do sprawdzenia: {len(jobs)}, w bazie: {len(db)}")
    todo = [j for j in jobs if j["url"] not in db][: limit or None]
    OCR_DIR.mkdir(parents=True, exist_ok=True)

    def work(j):
        raw = getter(j["url"], timeout=90)
        if not raw or not raw.startswith(b"%PDF"):
            log(f"brak PDF: {j['name']}")
            return None
        txt, how = ocr_pdf(raw)
        rec = dict(j, how=how, read_at=datetime.now(timezone.utc).date().isoformat(), **parse(txt))
        key = f"{j['chamber']}-{j['id']}-{j.get('year') or 'start'}"
        (OCR_DIR / f"{key}.txt").write_text(txt, encoding="utf-8")
        rec["ocr_file"] = f"data/ocr/{key}.txt"
        log(f"{j['name']}: {how}, gotówka {rec['cash_pln']}, nieruchomości {rec['realestate_pln']}, czytelne={rec['readable']}")
        return rec

    with ThreadPoolExecutor(int(os.environ.get("OCR_WORKERS", "4"))) as ex:
        for rec in ex.map(work, todo):
            if rec:
                db[rec["url"]] = rec
    # aktualne powiązanie osoba -> najnowsze oświadczenie
    current = {f"{j['chamber']}-{j['id']}": j["url"] for j in jobs}
    for url, rec in db.items():
        rec["current"] = current.get(f"{rec['chamber']}-{rec['id']}") == url
    DB.parent.mkdir(exist_ok=True)
    DB.write_text(json.dumps(db, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    log(f"zapisano {len(db)} oświadczeń, nowych {len(todo)}")


def load(rates=None):
    """Dla build.py: aktualne oświadczenia z ręcznymi poprawkami i sumami w zł."""
    if not DB.exists():
        return [], {}
    db = json.loads(DB.read_text(encoding="utf-8"))
    manual = json.loads(MANUAL.read_text(encoding="utf-8")) if MANUAL.exists() else {}
    rates = rates or nbp_rates()
    out = []
    for url, rec in db.items():
        if not rec.get("current"):
            continue
        if url in manual:
            rec.update(manual[url])
            rec["readable"] = True
            rec["manual"] = True
        out.append(totals(rec, rates))
    return out, rates


if __name__ == "__main__":
    run(int(sys.argv[1]) if len(sys.argv) > 1 else None)


# --- HTML ------------------------------------------------------------------------

def zl(v, num):
    if v is None:
        return "?"
    if v >= 1e6:
        return f"{num(v / 1e6, 2)} mln zł"
    return f"{num(round(v))} zł"


NOTE = ("Kwoty odczytujemy automatycznie (OCR) z ostatniego oświadczenia. Suma = środki w zł + waluty po kursie NBP + papiery wartościowe "
        "+ zadeklarowana wartość nieruchomości. Często obejmuje majątek wspólny z małżonkiem. Nie uwzględnia długów, samochodów ani udziałów w spółkach. "
        "Zawsze sprawdzaj w oryginale (link przy nazwisku).")


def board(recs, e, num, up=""):
    ok = sorted([r for r in recs if r.get("readable")], key=lambda r: -r["total_pln"])
    if not ok:
        return ""
    bad = len(recs) - len(ok)
    rows = []
    for i, r in enumerate(ok[:3], 1):
        img = f'<img src="{up}img/s{r["id"]}.jpg" alt="" width="40" height="50" loading="lazy" onerror="this.src=\'{up}assets/brak-zdjecia.svg\'">'
        sub = f'gotówka {zl((r.get("cash_pln") or 0) + r.get("foreign_pln", 0), num)} · nieruchomości {zl(r.get("realestate_pln"), num)}'
        rows.append(f'<li class="br m{i}"><span class="pos">{i}</span><a class="who" href="{up}senat/{r["id"]}.html">{img}<span><b>{e(r["name"])}</b>'
                    f'<small>{e(sub)}</small></span></a><span class="val">{zl(r["total_pln"], num)}</span></li>')
    return f"""<article class="board" id="tablica-majatek">
  <header><h3>Najbogatsi według oświadczeń majątkowych</h3><span class="tag">Senat · {len(ok)} oświadczeń</span></header>
  <ol class="rows">{''.join(rows)}</ol>
  <p class="bnote">Senatorowie, ostatnie oświadczenia. {bad} oświadczeń jest pisanych odręcznie i czekają na ręczny odczyt. Posłów dodamy, gdy Kancelaria Sejmu udostępni pliki. <a href="{up}majatki.html">Pełne zestawienie i metoda →</a></p>
</article>"""


def page_body(recs, rates, e, num):
    ok = sorted([r for r in recs if r.get("readable")], key=lambda r: -r["total_pln"])
    bad = sorted([r for r in recs if not r.get("readable")], key=lambda r: r["name"])
    gh = "https://github.com/gingerbanana3d/ligapolityczna/blob/main/"
    rows = "".join(
        f'<tr><td data-l="#">{i}</td><td data-l="Senator"><a href="senat/{r["id"]}.html">{e(r["name"])}</a></td>'
        f'<td class="n" data-l="Zasoby pieniężne">{zl((r.get("cash_pln") or 0) + r.get("foreign_pln", 0) + (r.get("securities_pln") or 0), num)}</td>'
        f'<td class="n" data-l="Nieruchomości">{zl(r.get("realestate_pln"), num)}</td><td class="n" data-l="Razem"><b>{zl(r["total_pln"], num)}</b></td>'
        f'<td data-l="Źródło"><a href="{e(r["url"])}">{e(r.get("label") or "PDF")}</a>{" · poprawione ręcznie" if r.get("manual") else ""}'
        f'{(" · <a href=" + chr(34) + gh + e(r["ocr_file"]) + chr(34) + ">tekst OCR</a>") if r.get("ocr_file") else ""}</td></tr>'
        for i, r in enumerate(ok, 1))
    badl = "".join(f'<li><a href="{e(r["url"])}">{e(r["name"])}</a></li>' for r in bad)
    return f"""<section class="band">
  <p class="kicker">Oświadczenia majątkowe · Senat XI kadencji</p>
  <h1>Majątki według oświadczeń</h1>
  <p class="lead">{e(NOTE)}</p>
  <p class="note">Kursy walut: {("NBP, tabela A z " + e(str(rates.get("_date")))) if rates.get("_date") != "szacunek" else "szacunkowe (NBP było niedostępne)"}. Posłów dodamy, gdy Kancelaria Sejmu udostępni pliki oświadczeń (strona Sejmu blokuje pobieranie automatyczne).</p>
  <table class="ptab"><thead><tr><th>#</th><th>Senator</th><th>Zasoby pieniężne</th><th>Nieruchomości</th><th>Razem</th><th>Źródło</th></tr></thead><tbody>{rows}</tbody></table>
  {f'<h2>Do ręcznego odczytu ({len(bad)})</h2><p>Te oświadczenia są pisane odręcznie albo skan jest nieczytelny dla OCR. Uzupełniamy je ręcznie.</p><ul class="plain">{badl}</ul>' if bad else ''}
</section>"""
