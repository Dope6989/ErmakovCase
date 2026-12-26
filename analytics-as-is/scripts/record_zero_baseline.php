<?php
// Records the actual baseline for the three student profiles from Moodle's APIs and DB.
define('CLI_SCRIPT', true);
require('/var/www/html/config.php');
require_once($CFG->libdir . '/completionlib.php');
require_once($CFG->libdir . '/clilib.php');

$course = get_course(3);
$completion = new completion_info($course);
$result = [
    'observed_at_utc' => gmdate('c'),
    'moodle_release' => $CFG->release,
    'moodle_version' => $CFG->version,
    'course' => [
        'id' => (int)$course->id,
        'shortname' => $course->shortname,
        'fullname' => $course->fullname,
        'enablecompletion' => (int)$course->enablecompletion,
        'showcompletionconditions' => (int)$course->showcompletionconditions,
    ],
    'tracked_activities' => [],
    'profiles' => [],
];
foreach ($completion->get_activities() as $cm) {
    if (!$cm->completion) {
        continue;
    }
    $result['tracked_activities'][] = [
        'cmid' => (int)$cm->id,
        'modname' => $cm->modname,
        'name' => $cm->name,
        'completion_tracking' => (int)$cm->completion,
        'completion_view' => (int)$cm->completionview,
        'completion_grade_item_number' => $cm->completiongradeitemnumber,
        'completion_pass_grade' => (int)$cm->completionpassgrade,
    ];
}

foreach (['anna', 'boris', 'p5_student_03'] as $username) {
    $user = $DB->get_record('user', ['username' => $username, 'deleted' => 0], '*', MUST_EXIST);
    $pct = \core_completion\progress::get_course_progress_percentage($course, $user->id);
    $activities = $completion->get_activities();
    $states = [];
    foreach ($activities as $cm) {
        $data = $completion->get_data($cm, false, $user->id);
        $states[] = [
            'cmid' => (int)$cm->id,
            'modname' => $cm->modname,
            'name' => $cm->name,
            'completion_state' => (int)$data->completionstate,
            'timemodified' => $data->timemodified ? (int)$data->timemodified : null,
        ];
    }
    $completed = $completion->count_modules_completed($user->id, array_keys($activities));
    $quiz = $DB->get_record('quiz', ['course' => $course->id, 'id' => 1], '*', MUST_EXIST);
    $assign = $DB->get_record('assign', ['course' => $course->id, 'id' => 1], '*', MUST_EXIST);
    $quizattempts = $DB->count_records('quiz_attempts', ['quiz' => $quiz->id, 'userid' => $user->id]);
    $quizgrade = $DB->get_record('quiz_grades', ['quiz' => $quiz->id, 'userid' => $user->id]);
    $submissions = $DB->count_records('assign_submission', ['assignment' => $assign->id, 'userid' => $user->id]);
    $result['profiles'][] = [
        'username' => $username,
        'userid' => (int)$user->id,
        'role_in_course' => 'student',
        'player_opened' => false,
        'player_started' => false,
        'player_time_s' => 0,
        'video_fraction_pct' => 0.0,
        'page_completion' => (int)($DB->get_record('course_modules_completion', ['coursemoduleid' => 4, 'userid' => $user->id], 'completionstate')?->completionstate ?? 0),
        'tracked_items_total' => count($activities),
        'tracked_items_completed' => (int)$completed,
        'course_progress_pct' => round(((int)$completed / max(1, count($activities))) * 100, 2),
        'quiz_attempts' => (int)$quizattempts,
        'quiz_grade' => $quizgrade ? (float)$quizgrade->grade : null,
        'assignment_file_submitted' => (bool)$submissions,
        'activity_states' => $states,
    ];
}
echo json_encode($result, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . PHP_EOL;
