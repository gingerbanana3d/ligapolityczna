<?php
require __DIR__ . '/lib.php';
require __DIR__ . '/layout.php';
$id = (int)($_GET['id'] ?? 0);
$mp = $id ? sejm("/MP/$id") : null;
if (!$mp || empty($mp['lastName'])) {
    http_response_code(404);
    page_head('Nie znaleziono posła');
    echo '<section class="band"><h1>Nie znaleziono posła</h1><p><a href="./">Wróć do wyszukiwarki</a></p></section>';
    page_foot(); exit;
}
$name  = $mp['firstName'] . ' ' . $mp['lastName'];
$vs    = vote_stats($id);
$avg   = data_get('averages');
$rank  = null;
if ($avg && isset($avg['per_mp'][$id])) {
    $better = 0; foreach ($avg['per_mp'] as $p) if ($p > $avg['per_mp'][$id] + 1e-9) $better++;
    $rank = $better + 1;
}
$coms  = committees_of($id);
$inter = all_pages("/interpellations?from=$id");
$quest = all_pages("/writtenQuestions?from=$id");
$solo  = count(array_filter($inter, fn($i) => count($i['from'] ?? []) === 1));
$bySent = fn($a, $b) => strcmp($b['sentDate'] ?? '', $a['sentDate'] ?? '');
usort($inter, $bySent); usort($quest, $bySent);
$years = [];
foreach ($inter as $i) { $y = substr($i['sentDate'] ?? '', 0, 4); if ($y) $years[$y] = ($years[$y] ?? 0) + 1; }
ksort($years);

page_head($name, "Aktywność posła $name (" . ($mp["club"] ?? "") . ") w Sejmie " . TERM . ". kadencji: głosowania, komisje, interpelacje, oświadczenia majątkowe.");
?>
<section class="band mp">
  <img class="portrait" src="photo.php?id=<?= $id ?>" alt="Zdjęcie: <?= e($name) ?>" width="112" height="140">
  <div>
    <h1><?= e($name) ?></h1>
    <p class="meta"><?= e($mp['club'] ?? '') ?> · okręg nr <?= e($mp['districtNum'] ?? '') ?> (<?= e($mp['districtName'] ?? '') ?>), woj. <?= e($mp['voivodeship'] ?? '') ?></p>
    <p class="meta">Ślubowanie <?= e(pl_date($mp['oathDate'] ?? null)) ?><?= !empty($mp['numberOfVotes']) ? ' · w wyborach zdobył(a) ' . pl_num($mp['numberOfVotes']) . ' głosów' : '' ?><?= !empty($mp['profession']) ? ' · ' . e($mp['profession']) : '' ?></p>
    <?php if (empty($mp['active'])): ?><p class="warn">Mandat wygasł<?= !empty($mp['inactiveCause']) ? ': ' . e($mp['inactiveCause']) : '' ?><?= !empty($mp['waiverDesc']) ? ' (' . e($mp['waiverDesc']) . ')' : '' ?>.</p><?php endif; ?>
  </div>
</section>

<nav class="jump scroll"><a href="#glosowania">Głosowania</a><a href="#komisje">Komisje</a><a href="#interpelacje">Interpelacje</a><a href="#zapytania">Zapytania</a><a href="#majatek">Oświadczenia majątkowe</a></nav>

<section class="band" id="glosowania">
  <h2>Udział w głosowaniach</h2>
  <?php if (!$vs): ?><p>Brak danych o głosowaniach.</p><?php else: ?>
  <div class="kpis">
    <div class="kpi big"><span class="v"><?= pl_num($vs['pct'], 1) ?>%</span><span class="l">głosowań z udziałem posła (<?= pl_num($vs['voted']) ?> z <?= pl_num($vs['total']) ?>)</span></div>
    <div class="kpi"><span class="v"><?= pl_num($vs['missed']) ?></span><span class="l">opuszczonych głosowań, w tym <?= pl_num($vs['excused']) ?> z usprawiedliwieniem</span></div>
    <?php if ($rank): ?><div class="kpi"><span class="v"><?= $rank ?>.</span><span class="l">miejsce na <?= count($avg['per_mp']) ?> posłów pod względem frekwencji</span></div><?php endif; ?>
  </div>
  <?php if ($avg): $mean = $avg['mean_pct']; ?>
  <div class="bars" role="img" aria-label="Porównanie frekwencji posła ze średnią Sejmu">
    <div class="row"><span class="lab"><?= e($mp['lastName']) ?></span><span class="track"><span class="fill me" style="width:<?= round($vs['pct'], 2) ?>%"></span></span><span class="num"><?= pl_num($vs['pct'], 1) ?>%</span></div>
    <div class="row"><span class="lab">Średnia Sejmu</span><span class="track"><span class="fill avg" style="width:<?= round($mean, 2) ?>%"></span></span><span class="num"><?= pl_num($mean, 1) ?>%</span></div>
    <?php if (!empty($avg['club_mean'][$mp['club'] ?? ''])): $cm = $avg['club_mean'][$mp['club']]; ?>
    <div class="row"><span class="lab">Średnia klubu <?= e($mp['club']) ?></span><span class="track"><span class="fill avg" style="width:<?= round($cm, 2) ?>%"></span></span><span class="num"><?= pl_num($cm, 1) ?>%</span></div>
    <?php endif; ?>
  </div>
  <?php endif; ?>
  <p class="src">Okres: <?= e(pl_date($vs['first'])) ?> – <?= e(pl_date($vs['last'])) ?>. Liczone tylko dla dni, w których poseł sprawował mandat. Źródło: <a href="<?= e(API . "/MP/$id/votings/stats") ?>">API Sejmu, statystyki głosowań</a>.</p>
  <?php if ($vs['absent_days']): ?>
  <details><summary>Dni, w których poseł nie oddał żadnego głosu (<?= count($vs['absent_days']) ?>)</summary>
    <table class="stack"><thead><tr><th>Data</th><th>Posiedzenie</th><th>Opuszczone głosowania</th><th>Usprawiedliwienie</th></tr></thead><tbody>
    <?php foreach ($vs['absent_days'] as $d): ?>
      <tr><td data-l="Data"><?= e(pl_date($d['date'])) ?></td><td data-l="Posiedzenie"><?= (int)$d['sitting'] ?></td><td data-l="Opuszczone" class="n"><?= (int)$d['numMissed'] ?></td><td data-l="Usprawiedl."><?= !empty($d['absenceExcuse']) ? 'tak' : 'nie' ?></td></tr>
    <?php endforeach; ?>
    </tbody></table>
  </details>
  <?php endif; endif; ?>
