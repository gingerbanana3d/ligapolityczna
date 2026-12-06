"""
Sondaże partyjne z tabeli na Wikipedii (licencja CC BY-SA 4.0):
https://en.wikipedia.org/wiki/Opinion_polling_for_the_next_Polish_parliamentary_election
Czytamy pierwszą tabelę sondaży (najnowsze na górze). Gdy układ tabeli się zmieni,
funkcja zwraca pustą listę, a strona pokazuje ostatnie dane zapisane w data/polls.json.
"""
import html as htmlmod
import json, re, sys, urllib.parse, urllib.request
from datetime import date

PAGE = "Opinion_polling_for_the_next_Polish_parliamentary_election"
URL = "https://en.wikipedia.org/wiki/" + PAGE
UA = "LigaPolityczna/1.0 (serwis non profit; github.com/gingerbanana3d/posel-na-widoku)"
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
PARTY_PL = {"PiS": "PiS", "KO": "KO", "Polska 2050": "Polska 2050", "PL2050": "Polska 2050", "PSL": "PSL",
            "Lewica": "Lewica", "NL": "Lewica", "Razem": "Razem", "Konfederacja": "Konfederacja", "Konf.": "Konfederacja",
            "KKP": "Konfederacja Korony Polskiej", "R+": "Rozwój+", "Others": "inni", "Don't know": "nie wiem"}


def fetch_html():
    q = urllib.parse.urlencode({"action": "parse", "page": PAGE, "prop": "text", "format": "json", "formatversion": 2})
    req = urllib.request.Request("https://en.wikipedia.org/w/api.php?" + q, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["parse"]["text"]


def clean(cell):
    cell = re.sub(r"(?is)<sup.*?</sup>|<style.*?</style>", "", cell)
    return re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", " ", cell))).strip()


def to_num(s):
    m = re.search(r"\d+(?:[.,]\d+)?", s or "")
    return float(m.group(0).replace(",", ".")) if m else None


def parse(h, today=None):
    today = today or date.today()
    t = re.search(r'(?is)<table class="wikitable[^"]*".*?</table>', h)
    if not t:
        return []
    rows = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t.group(0))
    header = None
    out = []
    year, last_month = today.year, today.month
    for r in rows:
        ths = [clean(c) for c in re.findall(r"(?is)<th[^>]*>(.*?)</th>", r)]
        tds = re.findall(r"(?is)<td([^>]*)>(.*?)</td>", r)
        if ths and not tds and header is None and any("Polling" in x or "Fieldwork" in x for x in ths):
            header = ths
            continue
        if not header or len(tds) < 6:
            continue
        if any("colspan" in a and int(re.search(r'colspan="?(\d+)', a).group(1)) > 4 for a, _ in tds):
            continue  # wiersze z wynikami wyborów / opisem
        cells = [clean(c) for _, c in tds]
        if len(cells) != len(header):
            continue
        firm, fw = cells[0], cells[1]
        dm = re.findall(r"(\d{1,2})\s*([A-Za-z]{3})", fw)
        if not dm:
            continue
        day, mon = int(dm[-1][0]), MONTHS.get(dm[-1][1].lower())
        if not mon:
            continue
        ym = re.search(r"(20\d\d)", fw)
        if ym:
            year = int(ym.group(1))
        elif mon > last_month + 1:
            year -= 1
        last_month = mon
        parties = {}
        for name, val in zip(header[3:], cells[3:]):
            key = PARTY_PL.get(name)
            if key and key not in ("inni", "nie wiem"):
                v = to_num(val)
                if v is not None:
                    parties[key] = v
        if len(parties) >= 4:
            out.append({"firm": re.sub(r"\s*/.*$", "", firm).strip(), "media": firm, "date": f"{year:04d}-{mon:02d}-{day:02d}",
                        "sample": to_num(cells[2]), "parties": parties})
    return out


def collect(log=print):
    try:
        polls = parse(fetch_html())
        log(f"Sondaże: {len(polls)} wierszy, najnowszy {polls[0]['date'] if polls else '-'}")
        return polls
    except Exception as e:
        log(f"UWAGA: sondaże nie pobrane: {type(e).__name__}: {e}")
        return []


if __name__ == "__main__":
    p = collect()
    for x in p[:8]:
        print(json.dumps(x, ensure_ascii=False))
    print("firmy:", sorted(set(x["firm"] for x in p[:40])))

h = fetch_html()
ts = re.findall(r'(?is)<table class="wikitable[^"]*".*?</table>', h)
print("tabel:", len(ts))
t = ts[0] if ts else ""
rows = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t)
print("wierszy:", len(rows))
for r in rows[:5]:
    print("RAW:", re.sub(r"\s+", " ", r)[:900])
    print("TH:", [clean(c) for c in re.findall(r"(?is)<th[^>]*>(.*?)</th>", r)])
    print("TD:", [clean(c) for c in re.findall(r"(?is)<td[^>]*>(.*?)</td>", r)])
