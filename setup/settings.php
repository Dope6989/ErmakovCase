<?php
// Проверка после lab.py start. Не меняет настройки, не отправляет письмо.
if (PHP_SAPI !== 'cli') {
    exit(1);
}
define('CLI_SCRIPT', true);
require '/var/www/html/config.php';

$failures = 0;
function check_setting(string $label, bool $ok): void {
    global $failures;
    if (!$ok) {
        $failures++;
    }
    echo ($ok ? '[OK] ' : '[ОШИБКА] ') . $label . PHP_EOL;
}

echo 'Moodle ' . $CFG->release . ' / ' . gmdate('Y-m-d H:i:s') . " UTC\n";
check_setting('Установлен пакет ru', get_string_manager()->translation_exists('ru'));
check_setting('Основной язык сайта — ru', ($CFG->lang ?? '') === 'ru');
check_setting('Автовыбор языка браузера выключен', isset($CFG->autolang) && !$CFG->autolang);
check_setting('Язык администратора — ru', get_admin()->lang === 'ru');
foreach (['teacher', 'anna', 'boris'] as $username) {
    $user = $DB->get_record('user', [
        'username' => $username, 'mnethostid' => $CFG->mnet_localhost_id, 'deleted' => 0,
    ], 'id, lang');
    check_setting("Профиль $username существует, язык — ru", $user && $user->lang === 'ru');
}

$course = $DB->get_record('course', ['shortname' => 'COURSE1'], 'id, enablecompletion, lang');
check_setting('Отслеживание выполнения включено на сайте', !empty($CFG->enablecompletion));
check_setting('Отслеживание выполнения включено в COURSE1', $course && $course->enablecompletion);
check_setting('COURSE1 не навязывает другой язык', $course && in_array($course->lang, ['', 'ru'], true));

check_setting('SMTP-сервер Moodle — mailpit:1025', ($CFG->smtphosts ?? '') === 'mailpit:1025');
check_setting('Без логина и пароля SMTP', ($CFG->smtpuser ?? '') === '' && ($CFG->smtppass ?? '') === '');
check_setting('Шифрование SMTP в учебной сети выключено', ($CFG->smtpsecure ?? '') === '');
check_setting('Нет запрета и перенаправления писем', empty($CFG->noemailever) && empty($CFG->divertallemailsto));

// Обращаемся только к локальному сервису Compose, даже если настройки Moodle ошибочны.
$smtp = @stream_socket_client('tcp://mailpit:1025', $errno, $error, 5);
$greeting = false;
if ($smtp) {
    stream_set_timeout($smtp, 5);
    $greeting = fgets($smtp, 512);
    fclose($smtp);
}
check_setting('Из Moodle получено приветствие SMTP 220 от mailpit:1025',
    $greeting !== false && str_starts_with($greeting, '220 '));
echo "Ошибок: $failures. Контрольное письмо не отправлялось.\n";
exit($failures ? 1 : 0);