</section>

<section class="band" id="komisje">
  <h2>Komisje sejmowe</h2>
  <?php if (!$coms): ?><p>Poseł nie jest obecnie członkiem żadnej komisji sejmowej albo dane są chwilowo niedostępne.</p>
  <?php else: ?>
  <ul class="plain">
    <?php foreach ($coms as $c): ?>
    <li><a href="https://www.sejm.gov.pl/Sejm<?= TERM ?>.nsf/agent.xsp?symbol=KOMISJAST&amp;NrKadencji=<?= TERM ?>&amp;KodKom=<?= e($c['code']) ?>"><?= e($c['name']) ?></a>
      <small><?= $c['function'] ? e($c['function']) . ' · ' : '' ?>od <?= e(pl_date($c['join'])) ?><?= $c['leave'] ? ' do ' . e(pl_date($c['leave'])) : '' ?></small></li>
    <?php endforeach; ?>
  </ul>
  <?php endif; ?>
  <p class="src">Sejm nie publikuje w otwartych danych list obecności posłów na posiedzeniach komisji, dlatego nie pokazujemy frekwencji w komisjach.</p>
</section>

<section class="band" id="interpelacje">
  <h2>Interpelacje</h2>
  <div class="kpis">
    <div class="kpi big"><span class="v"><?= pl_num(count($inter)) ?></span><span class="l">interpelacji, w tym <?= pl_num($solo) ?> złożonych samodzielnie</span></div>
    <?php if ($avg && isset($avg['inter_mean'])): ?><div class="kpi"><span class="v"><?= pl_num($avg['inter_mean'], 0) ?></span><span class="l">średnio na posła w tej kadencji</span></div><?php endif; ?>
  </div>
  <?php if ($years): ?><p class="years"><?php foreach ($years as $y => $n): ?><span><b><?= e($y) ?></b> <?= (int)$n ?></span><?php endforeach; ?></p><?php endif; ?>
  <p class="src">Interpelacja to pisemne pytanie posła do rządu. Liczymy wszystkie, pod którymi poseł się podpisał, także wspólne z innymi posłami.</p>
  <?php if ($inter): ?>
  <h3>Ostatnie</h3>
  <ul class="plain">
    <?php foreach (array_slice($inter, 0, 8) as $i): ?>
    <li><a href="<?= e(API . '/interpellations/' . (int)$i['num'] . '/body') ?>"><?= e($i['title'] ?? 'Interpelacja nr ' . $i['num']) ?></a><small><?= e(pl_date($i['sentDate'] ?? null)) ?> · do: <?= e(implode(', ', (array)($i['to'] ?? []))) ?><?= count($i['from'] ?? []) > 1 ? ' · współautorów: ' . (count($i['from']) - 1) : '' ?></small></li>
    <?php endforeach; ?>
  </ul>
  <?php endif; ?>
</section>

<section class="band" id="zapytania">
  <h2>Zapytania pisemne</h2>
  <div class="kpis"><div class="kpi big"><span class="v"><?= pl_num(count($quest)) ?></span><span class="l">zapytań pisemnych</span></div></div>
  <?php if ($quest): ?>
  <ul class="plain">
    <?php foreach (array_slice($quest, 0, 5) as $i): ?>
    <li><a href="<?= e(API . '/writtenQuestions/' . (int)$i['num'] . '/body') ?>"><?= e($i['title'] ?? 'Zapytanie nr ' . $i['num']) ?></a><small><?= e(pl_date($i['sentDate'] ?? null)) ?></small></li>
    <?php endforeach; ?>
  </ul>
  <?php endif; ?>
</section>

<section class="band" id="majatek">
  <h2>Oświadczenia majątkowe</h2>
  <p>Posłowie składają oświadczenia majątkowe co roku, a Sejm publikuje je jako skany na stronie posła. Ostatnie, za 2025 rok, opublikowano 3 czerwca 2026.</p>
  <p><a class="btn" href="<?= e(sejm_profile_url($id)) ?>">Otwórz oświadczenia na sejm.gov.pl</a></p>
  <p class="src">Na stronie posła wybierz zakładkę „Oświadczenia majątkowe”. Skany są dokumentem wiążącym. W kolejnej wersji serwisu planujemy pokazywać najważniejsze kwoty odczytane ze skanów.</p>
</section>

<section class="band muted">
  <h2>Czego tu nie ma</h2>
  <p>Liczby wystąpień na sali plenarnej i podpisów pod projektami ustaw nie pokazujemy, bo API Sejmu nie udostępnia ich w podziale na posłów. Nie da się też zmierzyć, czy poseł czytał projekty ustaw. Pośrednio świadczą o tym udział w debatach i praca w komisjach. Pełny profil posła jest na <a href="<?= e(sejm_profile_url($id)) ?>">sejm.gov.pl</a>.</p>
</section>
<?php page_foot();
