<?php
/*
 * Nocne odświeżanie danych: lista posłów, komisje, średnia frekwencja Sejmu i klubów,
 * średnia liczba interpelacji. Uruchamiaj raz na dobę.
 *   CLI (zalecane):  php /sciezka/do/cron.php
 *   Przez URL:       https://twojadomena.pl/cron.php?key=CRON_KEY   (przetwarza paczkami po 80 posłów;
 *                    ustaw w cronie co 10 minut w nocy albo wywołuj aż zobaczysz "GOTOWE")
 */
require __DIR__ . '/lib.php';
$cli = PHP_SAPI === 'cli';
if (!$cli && !hash_equals(CRON_KEY, (string)($_GET['key'] ?? ''))) { http_response_code(403); exit('Brak dostępu'); }
if (!$cli) header('Content-Type: text/plain; charset=utf-8');
@set_time_limit(0);
$batch = $cli ? 10000 : 80;
function say($s) { echo $s, "\n"; @flush(); }

$state = data_get('progress');
if (!$state || ($state['day'] ?? '') !== date('Y-m-d')) {
    // Początek nowego przebiegu: świeża lista posłów i komisji.
    $mps = sejm('/MP', 0);
    if (!$mps) exit("Nie udało się pobrać listy posłów z API Sejmu.\n");
    $com = sejm('/committees', 0);
    if ($com) data_put('committees', $com);
    $state = ['day' => date('Y-m-d'), 'todo' => array_column($mps, 'id'), 'per_mp' => [], 'club' => [], 'done' => false];
    say('Start: ' . count($state['todo']) . ' posłów');
}
if ($state['done']) exit("GOTOWE (dzisiejszy przebieg już zakończony)\n");

$clubs = [];
foreach (mps() as $m) $clubs[$m['id']] = $m['club'] ?? '';
$n = 0;
while ($state['todo'] && $n < $batch) {
    $id = array_shift($state['todo']); $n++;
    $vs = vote_stats((int)$id);
    if ($vs && $vs['total'] > 0) { $state['per_mp'][$id] = round($vs['pct'], 3); $state['club'][$id] = $clubs[$id] ?? ''; }
    usleep(150000); // nie obciążamy API Sejmu
}
data_put('progress', $state);
if ($state['todo']) exit('Przetworzono ' . $n . ', zostało ' . count($state['todo']) . "\n");

// Wszystkie interpelacje kadencji, żeby policzyć średnią na posła.
$inter = [];
for ($off = 0; $off < 100000; $off += 500) {
    $c = sejm("/interpellations?limit=500&offset=$off", 0);
    if (!$c) break;
    foreach ($c as $i) foreach (($i['from'] ?? []) as $f) $inter[(int)$f] = ($inter[(int)$f] ?? 0) + 1;
    if (count($c) < 500) break;
    usleep(150000);
}

$per = $state['per_mp'];
$byClub = [];
foreach ($per as $id => $p) $byClub[$state['club'][$id] ?? ''][] = $p;
$clubMean = [];
foreach ($byClub as $c => $arr) if ($c !== '') $clubMean[$c] = array_sum($arr) / count($arr);
$sorted = array_values($per); sort($sorted);
$mid = intdiv(count($sorted), 2);
$median = count($sorted) % 2 ? $sorted[$mid] : ($sorted[$mid - 1] + $sorted[$mid]) / 2;
$interMean = $inter ? array_sum(array_map(fn($id) => $inter[$id] ?? 0, array_keys($per))) / count($per) : null;

data_put('averages', [
    'updated' => date('Y-m-d'), 'mean_pct' => array_sum($per) / count($per), 'median_pct' => $median,
    'per_mp' => $per, 'club_mean' => $clubMean, 'inter_mean' => $interMean, 'inter_per_mp' => $inter,
]);
$state['done'] = true; data_put('progress', $state);

// Sprzątanie starego cache (starszego niż 3 dni, poza zdjęciami).
foreach (glob(CACHE_DIR . '/*.json') as $f) if (time() - filemtime($f) > 3 * 86400) @unlink($f);
say('GOTOWE: ' . count($per) . ' posłów, średnia ' . round(array_sum($per) / count($per), 2) . '%');
