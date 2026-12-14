"""Treść strony regulamin.html (regulamin serwisu i informacja o prywatności).

Zmiana regulaminu: popraw tekst i datę w STAN_NA. Strona buduje się razem z resztą serwisu.
"""

STAN_NA = "14.12.2026"

BODY = """<section class="band legal">
  <h1>Regulamin serwisu {site}</h1>
  <p class="fine">Obowiązuje od {stan}.</p>

  <h2 id="s1">§ 1. Postanowienia ogólne</h2>
  <ol>
    <li>Regulamin określa zasady korzystania z serwisu internetowego {site} dostępnego pod adresem <a href="https://ligapolityczna.pl/">ligapolityczna.pl</a> (dalej: Serwis), w tym z jego części z analizami nagłówków pod adresem sprawdz.ligapolityczna.pl.</li>
    <li>Regulamin jest regulaminem, o którym mowa w art. 8 ustawy z dnia 18 lipca 2002 r. o świadczeniu usług drogą elektroniczną.</li>
    <li>Serwis prowadzi Marcin Koczan (dalej: Usługodawca). Kontakt: <a href="mailto:kontakt@ligapolityczna.pl">kontakt@ligapolityczna.pl</a>.</li>
    <li>Serwis jest niekomercyjny (non profit) i bezpłatny. Nie wyświetla reklam, nie sprzedaje danych i nie wymaga zakładania konta.</li>
    <li>Serwis nie jest powiązany z Kancelarią Sejmu, Kancelarią Senatu, Kancelarią Prezydenta RP ani z żadną partią lub organizacją polityczną. Usługodawca nie przyjmuje od partii, polityków ani ich przedstawicieli wytycznych, materiałów promocyjnych ani finansowania.</li>
  </ol>

  <h2 id="s2">§ 2. Usługi</h2>
  <ol>
    <li>Usługodawca udostępnia bezpłatnie następujące usługi:
      <ul>
        <li>przeglądanie informacji o aktywności posłów, senatorów i Prezydenta RP (m.in. udział w głosowaniach, interpelacje, zapytania, wystąpienia, komisje, weta i podpisy ustaw) oraz tablic w formie tabel ligowych,</li>
        <li>wyszukiwarkę posłów i senatorów (także po miejscowości) i porównanie dwóch posłów („Pojedynek”),</li>
        <li>listę nagłówków z publicznych kanałów RSS portali informacyjnych, z linkami do artykułów u wydawców,</li>
        <li>analizy wybranych nagłówków i wypowiedzi przygotowywane z pomocą narzędzi sztucznej inteligencji i zatwierdzane przez człowieka (§ 5),</li>
        <li>przyciski udostępniania strony w serwisach zewnętrznych (np. X, Facebook, WhatsApp, Telegram).</li>
      </ul>
    </li>
    <li>Korzystanie z usług nie wymaga rejestracji. Umowa o świadczenie usług zostaje zawarta z chwilą otwarcia strony Serwisu i rozwiązuje się z chwilą jej opuszczenia.</li>
    <li>Wymagania techniczne: urządzenie z dostępem do internetu i aktualna przeglądarka internetowa. Część funkcji (wyszukiwarka, Pojedynek, ramka „Sprawdzone”) wymaga włączonej obsługi JavaScriptu.</li>
  </ol>

  <h2 id="s3">§ 3. Źródła danych i bezstronność</h2>
  <ol>
    <li>Dane o aktywności pochodzą wyłącznie z oficjalnych, publicznych źródeł: API Sejmu RP (api.sejm.gov.pl), stron sejm.gov.pl i senat.gov.pl. Sondaże pochodzą z zestawienia na Wikipedii (licencja CC BY-SA 4.0). Szczegóły opisuje strona <a href="o-serwisie.html">Jak liczymy</a>.</li>
    <li>Serwis nie komentuje polityki i nie ocenia poglądów. Miejsca w tabelach, noty i porównania są wynikiem jawnych wzorów opisanych na stronie „Jak liczymy”. Pokazują liczby, a nie jakość pracy posła lub senatora.</li>
    <li>Twarde dane o aktywności (głosowania, interpelacje, obecność itp.) są prezentowane oddzielnie od analiz nagłówków i wypowiedzi medialnych.</li>
    <li>Serwis jest aktualizowany automatycznie. Usługodawca dokłada staranności, ale nie odpowiada za błędy i opóźnienia w danych źródłowych. Wiążące są dane publikowane przez instytucje, z których pochodzą.</li>
  </ol>

  <h2 id="s4">§ 4. Treści zewnętrzne</h2>
  <ol>
    <li>Nagłówki portali są prezentowane jako tytuł z odnośnikiem do artykułu u wydawcy. Pełne artykuły czyta się na stronach wydawców, którzy odpowiadają za ich treść.</li>
    <li>Usługodawca nie odpowiada za treść ani działanie stron zewnętrznych, do których prowadzą odnośniki, w tym serwisów, przez które użytkownik udostępnia strony Serwisu.</li>
    <li>Kod źródłowy Serwisu jest udostępniony na licencji MIT. Zestawienia danych można wykorzystywać z podaniem źródła: Serwisu oraz instytucji, od której pochodzą dane.</li>
  </ol>

  <h2 id="s5">§ 5. Analizy wspomagane sztuczną inteligencją</h2>
  <ol>
    <li>Serwis automatycznie wybiera nagłówki zawierające twierdzenia, które da się sprawdzić w niezależnych źródłach (np. danych urzędowych, wynikach głosowań, statystykach publicznych). Projekt analizy przygotowuje model językowy (AI) udostępniany przez zewnętrznych dostawców, m.in. za pośrednictwem platformy OpenRouter.</li>
    <li>Do modeli AI przesyłane są wyłącznie treści publicznie dostępne: tytuły i fragmenty publikacji, ich adresy oraz wyniki wyszukiwania w źródłach. Serwis nie przesyła do modeli AI danych osobowych użytkowników.</li>
    <li>Każda analiza przed publikacją jest sprawdzana i zatwierdzana przez człowieka (redakcję Serwisu). Analiza podaje źródła, stopień pewności oraz, gdy dotyczy, brakujący kontekst.</li>
    <li>Analiza otrzymuje jedną z kategorii:
      <ul>
        <li><b>Prawda</b>: wypowiedź jest w pełni zgodna ze zweryfikowanymi faktami, oficjalnymi danymi i pełnym kontekstem zdarzenia, bez istotnych przemilczeń zmieniających jej sens.</li>
        <li><b>Raczej prawda</b>: wypowiedź jest w przeważającej części zgodna z faktami, a nieścisłości nie zmieniają jej zasadniczego sensu.</li>
        <li><b>Manipulacja</b>: wypowiedź wykorzystuje prawdziwy lub częściowo prawdziwy fragment informacji w sposób wprowadzający w błąd, np. przez wyrwanie z kontekstu, wybiórczy dobór danych, pominięcie kluczowych faktów, sugestię fałszywej przyczynowości lub zniekształcenie proporcji.</li>
        <li><b>Fałsz</b>: wypowiedź zawiera twierdzenia bezpośrednio sprzeczne ze zweryfikowanymi faktami, oficjalnymi dokumentami, wynikami głosowań lub danymi liczbowymi.</li>
        <li><b>Nie do zweryfikowania</b>: dostępne źródła nie pozwalają potwierdzić ani podważyć twierdzenia.</li>
      </ul>
    </li>
    <li>Kategoria dotyczy konkretnej wypowiedzi lub nagłówka, a nie osoby, partii ani wydawcy. Analiza ma charakter informacyjny.</li>
    <li>AI może się mylić. Każdy może zgłosić błąd w analizie (§ 7). Uzasadniona poprawka jest wprowadzana z widoczną adnotacją o zmianie albo analiza zostaje wycofana.</li>
  </ol>

  <h2 id="s6">§ 6. Zasady korzystania</h2>
  <ol>
    <li>Użytkownik korzysta z Serwisu zgodnie z prawem i dobrymi obyczajami. Zakazane jest dostarczanie treści o charakterze bezprawnym, w tym w wiadomościach kierowanych do Usługodawcy.</li>
    <li>Zakazane są działania zakłócające pracę Serwisu, w tym masowe, automatyczne odpytywanie w sposób przeciążający serwer.</li>
    <li>Serwis może mieć przerwy techniczne. Usługodawca może zmienić lub wyłączyć poszczególne funkcje.</li>
  </ol>

  <h2 id="s7">§ 7. Zgłoszenia, sprostowania i reklamacje</h2>
  <ol>
    <li>Błędy w danych, sprostowania analiz i reklamacje dotyczące działania Serwisu można zgłaszać na <a href="mailto:kontakt@ligapolityczna.pl">kontakt@ligapolityczna.pl</a> albo na <a href="https://github.com/gingerbanana3d/ligapolityczna/issues">GitHubie</a>. Warto podać link do strony i opis problemu.</li>
    <li>Usługodawca rozpatruje zgłoszenie w terminie 14 dni od jego otrzymania i odpowiada na adres, z którego zostało wysłane.</li>
  </ol>

  <h2 id="prywatnosc">§ 8. Prywatność</h2>
  <ol>
    <li>Serwis nie używa plików cookies, narzędzi analitycznych ani reklamowych i nie prowadzi kont użytkowników.</li>
    <li>Przy wyświetlaniu stron przeglądarka łączy się z serwerami zewnętrznymi, które mogą technicznie odnotować adres IP: GitHub Pages (hosting Serwisu), Google Fonts (czcionki) oraz sprawdz.ligapolityczna.pl (ramka „Sprawdzone”). Zasady tych dostawców opisują ich polityki prywatności.</li>
    <li>Administratorem danych osobowych przekazanych w korespondencji (np. adres e-mail, imię i nazwisko) jest Usługodawca. Dane są przetwarzane wyłącznie w celu rozpatrzenia zgłoszenia i udzielenia odpowiedzi, na podstawie art. 6 ust. 1 lit. f RODO (prawnie uzasadniony interes: obsługa korespondencji), przez czas potrzebny do załatwienia sprawy, nie dłużej niż 12 miesięcy od jej zakończenia. Dane nie są udostępniane innym podmiotom ani przekazywane do modeli AI.</li>
    <li>Osobie, której dane dotyczą, przysługuje prawo dostępu do danych, ich sprostowania, usunięcia, ograniczenia przetwarzania, wniesienia sprzeciwu oraz skargi do Prezesa Urzędu Ochrony Danych Osobowych.</li>
    <li>Serwis prezentuje informacje o posłach, senatorach i Prezydencie RP w zakresie, w jakim zostały upublicznione przez instytucje państwowe w związku z pełnieniem funkcji publicznych.</li>
  </ol>

  <h2 id="s9">§ 9. Postanowienia końcowe</h2>
  <ol>
    <li>Usługodawca może zmienić Regulamin, w szczególności z powodu zmiany funkcji Serwisu lub przepisów. Nowa wersja obowiązuje od dnia publikacji na tej stronie, z podaniem daty.</li>
    <li>W sprawach nieuregulowanych stosuje się prawo polskie.</li>
  </ol>
</section>"""


def page_body(site_name, e):
    return BODY.format(site=e(site_name), stan=STAN_NA)
