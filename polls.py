"""
Sondaże partyjne z tabeli na Wikipedii (licencja CC BY-SA 4.0):
https://en.wikipedia.org/wiki/Opinion_polling_for_the_next_Polish_parliamentary_election
Czytamy pierwszą tabelę sondaży (najnowsze na górze). Gdy układ tabeli się zmieni,
funkcja zwraca pustą listę, a strona pokazuje ostatnie dane zapisane w data/polls.json.
"""
import html as htmlmod
import json, re, sys, urllib.parse, urllib.request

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


def parse_table(t, kind):
    rows = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t)
    header = [clean(c) for c in re.findall(r"(?is)<th[^>]*>(.*?)</th>", rows[0])] if rows else []
    out = []
    for r in rows[1:]:
        tds = re.findall(r"(?is)<td([^>]*)>(.*?)</td>", r)
        if len(tds) != len(header):
            continue
        cells = [clean(c) for _, c in tds]
        iso = re.search(r'data-sort-value="(\d{4}-\d{2}-\d{2})', tds[1][0])
        if not iso:
            continue
        parties = {}
        for name, val in zip(header, cells):
            key = PARTY_PL.get(name)
            if key and key not in ("inni", "nie wiem"):
                v = to_num(val)
                if v is not None:
                    parties[key] = v
        if len(parties) < 4:
            continue
        firm = cells[0]
        sample = to_num(cells[2]) if kind == "poll" and len(cells) > 2 else None
        out.append({"firm": re.sub(r"\s*/.*$", "", firm).strip(), "media": firm, "date": iso.group(1),
                    "sample": sample, "parties": parties})
    out.sort(key=lambda x: x["date"], reverse=True)
    return out


def parse(h):
    polls, aggs = [], []
    for t in re.findall(r'(?is)<table class="wikitable[^"]*".*?</table>', h):
        first = re.search(r"(?is)<tr[^>]*>(.*?)</tr>", t)
        head = clean(first.group(1)) if first else ""
        if "Fieldwork" in head and not polls:
            polls = parse_table(t, "poll")
        elif "Aggregator" in head and not aggs:
            aggs = parse_table(t, "agg")
    return polls, aggs


def collect(log=print):
    try:
        polls, aggs = parse(fetch_html())
        log(f"Sondaże: {len(polls)} wierszy, najnowszy {polls[0]['date'] if polls else '-'}; agregatory: {len(aggs)}")
        return polls, aggs
    except Exception as e:
        log(f"UWAGA: sondaże nie pobrane: {type(e).__name__}: {e}")
        return [], []


if __name__ == "__main__":
    p, a = collect()
    for x in p[:8] + a[:3]:
        print(json.dumps(x, ensure_ascii=False))
    print("firmy:", sorted(set(x["firm"] for x in p[:40])))
