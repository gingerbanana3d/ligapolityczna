<?php
function page_head(string $title, string $desc = ''): void { ?>
<!DOCTYPE html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title><?= e($title) ?> · <?= e(SITE_NAME) ?></title>
<meta name="description" content="<?= e($desc ?: 'Sprawdź, jak pracuje Twój poseł: głosowania, komisje, interpelacje i oświadczenia majątkowe. Dane z oficjalnego API Sejmu.') ?>">
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
<header class="top">
  <a class="brand" href="./"><span class="mark" aria-hidden="true"></span><?= e(SITE_NAME) ?></a>
  <form class="topsearch" action="./" method="get" role="search">
    <input type="search" name="q" placeholder="Nazwisko posła" aria-label="Szukaj posła" list="mplist">
  </form>
  <nav><a href="o-serwisie.php">O serwisie</a></nav>
</header>
<main>
<?php }

function page_foot(): void { ?>
</main>
<footer class="foot">
  <p><?= e(SITE_NAME) ?> to darmowy serwis non profit. Dane pochodzą z <a href="https://api.sejm.gov.pl/">oficjalnego API Sejmu RP</a> i stron <a href="https://www.sejm.gov.pl/">sejm.gov.pl</a>. Serwis nie jest powiązany z Kancelarią Sejmu ani z żadną partią.</p>
  <p><a href="o-serwisie.php">Jak liczymy</a></p>
</footer>
<?php mp_datalist(); ?>
</body>
</html>
<?php }

function mp_datalist(): void {
    echo '<datalist id="mplist">';
    foreach (mps() as $m) if (!empty($m['active'])) echo '<option value="' . e($m['firstName'] . ' ' . $m['lastName']) . '">';
    echo '</datalist>';
}
