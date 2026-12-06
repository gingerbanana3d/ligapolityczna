<?php
// Konfiguracja serwisu. Zmień SITE_NAME i CRON_KEY przed wgraniem na serwer.
const SITE_NAME = 'Poseł na widoku';
const TERM = 10;                       // kadencja Sejmu
const API = 'https://api.sejm.gov.pl/sejm/term' . TERM;
const CACHE_DIR = __DIR__ . '/cache';
const DATA_DIR  = __DIR__ . '/data';
const CACHE_TTL = 6 * 3600;            // dane posła odświeżane co 6 h
const CRON_KEY  = 'ZMIEN-TO-NA-DLUGI-LOSOWY-KLUCZ'; // do uruchamiania cron.php przez URL
// Tryb testowy: czyta odpowiedzi API z katalogu fixtures/ zamiast z sieci.
define('FIXTURES', getenv('SEJM_FIXTURES') ?: '');
