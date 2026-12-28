<?php
// Day 3: creates fresh synthetic student profiles for independent experiments on COURSE1.
define('CLI_SCRIPT', true);
require('/var/www/html/config.php');
require_once($CFG->libdir . '/clilib.php');
require_once($CFG->libdir . '/enrollib.php');
require_once($CFG->dirroot . '/user/lib.php');

$USER = get_admin();
\core\session\manager::set_user($USER);
$CFG->noemailever = true;

$course = $DB->get_record('course', ['shortname' => 'COURSE1'], '*', MUST_EXIST);
$manual = enrol_get_plugin('manual');
$instance = $DB->get_record('enrol', ['courseid' => $course->id, 'enrol' => 'manual', 'status' => 0], '*', MUST_EXIST);
$studentrole = (int)$DB->get_field('role', 'id', ['shortname' => 'student'], MUST_EXIST);
$fh = fopen('/tmp/p5_users.csv', 'rb');
$header = fgetcsv($fh);
$firstrow = fgetcsv($fh);
fclose($fh);
$password = array_combine($header, $firstrow)['password'];
$profiles = [
    'test1' => ['Участник', 'Перемотка'],
    'test2' => ['Участник', 'Ноль'],
    'test3' => ['Участник', 'Пять'],
    'test4' => ['Участник', 'Черновик'],
];
foreach ($profiles as $username => [$firstname, $lastname]) {
    $existing = $DB->get_record('user', ['username' => $username, 'deleted' => 0]);
    if ($existing) {
        echo "$username exists id={$existing->id}\n";
        continue;
    }
    $user = (object)[
        'username' => $username,
        'password' => $password,
        'firstname' => $firstname,
        'lastname' => $lastname,
        'email' => $username . '@example.com',
        'auth' => 'manual',
        'confirmed' => 1,
        'mnethostid' => $CFG->mnet_localhost_id,
        'lang' => 'en',
        'timezone' => '99',
        'city' => '',
        'country' => '',
        'description' => '',
        'descriptionformat' => FORMAT_HTML,
    ];
    $id = (int)\core\user::create_user($user, true, false);
    $manual->enrol_user($instance, $id, $studentrole);
    echo "$username created id=$id enrolled student\n";
}
