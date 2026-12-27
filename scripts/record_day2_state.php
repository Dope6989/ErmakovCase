<?php
// Снимок COURSE1 для опытов E1 и E2. Скрипт не открывает элементы за студентов.
define('CLI_SCRIPT', true);
require '/var/www/html/config.php';
require_once $CFG->libdir . '/completionlib.php';
\core\session\manager::set_user(get_admin());

$course = $DB->get_record('course', ['shortname' => 'COURSE1'], '*', MUST_EXIST);
$context = context_course::instance($course->id);
$completion = new completion_info($course);
$activities = $completion->get_activities();
$instances = [];
foreach ($activities as $cm) {
    $instances[$cm->modname] = $cm->instance;
}
if (count($activities) !== 3 || !isset($instances['page'], $instances['quiz'], $instances['assign'])) {
    throw new RuntimeException('Для сравнения нужны одна страница, один тест и одно задание.');
}
$result = [
    'observed_at_utc' => gmdate('c'),
    'moodle_release' => $CFG->release,
    'course' => ['id' => (int)$course->id, 'shortname' => $course->shortname],
    'tracked_items_total' => count($activities),
    'profiles' => [],
];
foreach (['anna', 'boris', 'p5_student_03'] as $username) {
    $user = $DB->get_record('user', ['username' => $username, 'deleted' => 0,
        'mnethostid' => $CFG->mnet_localhost_id]);
    if (!$user || !is_enrolled($context, $user, '', true)) {
        continue;
    }
    $states = [];
    $completed = 0;
    foreach ($activities as $cm) {
        $data = $completion->get_data($cm, false, $user->id);
        $state = (int)$data->completionstate;
        if (in_array($state, [COMPLETION_COMPLETE, COMPLETION_COMPLETE_PASS, COMPLETION_COMPLETE_FAIL], true)) {
            $completed++;
        }
        $states[] = [
            'cmid' => (int)$cm->id,
            'modname' => $cm->modname,
            'name' => $cm->name,
            'completion_state' => $state,
            'timemodified_utc' => $data->timemodified ? gmdate('c', $data->timemodified) : null,
        ];
    }
    $quiz = ['quiz' => $instances['quiz'], 'userid' => $user->id];
    $grade = $DB->get_field('quiz_grades', 'grade', $quiz);
    $result['profiles'][] = [
        'username' => $username,
        'userid' => (int)$user->id,
        'tracked_items_completed' => $completed,
        'tracked_items_total' => count($activities),
        'computed_course_progress_pct' => round(100 * $completed / count($activities), 4),
        'activity_states' => $states,
        'quiz_attempts' => $DB->count_records('quiz_attempts', $quiz),
        'quiz_grade' => $grade === false ? null : (float)$grade,
        'assignment_submissions' => $DB->count_records('assign_submission', [
            'assignment' => $instances['assign'], 'userid' => $user->id, 'latest' => 1, 'status' => 'submitted',
        ]),
    ];
}
echo json_encode($result, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR) . PHP_EOL;
