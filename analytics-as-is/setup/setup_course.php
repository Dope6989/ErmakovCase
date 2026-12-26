<?php
// Creates the synthetic training course in this role's own Moodle copy.
// Credentials are read from the local training CSV and are not printed.

define('CLI_SCRIPT', true);
require('/var/www/html/config.php');
require_once($CFG->libdir . '/clilib.php');
require_once($CFG->libdir . '/enrollib.php');
require_once($CFG->libdir . '/questionlib.php');
require_once($CFG->libdir . '/resourcelib.php');
require_once($CFG->libdir . '/completionlib.php');
require_once($CFG->dirroot . '/course/lib.php');
require_once($CFG->dirroot . '/course/modlib.php');
require_once($CFG->dirroot . '/user/lib.php');
require_once($CFG->dirroot . '/mod/page/lib.php');
require_once($CFG->dirroot . '/mod/quiz/lib.php');
require_once($CFG->dirroot . '/mod/quiz/locallib.php');
require_once($CFG->dirroot . '/mod/assign/lib.php');
require_once($CFG->dirroot . '/question/format.php');
require_once($CFG->dirroot . '/question/format/xml/format.php');

use core_question\local\bank\question_bank_helper;

function p5_out(string $key, $value): void {
    echo 'P5 ' . $key . ': ' . (is_scalar($value) ? $value : json_encode($value, JSON_UNESCAPED_UNICODE)) . PHP_EOL;
}

function p5_user_id(string $username): ?int {
    global $DB;
    $id = $DB->get_field('user', 'id', ['username' => $username, 'deleted' => 0]);
    return $id ? (int)$id : null;
}

function p5_add_module(stdClass $course, array $data) {
    global $DB;
    $moduleinfo = (object)$data;
    $moduleinfo->module = $DB->get_field('modules', 'id', ['name' => $moduleinfo->modulename], MUST_EXIST);
    $moduleinfo->course = $course->id;
    $defaults = [
        'section' => 1,
        'visible' => 1,
        'visibleoncoursepage' => 1,
        'cmidnumber' => '',
        'groupmode' => 0,
        'groupingid' => 0,
        'availability' => null,
        'completion' => 0,
        'completionview' => 0,
        'completionexpected' => 0,
        'completionpassgrade' => 0,
        'conditiongradegroup' => [],
        'conditionfieldgroup' => [],
        'conditioncompletiongroup' => [],
    ];
    foreach ($defaults as $key => $value) {
        if (!isset($moduleinfo->$key)) {
            $moduleinfo->$key = $value;
        }
    }
    return add_moduleinfo($moduleinfo, $course);
}

