<?php
require_once __DIR__ . '/config.php';

function e($s): string { return htmlspecialchars((string)$s, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8'); }

/** Pobiera ścieżkę z API Sejmu (np. "/MP/150") z cache plikowym. Zwraca tablicę lub null. */
function sejm(string $path, int $ttl = CACHE_TTL) {
    $file = CACHE_DIR . '/' . md5($path) . '.json';
    if (is_file($file) && (time() - filemtime($file) < $ttl)) {
        return json_decode(file_get_contents($file), true);
    }
    $raw = fetch_raw($path);
    if ($raw === null) {   // API niedostępne: użyj starego cache, jeśli jest
        return is_file($file) ? json_decode(file_get_contents($file), true) : null;
    }
    $data = json_decode($raw, true);
    if ($data === null && trim($raw) !== 'null') return null;
    @file_put_contents($file, $raw, LOCK_EX);
    return $data;
}

function fetch_raw(string $path): ?string {
    if (FIXTURES) {
        $f = FIXTURES . '/' . trim(preg_replace('~[^a-zA-Z0-9]+~', '_', $path), '_') . '.json';
        return is_file($f) ? file_get_contents($f) : '[]';
    }
    $url = API . $path;
    if (function_exists('curl_init')) {
        $ch = curl_init($url);
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 25, CURLOPT_FOLLOWLOCATION => true,
            CURLOPT_HTTPHEADER => ['Accept: application/json'],
            CURLOPT_USERAGENT => 'PoselNaWidoku/1.0 (serwis non profit)',
        ]);
        $body = curl_exec($ch);
        $code = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);
        return ($body !== false && $code === 200) ? $body : null;
    }
    $ctx = stream_context_create(['http' => ['timeout' => 25, 'header' => "Accept: application/json\r\nUser-Agent: PoselNaWidoku/1.0\r\n"]]);
    $body = @file_get_contents($url, false, $ctx);
    return $body === false ? null : $body;
}

/** Zapis/odczyt danych liczonych przez cron (średnie Sejmu itp.). */
function data_get(string $name) {
    $f = DATA_DIR . "/$name.json";
    return is_file($f) ? json_decode(file_get_contents($f), true) : null;
}
function data_put(string $name, $value): void {
    file_put_contents(DATA_DIR . "/$name.json", json_encode($value, JSON_UNESCAPED_UNICODE), LOCK_EX);
}

/** Usuwa polskie znaki i wielkość liter, do wyszukiwania. */
function fold(string $s): string {
    $s = mb_strtolower($s, 'UTF-8');
    return strtr($s, ['ą'=>'a','ć'=>'c','ę'=>'e','ł'=>'l','ń'=>'n','ó'=>'o','ś'=>'s','ź'=>'z','ż'=>'z']);
}

function mps(): array { return sejm('/MP', 24 * 3600) ?: []; }

function search_mps(string $q): array {
    $q = fold(trim($q));
    if ($q === '') return [];
    $out = [];
    foreach (mps() as $m) {
        $name = fold(($m['firstName'] ?? '') . ' ' . ($m['lastName'] ?? ''));
        $rev  = fold(($m['lastName'] ?? '') . ' ' . ($m['firstName'] ?? ''));
        if (str_contains($name, $q) || str_contains($rev, $q)) $out[] = $m;
    }
    usort($out, fn($a, $b) => [$b['active'] ?? false, $a['lastName']] <=> [$a['active'] ?? false, $b['lastName']]);
    return $out;
}

/** Statystyki głosowań posła z /MP/{id}/votings/stats. */
function vote_stats(int $id): ?array {
    $rows = sejm("/MP/$id/votings/stats");
    if (!is_array($rows) || !$rows) return null;
    $t = $v = $m = $ex = 0; $days = []; $worst = [];
    foreach ($rows as $r) {
        $t += $r['numVotings']; $v += $r['numVoted']; $m += $r['numMissed'];
        if (!empty($r['absenceExcuse'])) $ex += $r['numMissed'];
        if ($r['numMissed'] > 0 && $r['numVoted'] == 0) $days[] = $r;
    }
    usort($days, fn($a, $b) => $b['numMissed'] <=> $a['numMissed']);
    return ['total' => $t, 'voted' => $v, 'missed' => $m, 'excused' => $ex,
            'pct' => $t ? 100 * $v / $t : 0,
            'pct_excused' => ($t - $ex) ? 100 * $v / ($t - $ex) : 0,
            'absent_days' => $days, 'first' => $rows[0]['date'] ?? null, 'last' => end($rows)['date'] ?? null];
}

/** Pobiera całą listę z paginacją (interpelacje, zapytania). */
function all_pages(string $path, int $page = 500): array {
    $all = [];
    for ($off = 0; $off < 20000; $off += $page) {
        $sep = str_contains($path, '?') ? '&' : '?';
        $chunk = sejm("$path{$sep}limit=$page&offset=$off");
        if (!is_array($chunk) || !$chunk) break;
        $all = array_merge($all, $chunk);
        if (count($chunk) < $page) break;
    }
    return $all;
}

function committees_of(int $id): array {
    $list = data_get('committees') ?? sejm('/committees', 24 * 3600) ?? [];
    $out = [];
    foreach ($list as $c) foreach (($c['members'] ?? []) as $mem) {
        if ((int)($mem['id'] ?? 0) === $id) {
            $out[] = ['code' => $c['code'], 'name' => $c['name'], 'function' => $mem['function'] ?? null,
                      'join' => $mem['joinDate'] ?? null, 'leave' => $mem['leaveDate'] ?? null];
        }
    }
    return $out;
}

function pl_num($n, int $d = 0): string { return number_format((float)$n, $d, ',', "\u{00A0}"); }
function pl_date(?string $d): string { return $d ? date('d.m.Y', strtotime($d)) : ''; }

function sejm_profile_url(int $id): string {
    return sprintf('https://www.sejm.gov.pl/Sejm%d.nsf/posel.xsp?id=%03d&type=A', TERM, $id);
}
