<?php
require __DIR__ . '/lib.php';
require __DIR__ . '/layout.php';
page_head('O serwisie i jak liczymy');
?>
<section class="band">
  <h1>O serwisie i jak liczymy</h1>
  <p><?= e(SITE_NAME) ?> to darmowy serwis non profit. Chcemy, żeby każdy mógł w minutę sprawdzić, jak pracuje jego poseł. Nie oceniamy posłów i nie komentujemy polityki. Pokazujemy liczby z oficjalnych źródeł i zawsze podajemy, skąd pochodzą.</p>
  <h2>Skąd są dane</h2>
  <ul>
    <li>Dane o posłach, głosowaniach, komisjach, interpelacjach i zapytaniach pochodzą z <a href="https://api.sejm.gov.pl/">publicznego API Sejmu RP</a>. Odświeżamy je co kilka godzin.</li>
    <li>Oświadczenia majątkowe publikuje Sejm jako skany na stronie każdego posła. Linkujemy do oryginałów.</li>
  </ul>
  <h2>Jak liczymy</h2>
  <ul>
    <li><b>Udział w głosowaniach</b>: liczba głosowań, w których poseł oddał głos, podzielona przez liczbę wszystkich głosowań w dniach, w których sprawował mandat. Usprawiedliwienie nieobecności pokazujemy osobno i nie zmienia ono głównego wyniku.</li>
    <li><b>Średnia Sejmu i klubu</b>: średnia arytmetyczna wyników wszystkich posłów kadencji, liczona raz na dobę. Klub to klub, do którego poseł należy dziś.</li>
    <li><b>Interpelacje</b>: wszystkie, pod którymi poseł jest podpisany, także wspólne. Osobno podajemy, ile złożył samodzielnie.</li>
  </ul>
  <h2>Ograniczenia</h2>
  <p>Wysoka frekwencja czy dużo interpelacji nie mówią o jakości pracy posła. Sejm nie udostępnia w otwartych danych obecności na komisjach ani podpisów pod projektami ustaw w podziale na posłów, dlatego ich nie pokazujemy. Pracy w okręgu, spotkań z wyborcami i pracy w partii nie da się zmierzyć z tych danych.</p>
  <p>Zauważyłeś błąd? Napisz do nas. Serwis jest niezależny od Kancelarii Sejmu i partii politycznych.</p>
</section>
<?php page_foot();
