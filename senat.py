"""
Pobieranie danych o senatorach XI kadencji ze stron senat.gov.pl.
Senat nie ma publicznego API, więc dane czytamy z tabel HTML na stronach senatorów
(robots.txt na to pozwala). Gdy struktura strony się zmieni, parsery zwracają puste
wartości, a reszta serwisu buduje się dalej.
"""
import html as htmlmod
import json, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

B = "https://www.senat.gov.pl"
TERM = 11
UA = "LigaPolityczna/1.0 (serwis non profit; github.com/gingerbanana3d/posel-na-widoku)"


FAILS = []


def get(path, timeout=30, retries=4):
    url = path if path.startswith("http") else B + path
    err = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
            time.sleep(0.3)  # nie obciążamy serwera Senatu
            return body
        except Exception as e:
            err = e
            time.sleep(3 * (i + 1))
    FAILS.append(f"{url}: {type(err).__name__} {err}")
    return None


def text(h):
    h = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", " ", h)
    return re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def table_rows(h, after):
    """Wiersze (listy komórek tekstu) pierwszej tabeli po napisie `after`."""
    i = h.find(after)
    if i < 0:
        return []
    j = h.find("<table", i)
    if j < 0:
        return []
    k = h.find("</table>", j)
    rows = []
    for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", h[j:k]):
        cells = [text(c) for c in re.findall(r"(?is)<td[^>]*>(.*?)</td>", tr)]
        if cells:
            rows.append(cells)
    return rows


def to_int(s):
    s = re.sub(r"[^\d]", "", s or "")
    return int(s) if s else 0


def senator_list():
    raw = get("/sklad/senatorowie/")
    if not raw:
        return []
    h = raw.decode("utf-8", "replace")
    out, seen = [], set()
    for m in re.finditer(r'<img src="([^"]+)"[^>]*>\s*</div>\s*<a href="(/sklad/senatorowie/senator,(\d+),%d,[^"]+)">([^<]+)</a>' % TERM, h):
        sid = int(m.group(3))
        if sid in seen:
            continue
        seen.add(sid)
        out.append({"id": sid, "url": m.group(2), "name": htmlmod.unescape(m.group(4)).strip(), "photo": m.group(1)})
    if not out:  # zapasowo: same linki
        for m in re.finditer(r'href="(/sklad/senatorowie/senator,(\d+),%d,[^"]+)">([^<]+)</a>' % TERM, h):
            sid = int(m.group(2))
            if sid not in seen:
                seen.add(sid)
                out.append({"id": sid, "url": m.group(1), "name": htmlmod.unescape(m.group(3)).strip(), "photo": None})
    return out


def senator_details(s):
    sid = s["id"]
    prof = (get(s["url"]) or b"").decode("utf-8", "replace")
    t = text(prof)
    d = dict(s)
    m = re.search(r"Okręg wyborczy nr (\d+)", t)
    d["district"] = int(m.group(1)) if m else None
    m = re.search(r"((?:Klub|Koło) [^.]*?)\s+Od:", t)
    d["club_full"] = m.group(1).strip() if m else ""
    d["club"] = short_club(d["club_full"])
    d["inactive"] = bool(re.search(r"wygaś|wygas", t, re.I))
    d["committees"] = sorted(set(htmlmod.unescape(x).strip() for x in re.findall(
        r'href="/prace/komisje-senackie/komisja,\d+,[^"]+">([^<]+)</a>', prof) if "do " not in x.lower()[-16:]))

    vh = (get(f"/sklad/senatorowie/aktywnosc-glosowania,{sid},{TERM}.html") or b"").decode("utf-8", "replace")
    days = []
    for r in table_rows(vh, "Głosowania na posiedzeniach Senatu"):
        if len(r) >= 7 and re.match(r"\d{4}-\d{2}-\d{2}", r[1]):
            total, za, wstrz, przeciw = to_int(r[2]), to_int(r[3]), to_int(r[4]), to_int(r[5])
            days.append({"sitting": to_int(r[0]), "date": r[1][:10], "total": total, "voted": za + wstrz + przeciw})
    d["days"] = sorted(days, key=lambda x: x["date"])
    d["votes_total"] = sum(x["total"] for x in days)
    d["votes_voted"] = sum(x["voted"] for x in days)
    d["pct"] = 100 * d["votes_voted"] / d["votes_total"] if d["votes_total"] else None

    ah = (get(f"/sklad/senatorowie/aktywnosc,{sid},{TERM}.html") or b"").decode("utf-8", "replace")
    sp = []
    for r in table_rows(ah, "Wystąpienia na posiedzeniach Senatu"):
        if len(r) >= 4 and re.match(r"\d{4}-\d{2}-\d{2}", r[2]):
            sp.append({"sitting": to_int(r[0]), "date": r[2][:10], "topic": r[3], "stage": r[4] if len(r) > 4 else ""})
    d["speeches"] = sp

    oh = (get(f"/sklad/senatorowie/oswiadczenia,{sid},{TERM}.html") or b"").decode("utf-8", "replace")
    decl = []
    for href, label in re.findall(r'(?is)<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>', oh):
        lab = text(label)
        if "/osw/" in href or "majątk" in lab.lower():
            decl.append({"url": href if href.startswith("http") else B + href, "label": lab or "Oświadczenie majątkowe"})
    d["declarations"] = decl
    d["profile_url"] = B + s["url"]
    return d


CLUBS = [("Prawo i Sprawiedliwość", "PiS"), ("Koalicja Obywatelska", "KO"), ("Lewica", "Lewica"),
         ("Trzecia Droga", "Trzecia Droga"), ("Polska 2050", "Polska2050"), ("PSL", "PSL"),
         ("Polskie Stronnictwo Ludowe", "PSL"), ("Konfederacja", "Konfederacja"), ("Niezależni", "Niezależni")]


def short_club(full):
    for key, short in CLUBS:
        if key.lower() in (full or "").lower():
            return short
    return full[:40] if full else "niezrzeszeni"


def collect(workers=2, log=print, limit=None):
    lst = senator_list()
    log(f"Senatorów na liście: {len(lst)}")
    if limit:
        lst = lst[:limit]
    with ThreadPoolExecutor(workers) as ex:
        res = list(ex.map(senator_details, lst))
    # druga próba dla senatorów, u których nie udało się pobrać głosowań
    retry = [i for i, r in enumerate(res) if not r["votes_total"]]
    if retry:
        log(f"Senat: ponawiam {len(retry)} senatorów bez danych o głosowaniach")
        time.sleep(20)
        for i in retry:
            res[i] = senator_details(lst[i])
    if FAILS:
        log(f"Senat: nieudanych pobrań {len(FAILS)}, np. {FAILS[:3]}")
    log(f"Senat: z głosowaniami {sum(1 for r in res if r['votes_total'])}, z wystąpieniami {sum(1 for r in res if r['speeches'])}")
    return res


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    for r in collect(limit=n):
        r = dict(r, days=r["days"][-3:], speeches=r["speeches"][:2])
        print(json.dumps(r, ensure_ascii=False)[:1500])
