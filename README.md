# Liga Polityczna

Darmowy serwis non profit: wpisz nazwisko posła i zobacz, jak pracuje.
Udział w głosowaniach na tle średniej Sejmu i klubu, komisje, interpelacje,
zapytania pisemne i link do oświadczeń majątkowych. Dane z oficjalnego
[API Sejmu RP](https://api.sejm.gov.pl), bez komentarza politycznego.

Strona: https://ligapolityczna.pl/

## Jak to działa
- `build.py` (Python, sama biblioteka standardowa) pobiera dane z API Sejmu, a `senat.py` z tabel na senat.gov.pl (Senat nie ma API),
  statyczne strony do `_site/`: wyszukiwarkę, kartę każdego posła i `dane.json`.
- GitHub Actions (`.github/workflows/pages.yml`) uruchamia budowę codziennie w nocy,
  po każdej zmianie w `main` i ręcznie (zakładka Actions → „Run workflow”),
  a następnie publikuje wynik na GitHub Pages.
- Wygląd: `static/style.css`.

## Lokalnie
    python3 build.py                                   # prawdziwe dane (potrzebny internet)
    SEJM_FIXTURES=tests/fixtures python3 build.py      # dane przykładowe, bez sieci
    python3 -m http.server -d _site 8000

## Wersja PHP
W katalogu `php/` jest wersja na zwykły hosting z PHP (np. seohost), z instrukcją w `php/README.md`.

## Pomysły na dalej
- odczyt kwot z oświadczeń majątkowych (OCR skanów),
- liczba wystąpień z transkrypcji posiedzeń,
- wyszukiwanie po kodzie pocztowym.

## Licencja

Kod: [MIT](LICENSE). Dane pochodzą z oficjalnego API Sejmu RP i serwisu senat.gov.pl; sondaże z Wikipedii (CC BY-SA 4.0).
