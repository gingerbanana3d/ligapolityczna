# Poseł na widoku — darmowy serwis o pracy posłów

Wyszukiwarka posłów Sejmu X kadencji: udział w głosowaniach na tle średniej Sejmu i klubu,
komisje, interpelacje, zapytania pisemne i link do oświadczeń majątkowych.
Dane: oficjalne API Sejmu (https://api.sejm.gov.pl). PHP 8.1+, bez bazy danych.

## Instalacja na seohost (lub innym hostingu z PHP)

1. W panelu ustaw dla domeny PHP 8.1 lub nowsze (8.3 zalecane).
2. Otwórz `config.php` i zmień:
   - `SITE_NAME` na nazwę serwisu,
   - `CRON_KEY` na długi losowy ciąg znaków (np. 40 liter i cyfr).
3. Wgraj całą zawartość tego folderu do katalogu domeny (zwykle `public_html`)
   przez FTP albo menedżer plików w panelu. Razem z plikami `.htaccess`.
4. Upewnij się, że katalogi `cache/` i `data/` mają prawo zapisu (755 zwykle wystarcza).
5. Ustaw zadanie cron w panelu, raz na dobę, np. o 3:00:
   `php /ścieżka/do/public_html/cron.php`
   Jeśli panel pozwala tylko na wywołanie adresu URL, ustaw co 10 minut między 3:00 a 4:00:
   `https://twojadomena.pl/cron.php?key=TWOJ_CRON_KEY`
   (każde wywołanie przelicza 80 posłów, po ok. 6 wywołaniach pojawia się "GOTOWE").
6. Uruchom cron raz ręcznie, żeby od razu policzyć średnie. Bez tego strona działa,
   tylko nie pokazuje porównania ze średnią Sejmu.

## Pliki
- `index.php` — wyszukiwarka; `posel.php?id=150` — karta posła; `o-serwisie.php` — metodologia
- `lib.php` — pobieranie z API z cache plikowym (6 h), `cron.php` — nocne średnie
- `photo.php` — zdjęcia posłów z API Sejmu (cache 30 dni)

## Test lokalny na danych przykładowych
`SEJM_FIXTURES=$PWD/tests/fixtures php -S localhost:8000` (przykładowe dane w `tests/fixtures`; pliki JSON nazwane wg ścieżki API). Katalogu `tests/` nie trzeba wgrywać na serwer.

## Dalszy rozwój
- odczyt kwot z oświadczeń majątkowych (OCR skanów z sejm.gov.pl),
- liczba wystąpień z transkrypcji posiedzeń,
- wyszukiwanie po okręgu / kodzie pocztowym.
