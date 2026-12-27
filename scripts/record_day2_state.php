<?php
// Day 2: records Moodle's actual completion state after anna opened without playing
// and p5_student_03 watched the full video. boris is included only to document the
// interrupted technical attempt, not as a planned comparison result.
define('CLI_SCRIPT', true);
require('/var/www/html/config.php');
require_once($CFG->libdir . '/clilib.php');
require_once($CFG->libdir . '/completionlib.php');

$course = get_course(3);
$completion = new completion_info($course);
$activities = $completion->get_activities();
$result = [
    'observed_at_utc' => gmdate('c'),
    'moodle_release' => $CFG->release,
    'course' => ['id' => (int)$course->id, 'shortname' => $course->shortname],
    'tracked_items_total' => count($activities),
    'profiles' => [],
];
foreach (['anna', 'p5_student_03', 'boris'] as $username) {
    $user = $DB->get_record('user', ['username' => $username, 'deleted' => 0], '*', MUST_EXIST);
    $states = [];
    $completed = 0;
    foreach ($activities as $cm) {
        $data = $completion->get_data($cm, false, $user->id);
        $state = (int)$data->completionstate;
        if ($state == COMPLETION_COMPLETE || $state == COMPLETION_COMPLETE_PASS || $state == COMPLETION_COMPLETE_FAIL) {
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
    $result['profiles'][] = [
        'username' => $username,
        'userid' => (int)$user->id,
        'tracked_items_completed' => $completed,
        'tracked_items_total' => count($activities),
        'computed_course_progress_pct' => round(($completed / count($activities)) * 100, 4),
        'activity_states' => $states,
        'quiz_attempts' => (int)$DB->count_records('quiz_attempts', ['quiz' => 1, 'userid' => $user->id]),
        'quiz_grade' => ($g = $DB->get_record('quiz_grades', ['quiz' => 1, 'userid' => $user->id])) ? (float)$g->grade : null,
        'assignment_submissions' => (int)$DB->count_records('assign_submission', ['assignment' => 1, 'userid' => $user->id]),
    ];
}
echo json_encode($result, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . PHP_EOL;
