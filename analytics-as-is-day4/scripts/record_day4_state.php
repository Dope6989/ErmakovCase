<?php
// Day 4: actual Moodle states for comparing the teacher activity report with student progress.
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
foreach (['anna', 'test1', 'test2', 'test3', 'test4'] as $username) {
    $user = $DB->get_record('user', ['username' => $username, 'deleted' => 0], '*', MUST_EXIST);
    $states = [];
    $completed = 0;
    foreach ($activities as $cm) {
        $data = $completion->get_data($cm, false, $user->id);
        $state = (int)$data->completionstate;
        if (in_array($state, [COMPLETION_COMPLETE, COMPLETION_COMPLETE_PASS, COMPLETION_COMPLETE_FAIL], true)) {
            $completed++;
        }
        $states[] = ['cmid' => (int)$cm->id, 'modname' => $cm->modname, 'name' => $cm->name, 'completion_state' => $state, 'timemodified_utc' => $data->timemodified ? gmdate('c', $data->timemodified) : null];
    }
    $attempts = [];
    foreach ($DB->get_records('quiz_attempts', ['quiz' => 1, 'userid' => $user->id], 'id') as $a) {
        $attempts[] = ['id' => (int)$a->id, 'state' => $a->state, 'sumgrades' => $a->sumgrades === null ? null : (float)$a->sumgrades];
    }
    $grade = $DB->get_record('quiz_grades', ['quiz' => 1, 'userid' => $user->id]);
    $submissions = [];
    foreach ($DB->get_records('assign_submission', ['assignment' => 1, 'userid' => $user->id], 'id') as $s) {
        $files = $DB->get_records_sql("SELECT f.id, f.filepath, f.filename, f.filesize, f.mimetype FROM {files} f WHERE f.contextid = ? AND f.component = 'assignsubmission_file' AND f.filearea = 'submission_files' AND f.itemid = ? AND f.filename <> '.' ORDER BY f.id", [context_module::instance(7)->id, $s->id]);
        $submissions[] = ['id' => (int)$s->id, 'status' => $s->status, 'attemptnumber' => (int)$s->attemptnumber, 'files' => array_values(array_map(fn($f) => ['filename' => $f->filename, 'filesize' => (int)$f->filesize, 'mimetype' => $f->mimetype], $files))];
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
        'assignment_submissions' => $submissions,
    ];
}
echo json_encode($result, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . PHP_EOL;
