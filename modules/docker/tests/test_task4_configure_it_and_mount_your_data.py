"""Configure it and mount your data"""

from _checks import (
    CLASS_C, ENV_VARS, SAMPLE, TASK4, check_basics, check_crash, check_dockerignore_data,
    check_mounted_run, check_scores_file_setting, check_uv_install, csv_text, expect_output, image,
    report_lines, run, run_reportcard, shown,
)

from course.testing import expect, fail


def test_main_reads_scores_file(tmp_path):
    """main() reads SCORES_FILE when no file is named"""
    csv = tmp_path / "class-c.csv"
    csv.write_text(csv_text(CLASS_C), encoding="utf-8")
    expected = report_lines(CLASS_C)

    how = f"SCORES_FILE={csv.name} python -m reportcard"
    ran = run_reportcard([], scores_file=str(csv))
    check_crash(ran, how)
    if ran.lines[:1] and ran.lines[0].startswith("usage:"):
        fail(f"{how} printed the usage line: main() doesn't read SCORES_FILE yet. In "
             "work/docker/reportcard/__main__.py, add the lines from Task 4, step 1, right after "
             "argv = sys.argv[1:].", see=TASK4)
    expect(ran.lines == expected,
           f"{how} should print the report for that file:\n" + "\n".join("    " + line for line in expected)
           + f"\nbut printed:\n{shown(ran.text)}", see=TASK4)

    how = "python -m reportcard, with no file named and no SCORES_FILE set,"
    ran = run_reportcard([])
    check_crash(ran, how)
    if "can't find None" in ran.out:
        fail(f"{how} printed {ran.out.strip()!r}: it used None as a file name. Only use SCORES_FILE "
             "when it's set: if scores_file: argv = [scores_file]", see=ENV_VARS)
    if ran.lines == SAMPLE:
        fail(f"{how} printed the sample report. With no file named and no SCORES_FILE, it should "
             "still print the usage line and return 1: the image's default comes from ENV in the "
             "Dockerfile, not from a default in Python. Use os.environ.get(\"SCORES_FILE\"), with "
             "no second value.", see=TASK4)
    expect(ran.lines[:1] == ["usage: python -m reportcard <scores.csv>"] and ran.code == 1,
           f"{how} should print 'usage: python -m reportcard <scores.csv>' and exit with 1, as "
           f"before, but printed:\n{shown(ran.text)}\nand exited with {ran.code}.", see=TASK4)

    how = f"SCORES_FILE=nope.csv python -m reportcard {csv.name}"
    ran = run_reportcard([str(csv)], scores_file="nope.csv")
    check_crash(ran, how)
    if "can't find nope.csv" in ran.out:
        fail(f"{how} used SCORES_FILE, but a file named on the command line should win. Only read "
             "SCORES_FILE when no file is named: put your lines inside if not argv:", see=TASK4)
    expect(ran.lines == expected,
           f"{how} should print the report for {csv.name}, but printed:\n{shown(ran.text)}", see=TASK4)


def test_dockerfile_sets_a_default():
    """the Dockerfile sets SCORES_FILE, and .dockerignore leaves out data"""
    steps = check_basics(task="Task 4", see=TASK4)
    check_uv_install(steps)
    check_scores_file_setting(steps)
    check_dockerignore_data()


def test_image_reads_a_mounted_folder():
    """the image reads a CSV from a mounted folder, chosen with -e SCORES_FILE"""
    steps = check_basics(task="Task 4", see=TASK4)
    check_uv_install(steps)
    check_scores_file_setting(steps)
    tag = image("Dockerfile", task=4)
    expect_output(run(tag), "When I ran your image with docker run --rm <your image>, with no -e,", SAMPLE, task=4)
    check_mounted_run(tag)