try {
    $USER = get_admin();
    \core\session\manager::set_user($USER);

    // The stand must track activity and course completion.
    set_config('enablecompletion', 1);
    $CFG->enablecompletion = 1;
    // Suppress enrolment notification mail for this local synthetic setup only.
    $CFG->noemailever = true;

    $csvpath = '/tmp/p5_users.csv';
    $fh = fopen($csvpath, 'rb');
    if (!$fh) {
        throw new moodle_exception('generalexceptionmessage', '', '', 'Cannot open training CSV');
    }
    $header = fgetcsv($fh);
    $csvusers = [];
    while (($row = fgetcsv($fh)) !== false) {
        if (count($row) !== count($header)) {
            continue;
        }
        $csvusers[] = array_combine($header, $row);
    }
    fclose($fh);
    if (count($csvusers) !== 3) {
        throw new moodle_exception('generalexceptionmessage', '', '', 'Expected three training users');
    }
    $trainingpassword = $csvusers[0]['password'];

    // Add the proposed third synthetic student. It is distinct from teacher, anna and boris.
    $csvusers[] = [
        'username' => 'p5_student_03',
        'password' => $trainingpassword,
        'firstname' => 'Участник',
        'lastname' => 'Пятый',
        'email' => 'p5_student_03@example.com',
        'course1' => 'COURSE1',
    ];

    $userids = [];
    foreach ($csvusers as $u) {
        $id = p5_user_id($u['username']);
        if (!$id) {
            $newuser = (object)[
                'username' => $u['username'],
                'password' => $u['password'],
                'firstname' => $u['firstname'],
                'lastname' => $u['lastname'],
                'email' => $u['email'],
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
            $id = (int)\core\user::create_user($newuser, true, false);
            p5_out('user_created', $u['username'] . ' => ' . $id);
        } else {
            p5_out('user_exists', $u['username'] . ' => ' . $id);
        }
        $userids[$u['username']] = $id;
    }

    // One course only; rerunning updates nothing silently.
    $existing = $DB->get_record('course', ['shortname' => 'COURSE1']);
    if ($existing) {
        if (in_array('--reset', $argv ?? [], true)) {
            p5_out('resetting_existing_course', $existing->id);
            delete_course($existing->id, false);
        } else {
            throw new moodle_exception('generalexceptionmessage', '', '',
                'COURSE1 already exists; use --reset to rebuild it. Existing id=' . $existing->id);
        }
    }
    $category = $DB->get_record('course_categories', ['id' => 1], '*', MUST_EXIST);
    $coursedata = (object)[
        'fullname' => 'Учебный курс COURSE1',
        'shortname' => 'COURSE1',
        'idnumber' => '',
        'summary' => '<p>Учебный курс для проверки прогресса: лекция, тест и домашняя работа.</p>',
        'summaryformat' => FORMAT_HTML,
        'format' => 'topics',
        'numsections' => 1,
        'category' => $category->id,
        'visible' => 1,
        'hiddensections' => 0,
        'coursedisplay' => 0,
        'enablecompletion' => 1,
        'showcompletionconditions' => 1,
        'showgrades' => 1,
        'maxbytes' => 0,
        'language' => '',
        'startdate' => time(),
        'enddate' => 0,
        'relativedatesmode' => 0,
    ];
    $course = create_course($coursedata);
    $course = $DB->get_record('course', ['id' => $course->id], '*', MUST_EXIST);
    p5_out('course_created', $course->id . ' shortname=' . $course->shortname);
    course_create_sections_if_missing($course, [0, 1]);
    $course = $DB->get_record('course', ['id' => $course->id], '*', MUST_EXIST);

    // Manual enrolment instance and roles.
    $manual = enrol_get_plugin('manual');
    $instance = $DB->get_record('enrol', ['courseid' => $course->id, 'enrol' => 'manual', 'status' => 0]);
    if (!$instance) {
        $manual->add_default_instance($course);
        $instance = $DB->get_record('enrol', ['courseid' => $course->id, 'enrol' => 'manual', 'status' => 0], '*', MUST_EXIST);
    }
    $roleids = [
        'editingteacher' => (int)$DB->get_field('role', 'id', ['shortname' => 'editingteacher'], MUST_EXIST),
        'student' => (int)$DB->get_field('role', 'id', ['shortname' => 'student'], MUST_EXIST),
    ];
    $roles = ['teacher' => 'editingteacher', 'anna' => 'student', 'boris' => 'student', 'p5_student_03' => 'student'];
    foreach ($roles as $username => $roleshort) {
        $manual->enrol_user($instance, $userids[$username], $roleids[$roleshort]);
        p5_out('enrolled', $username . ' as ' . $roleshort);
    }

    // 1. Page with a local MP4 in its content file area.
    $pagehtml = '<p>Лекция курса. Запустите видео в плеере.</p>'
        . '<video controls="controls" width="640" height="360" preload="metadata">'
        . '<source src="@@PLUGINFILE@@/lecture.mp4" type="video/mp4" />'
        . 'Ваш браузер не поддерживает встроенное видео.</video>';
    $pagemodule = p5_add_module($course, [
        'modulename' => 'page',
        'name' => 'Лекция (видео)',
        'intro' => '',
        'introformat' => FORMAT_HTML,
        'content' => $pagehtml,
        'contentformat' => FORMAT_HTML,
        'display' => RESOURCELIB_DISPLAY_AUTO,
        'printintro' => 0,
        'printlastmodified' => 0,
        'revision' => 1,
        'completion' => COMPLETION_TRACKING_AUTOMATIC,
        'completionview' => COMPLETION_VIEW_REQUIRED,
        'completionexpected' => 0,
    ]);
    $pagecontext = context_module::instance($pagemodule->coursemodule);
    $fs = get_file_storage();
    $fs->create_file_from_pathname([
        'contextid' => $pagecontext->id,
        'component' => 'mod_page',
        'filearea' => 'content',
        'itemid' => 0,
        'filepath' => '/',
        'filename' => 'lecture.mp4',
        'mimetype' => 'video/mp4',
        'userid' => $USER->id,
    ], '/tmp/p5_lecture.mp4');
    $stored = $fs->get_file($pagecontext->id, 'mod_page', 'content', 0, '/', 'lecture.mp4');
    if (!$stored || (int)$stored->get_filesize() !== (int)filesize('/tmp/p5_lecture.mp4')) {
        throw new moodle_exception('generalexceptionmessage', '', '', 'Video file was not stored completely');
    }
    p5_out('page_created', 'cmid=' . $pagemodule->coursemodule . ' instance=' . $pagemodule->instance . ' filebytes=' . $stored->get_filesize());

    // 2. Question bank and five multiple-choice questions.
    $qbank = question_bank_helper::get_default_open_instance_system_type($course, true);
    if (!$qbank) {
        throw new moodle_exception('generalexceptionmessage', '', '', 'Could not create default question bank');
    }
    // The question bank is a service activity, not a graded student activity.
    set_coursemodule_visible($qbank->id, 0);
    $qbankcontext = context_module::instance($qbank->id);
    $top = question_get_top_category($qbankcontext->id, true);
    $manager = new \core_question\category_manager();
    $categoryrecord = (object)[
        'name' => 'Банк вопросов P5',
        'contextid' => $qbankcontext->id,
        'info' => 'Пять вопросов теста по лекции.',
        'infoformat' => FORMAT_HTML,
        'stamp' => make_unique_id_code(),
        'parent' => $top->id,
        'sortorder' => $manager->get_max_sortorder($top->id) + 1,
        'idnumber' => null,
    ];
    $categoryrecord->id = $DB->insert_record('question_categories', $categoryrecord);
    p5_out('question_category', $categoryrecord->id . ' context=' . $qbankcontext->id);

    $qformat = new qformat_xml();
    $qformat->setCategory($categoryrecord);
    $qformat->setFilename('/tmp/p5_questions.xml');
    $qformat->setRealfilename('p5_questions.xml');
    $qformat->setMatchgrades('error');
    $qformat->setCatfromfile(false);
    $qformat->setContextfromfile(false);
    $qformat->setCattofile(false);
    $qformat->setContexttofile(false);
    $qformat->setStoponerror(true);
    $qformat->set_display_progress(false);
    $imported = $qformat->importprocess();
    if (!$imported || count($qformat->questionids) !== 5) {
        throw new moodle_exception('generalexceptionmessage', '', '',
            'Question import failed; imported=' . count($qformat->questionids));
    }
    p5_out('questions_imported', implode(',', $qformat->questionids));

    // 3. Quiz containing all five questions. Completion means any grade, including zero.
    $quizdata = [
        'modulename' => 'quiz',
        'name' => 'Тест по лекции',
        'intro' => '<p>Проверочный тест из пяти вопросов.</p>',
        'introformat' => FORMAT_HTML,
        'timeopen' => 0,
        'timeclose' => 0,
        'timelimit' => 0,
        'overduehandling' => 'autosubmit',
        'graceperiod' => 0,
        'preferredbehaviour' => 'deferredfeedback',
        'canredoquestions' => 0,
        'attempts' => 0,
        'attemptonlast' => 0,
        'grademethod' => 1,
        'decimalpoints' => 2,
        'questiondecimalpoints' => -1,
        'questionsperpage' => 5,
        'navmethod' => 'free',
        'shuffleanswers' => 1,
        'sumgrades' => 0,
        'grade' => 5,
        'timecreated' => time(),
        'timemodified' => time(),
        'quizpassword' => '',
        'subnet' => '',
        'browsersecurity' => '-',
        'delay1' => 0,
        'delay2' => 0,
        'showuserpicture' => 0,
        'showblocks' => 0,
        'allowofflineattempts' => 0,
        'completion' => COMPLETION_TRACKING_AUTOMATIC,
        'completionview' => COMPLETION_VIEW_NOT_REQUIRED,
        'completionusegrade' => 1,
        'completionpassgrade' => 0,
        'completionattemptsexhausted' => 0,
        'completionminattempts' => 0,
        'completionexpected' => 0,
        'completionunlocked' => 1,
    ];
    foreach (['attempt', 'correctness', 'maxmarks', 'marks', 'specificfeedback', 'generalfeedback',
            'rightanswer', 'overallfeedback'] as $field) {
        foreach (['during', 'immediately', 'open', 'closed'] as $when) {
            $quizdata[$field . $when] = ($field === 'overallfeedback' && $when === 'during') ? 0 : 1;
        }
    }
    $quizmodule = p5_add_module($course, $quizdata);
    $quiz = $DB->get_record('quiz', ['id' => $quizmodule->instance], '*', MUST_EXIST);
    $quiz->cmid = $quizmodule->coursemodule;
    foreach ($qformat->questionids as $questionid) {
        quiz_add_quiz_question((int)$questionid, $quiz, 0, 1.0);
    }
    \mod_quiz\quiz_settings::create($quiz->id)->get_grade_calculator()->recompute_quiz_sumgrades();
    $quiz = $DB->get_record('quiz', ['id' => $quizmodule->instance], '*', MUST_EXIST);
    p5_out('quiz_created', 'cmid=' . $quizmodule->coursemodule . ' instance=' . $quiz->id
        . ' sumgrades=' . $quiz->sumgrades . ' grade=' . $quiz->grade);

    // 4. Assignment with file submission and draft/submit workflow.
    $assigndata = [
        'modulename' => 'assign',
        'name' => 'Домашняя работа',
        'intro' => '<p>Прикрепите файл с решением и подтвердите отправку.</p>',
        'introformat' => FORMAT_HTML,
        'alwaysshowdescription' => 1,
        'submissiondrafts' => 1,
        'requiresubmissionstatement' => 0,
        'sendnotifications' => 0,
        'sendlatenotifications' => 0,
        'sendstudentnotifications' => 0,
        'duedate' => 0,
        'allowsubmissionsfromdate' => 0,
        'grade' => 5,
        'cutoffdate' => 0,
        'gradingduedate' => 0,
        'teamsubmission' => 0,
        'requireallteammemberssubmit' => 0,
        'teamsubmissiongroupingid' => 0,
        'blindmarking' => 0,
        'hidegrader' => 0,
        'attemptreopenmethod' => 'untilpass',
        'maxattempts' => 1,
        'markingworkflow' => 0,
        'markingallocation' => 0,
        'markercount' => 1,
        'optionalmarkercount' => 0,
        'markinganonymous' => 0,
        'activityformat' => 0,
        'timelimit' => 0,
        'submissionattachments' => 0,
        'preventsubmissionnotingroup' => 0,
        'completion' => COMPLETION_TRACKING_AUTOMATIC,
        'completionview' => COMPLETION_VIEW_NOT_REQUIRED,
        'completionsubmit' => 1,
        'completionexpected' => 0,
        'assignsubmission_file_enabled' => 1,
        'assignsubmission_file_maxfiles' => 1,
        'assignsubmission_file_maxsizebytes' => 0,
        'assignsubmission_file_filetypes' => '',
        'assignsubmission_onlinetext_enabled' => 0,
        'assignfeedback_comments_enabled' => 0,
        'assignfeedback_file_enabled' => 0,
        'assignfeedback_offline_enabled' => 0,
        'assignfeedback_editpdf_enabled' => 0,
    ];
    $assignmodule = p5_add_module($course, $assigndata);
    $assign = $DB->get_record('assign', ['id' => $assignmodule->instance], '*', MUST_EXIST);
    p5_out('assign_created', 'cmid=' . $assignmodule->coursemodule . ' instance=' . $assign->id
        . ' completionsubmit=' . $assign->completionsubmit . ' nosubmissions=' . $assign->nosubmissions);

    rebuild_course_cache($course->id, true);
    p5_out('DONE', 'courseid=' . $course->id);
} catch (Throwable $e) {
    fwrite(STDERR, 'P5 ERROR: ' . get_class($e) . ': ' . $e->getMessage() . PHP_EOL);
    fwrite(STDERR, $e->getTraceAsString() . PHP_EOL);
    exit(1);
}
