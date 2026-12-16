#!/usr/bin/env python3
"""Obrazki podglądu linku (og:image, 1200x630) dla każdej tablicy i dla pełnej tabeli.

Uruchamiane w GitHub Actions po build.py (potrzebny Playwright z Chromium):
    pip install playwright && python -m playwright install --with-deps chromium
    python3 podglady.py
Robi zrzut każdej tablicy z _site/index.html, wpisany w kartę 1200x630 z nazwą serwisu
i datą, i zapisuje go jako _site/og/<id-tablicy>.png. Strony udostępniania _site/t/<id>.html
(robi je build.py) wskazują na te pliki. Brak obrazka nie psuje strony: build.py wstawia
w jego miejsce ogólny obrazek serwisu.
Opcjonalnie: CHROMIUM=/ścieżka/do/chrome (lokalnie, gdy Chromium jest już zainstalowany)."""
import functools, http.server, os, sys, threading
from pathlib import Path

OUT = Path(__file__).resolve().parent / "_site"

CARD_JS = """([id, site, stamp]) => {
  document.documentElement.classList.remove('anim');
  const src = document.getElementById(id);
  if (!src || src.hidden || !src.offsetHeight) return false;
  const card = document.createElement('div');
  card.id = 'og-card';
  card.style.cssText = 'position:fixed;inset:0;width:1200px;height:630px;z-index:99999;background:radial-gradient(60% 50% at 15% 0%,rgba(255,214,120,.16),transparent 70%),#0A1A33;display:flex;flex-direction:column;padding:28px 40px 22px;box-sizing:border-box;overflow:hidden';
  const head = document.createElement('div');
  head.style.cssText = 'display:flex;justify-content:space-between;align-items:center;color:#EAF1FF;font:700 22px Unbounded,system-ui,sans-serif;margin-bottom:16px;flex:none';
  head.innerHTML = '<span style="display:flex;gap:12px;align-items:center"><span style="width:26px;height:26px;border-radius:50%;border:2px solid #F0384F;background:linear-gradient(#fff 50%,#F0384F 50%)"></span>' + site + '</span><span style="font:500 18px Onest,system-ui,sans-serif;color:#9FB2D6">' + stamp + '</span>';
  const box = document.createElement('div');
  box.style.cssText = 'flex:1;min-height:0;display:flex;justify-content:center;align-items:center;overflow:hidden';
  const b = src.cloneNode(true);
  b.removeAttribute('id');
  b.querySelectorAll('.shr, details, .more, script').forEach(x => x.remove());
  b.classList.add('on');
  b.style.cssText = 'width:1000px;margin:0;transform-origin:center center;flex:none';
  box.appendChild(b); card.append(head, box);
  document.body.appendChild(card);
  const avail = 630 - 28 - 22 - head.offsetHeight - 16, h = b.offsetHeight, s = Math.min(1.12, avail / h, 1120 / 1000);
  b.style.transform = 'scale(' + s + ')';
  return true;
}"""


def serve(root):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    h = functools.partial(Quiet, directory=str(root))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    from playwright.sync_api import sync_playwright
    ids = [l.strip() for l in (OUT / "og" / "lista.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    site = os.environ.get("SITE_NAME", "Liga Polityczna")
    srv = serve(OUT)
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    made = 0
    with sync_playwright() as pw:
        exe = os.environ.get("CHROMIUM")
        br = pw.chromium.launch(**({"executable_path": exe} if exe else {}))
        pg = br.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1, reduced_motion="reduce")
        stamp = ""
        for i, bid in enumerate(ids):
            target = "tabela.html" if bid == "tabela" else "index.html"
            if i == 0 or bid == "tabela" or pg.url.split("/")[-1] != target:
                pg.goto(base + target, wait_until="networkidle")
                pg.evaluate("document.fonts.ready")
                stamp = pg.evaluate("(document.querySelector('.kicker')||{}).textContent||''").split("·")[0].strip()
            if bid == "tabela":
                pg.evaluate("document.querySelectorAll('.top, .league .lead, .lg-filters, .lg-legend').forEach(x => x.style.display = 'none')")
                pg.screenshot(path=str(OUT / "og" / "tabela.png"))
                made += 1
                continue
            ok = pg.evaluate(CARD_JS, [bid, site, stamp])
            if not ok:
                print(f"pomijam {bid}: tablica ukryta albo pusta")
                continue
            pg.wait_for_timeout(150)
            pg.locator("#og-card").screenshot(path=str(OUT / "og" / f"{bid}.png"))
            pg.evaluate("document.getElementById('og-card').remove()")
            made += 1
        br.close()
    srv.shutdown()
    print(f"Obrazki podglądu: {made} z {len(ids)}")


if __name__ == "__main__":
    sys.exit(main())
