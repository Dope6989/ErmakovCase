<?php
// Day 3: records actual Moodle states for the independent probe profiles.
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
foreach (['test1', 'test2', 'test3', 'test4'] as $username) {
    $user = $DB->get_record('user', ['username' => $username, 'deleted' => 0], '*', MUST_EXIST);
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
    $attempts = [];
    foreach ($DB->get_records('quiz_attempts', ['quiz' => 1, 'userid' => $user->id], 'id') as $a) {
        $attempts[] = [
            'id' => (int)$a->id,
            'attempt' => (int)$a->attempt,
            'state' => $a->state,
            'sumgrades' => $a->sumgrades === null ? null : (float)$a->sumgrades,
            'timefinish' => $a->timefinish ? gmdate('c', $a->timefinish) : null,
        ];
    }
    $grade = $DB->get_record('quiz_grades', ['quiz' => 1, 'userid' => $user->id]);
    $subs = [];
    foreach ($DB->get_records('assign_submission', ['assignment' => 1, 'userid' => $user->id], 'id') as $s) {
        $files = $DB->get_records('assignsubmission_file', ['assignment' => 1, 'submission' => $s->id]);
        $subs[] = [
            'id' => (int)$s->id,
            'attemptnumber' => (int)$s->attemptnumber,
            'status' => $s->status,
            'timemodified' => $s->timemodified ? gmdate('c', $s->timemodified) : null,
            'file_count' => count($files),
            'files' => array_map(fn($f) => ['numfiles' => (int)$f->numfiles, 'data1' => $f->data1 ?? null], array_values($files)),
        ];
    }
    $result['profiles'][] = [
        'username' => $username,
        'userid' => (int)$user->id,
        'tracked_items_completed' => $completed,
        'tracked_items_total' => count($activities),
        'computed_course_progress_pct' => round(($completed / count($activities)) * 100, 4),
        'activity_states' => $states,
        'quiz_attempts' => $attempts,
        'quiz_grade' => $grade ? (float)$grade->grade : null,
        'assignment_submissions' => $subs,
    ];
}
echo json_encode($result, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . PHP_EOL;
