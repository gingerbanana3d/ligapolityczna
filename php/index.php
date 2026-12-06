<?php
require __DIR__ . '/lib.php';
require __DIR__ . '/layout.php';
$q = trim($_GET['q'] ?? '');
$res = $q !== '' ? search_mps($q) : [];
if (count($res) === 1) { header('Location: posel.php?id=' . (int)$res[0]['id']); exit; }
$avg = data_get('averages');
page_head($q ? "Wyniki: $q" : 'Sprawdź swojego posła');
?>
<section class="hero">
  <h1>Jak pracuje Twój poseł?</h1>
  <p class="lead">Wpisz nazwisko i zobacz udział w głosowaniach, komisje, interpelacje i oświadczenia majątkowe. Wszystko z oficjalnych danych Sejmu, bez komentarza politycznego.</p>
  <form class="bigsearch" action="./" method="get" role="search">
    <input type="search" name="q" value="<?= e($q) ?>" placeholder="np. Kowalski" aria-label="Nazwisko posła" list="mplist" autofocus>
    <button type="submit">Szukaj</button>
  </form>
  <?php if ($avg): ?>
  <p class="note">Średni udział posłów w głosowaniach w <?= TERM ?>. kadencji: <strong><?= pl_num($avg['mean_pct'], 1) ?>%</strong> (stan na <?= e(pl_date($avg['updated'])) ?>).</p>
  <?php endif; ?>
</section>

<?php if ($q !== ''): ?>
<section class="results">
  <h2><?= count($res) ? 'Znalezieni posłowie' : 'Nie znaleziono posła o takim nazwisku' ?></h2>
  <?php if (!count($res)): ?>
    <p>Sprawdź pisownię albo wpisz samo nazwisko. Szukamy wśród posłów <?= TERM ?>. kadencji.</p>
  <?php else: ?>
  <ul class="cards">
    <?php foreach ($res as $m): ?>
    <li><a href="posel.php?id=<?= (int)$m['id'] ?>">
      <img src="photo.php?id=<?= (int)$m['id'] ?>" alt="" width="56" height="70" loading="lazy">
      <span><strong><?= e($m['firstName'] . ' ' . $m['lastName']) ?></strong>
      <small><?= e($m['club'] ?? '') ?> · okręg <?= e($m['districtNum'] ?? '') ?> <?= e($m['districtName'] ?? '') ?><?= empty($m['active']) ? ' · mandat wygasł' : '' ?></small></span>
    </a></li>
    <?php endforeach; ?>
  </ul>
  <?php endif; ?>
</section>
<?php endif; ?>
<?php page_foot();
