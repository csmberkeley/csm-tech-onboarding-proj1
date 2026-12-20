"""
CSM Web onboarding autograder.

Usage (from the repo root):
    python3 grader              # grade everything
    python3 grader -q 3         # grade only Problem 3
    python3 grader -q 4 -q 5    # grade Problems 4 and 5
    python3 grader -v           # show the output of every failing test
    python3 grader --list       # list all problems
    python3 grader --local      # run backend tests in your local venv instead of Docker

Only uses the Python standard library, so it runs with any python3 >= 3.8.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

from .problems import PROBLEMS, PROBLEMS_BY_ID

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "csm_web"
PLUGIN_DIR = Path(__file__).resolve().parent
MARKER = "@@GRADER@@"

# path of the repo inside the django docker container (see docker-compose.yml)
DOCKER_ROOT = "/opt/csm_web"

LINE = "-" * 69
DLINE = "=" * 69


# ---------------------------------------------------------------------------
# Pretty printing
# ---------------------------------------------------------------------------

USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def color(text, code):
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


def green(text):
    return color(text, "32")


def red(text):
    return color(text, "31")


def yellow(text):
    return color(text, "33")


def bold(text):
    return color(text, "1")


def dim(text):
    return color(text, "2")


def indent(text, prefix="        "):
    return textwrap.indent(text.rstrip(), prefix)


def truncate(text, max_lines, keep="tail"):
    """Shorten text to max_lines, keeping its start ("head") or its end ("tail")."""
    lines = text.rstrip().splitlines()
    if len(lines) <= max_lines:
        return "\n".join(lines)
    hidden = len(lines) - max_lines
    if keep == "head":
        return (
            "\n".join(lines[:max_lines]) + f"\n... ({hidden} more lines hidden; use -v)"
        )
    return f"... ({hidden} earlier lines hidden; use -v)\n" + "\n".join(
        lines[-max_lines:]
    )


# ---------------------------------------------------------------------------
# Result bookkeeping
# ---------------------------------------------------------------------------


class Result:
    """Outcome of a single test or check."""

    def __init__(self, name, passed, details="", skipped=False):
        self.name = name
        self.passed = passed
        self.details = details
        self.skipped = skipped


def run(cmd, cwd=ROOT, timeout=None, env=None):
    """Run a command, returning (returncode, combined output). Never raises."""
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
            env=env,
            check=False,
        )
        return proc.returncode, proc.stdout
    except FileNotFoundError:
        return 127, f"command not found: {cmd[0]}"
    except subprocess.TimeoutExpired as err:
        out = (
            err.stdout.decode() if isinstance(err.stdout, bytes) else (err.stdout or "")
        )
        return 124, out + f"\n(timed out after {timeout}s)"


# ---------------------------------------------------------------------------
# Git checks
# ---------------------------------------------------------------------------


def git(*args):
    code, out = run(["git", *args], timeout=30)
    return code, out.strip()


def default_branch():
    for candidate in ("origin/main", "main", "origin/master", "master"):
        code, _ = git("rev-parse", "--verify", "--quiet", candidate)
        if code == 0:
            return candidate
    return None


def check_git_identity():
    _, name = git("config", "user.name")
    _, email = git("config", "user.email")
    if name and email:
        return Result(f"git identity is set ({name} <{email}>)", True)
    return Result(
        "git identity is set",
        False,
        'Run:\n  git config --global user.name "Your Name"\n'
        '  git config --global user.email "you@berkeley.edu"',
    )


def check_on_onboarding_branch():
    _, branch = git("rev-parse", "--abbrev-ref", "HEAD")
    if re.fullmatch(r"onboarding/[A-Za-z0-9._-]+", branch or ""):
        return Result(f"working on branch '{branch}'", True)
    return Result(
        "working on an onboarding/<your-name> branch",
        False,
        f"You are on '{branch}'. Never work directly on main!\n"
        "Create your branch with:\n  git switch -c onboarding/<your-name>",
    )


def check_enough_commits(minimum=3):
    base = default_branch()
    if base is None:
        return Result(
            "has commits", False, "Could not find a main branch to compare against."
        )
    _, count = git("rev-list", "--count", f"{base}..HEAD")
    count = int(count or 0)
    if count >= minimum:
        return Result(f"{count} commits on your branch (need {minimum}+)", True)
    return Result(
        f"at least {minimum} commits on your branch",
        False,
        f"Found {count} commit(s) since {base}. Commit after each phase:\n"
        '  git add -p\n  git commit -m "Implement Problem N: ..."',
    )


def check_clean_working_tree():
    _, status = git("status", "--porcelain", "--untracked-files=no")
    if not status:
        return Result("no uncommitted changes to tracked files", True)
    return Result(
        "no uncommitted changes to tracked files",
        False,
        "You have uncommitted changes:\n" + status + "\nCommit (or stash) them first.",
    )


def check_pushed_to_remote():
    code, upstream = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if code != 0:
        return Result(
            "branch is pushed to GitHub",
            False,
            "Your branch has no upstream. Push it with:\n  git push -u origin HEAD",
        )
    _, ahead = git("rev-list", "--count", "@{u}..HEAD")
    if int(ahead or 0) > 0:
        return Result(
            "branch is pushed to GitHub",
            False,
            f"You have {ahead} commit(s) not pushed to {upstream}. Run:\n  git push",
        )
    return Result(f"branch is pushed ({upstream})", True)


def check_pull_request_open():
    if shutil.which("gh") is None:
        return Result(
            "pull request is open",
            True,
            "Install the GitHub CLI (`gh`) to have this checked automatically.\n"
            "Otherwise, make sure you opened a PR on GitHub!",
            skipped=True,
        )
    code, out = run(["gh", "pr", "view", "--json", "url,state"], timeout=30)
    if code == 0:
        try:
            info = json.loads(out)
            return Result(
                f"pull request is {info['state'].lower()}: {info['url']}", True
            )
        except (ValueError, KeyError):
            pass
    return Result(
        "pull request is open",
        False,
        "No pull request found for this branch. Open one with:\n  gh pr create --fill\n"
        "(or on github.com). See the spec for what to put in the description.",
    )


GIT_CHECKS = {
    "git_identity": check_git_identity,
    "on_onboarding_branch": check_on_onboarding_branch,
    "enough_commits": check_enough_commits,
    "clean_working_tree": check_clean_working_tree,
    "pushed_to_remote": check_pushed_to_remote,
    "pull_request_open": check_pull_request_open,
}


def grade_git(problem):
    return [GIT_CHECKS[name]() for name in problem["checks"]]


# ---------------------------------------------------------------------------
# Backend (pytest) tests
# ---------------------------------------------------------------------------


def docker_django_running():
    if shutil.which("docker") is None:
        return False
    code, out = run(
        ["docker", "compose", "ps", "--status", "running", "--services"], timeout=20
    )
    return code == 0 and "django" in out.split()


def local_django_available():
    code, _ = run([sys.executable, "-c", "import django, pytest_django"], timeout=60)
    return code == 0


def load_dotenv():
    """Read KEY=VALUE pairs from .env (as written by setup.sh)."""
    env = {}
    path = ROOT / ".env"
    if not path.exists():
        return env
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if "$(" in value:  # shell substitutions (AWS creds) -- not needed for tests
            continue
        env[key.strip()] = value.strip().strip("'\"")
    return env


def pytest_args(targets, timeout):
    return [
        "-m",
        "pytest",
        "-p",
        "grader_plugin",
        "-p",
        "no:warnings",
        "-q",
        "--tb=short",
        "-o",
        "console_output_style=classic",
        f"--grader-timeout={timeout}",
        *targets,
    ]


def run_backend(targets, mode, timeout):
    """Run pytest on `targets`; returns (dict nodeid -> Result, raw output, error message)."""
    if mode == "docker":
        cmd = [
            "docker",
            "compose",
            "exec",
            "-T",
            "-w",
            f"{DOCKER_ROOT}/csm_web",
            "-e",
            f"PYTHONPATH={DOCKER_ROOT}/onboarding/autograder",
            "django",
            "python3",
            *pytest_args(targets, timeout),
        ]
        code, out = run(cmd, timeout=1800)
    else:
        env = {
            **os.environ,
            **{k: v for k, v in load_dotenv().items() if k not in os.environ},
        }
        env.setdefault("DJANGO_ENV", "dev")
        env.setdefault("SECRET_KEY", "onboarding-autograder")
        env["PYTHONPATH"] = os.pathsep.join(
            filter(None, [str(PLUGIN_DIR), env.get("PYTHONPATH", "")])
        )
        cmd = [sys.executable, *pytest_args(targets, timeout)]
        code, out = run(cmd, cwd=BACKEND_DIR, timeout=1800, env=env)

    results = {}
    for line in out.splitlines():
        if line.startswith(MARKER):
            data = json.loads(line[len(MARKER) :])
            results[data["nodeid"]] = Result(
                data["nodeid"], data["outcome"] == "passed", data["details"]
            )
    error = None
    if not results and code != 0:
        error = out
    return results, out, error


def backend_results_for(problem, results):
    """Pick the results belonging to `problem` out of a combined pytest run."""
    selected = []
    prefixes = problem.get("select")
    for nodeid, result in results.items():
        for target in problem["tests"]:
            if (
                nodeid == target
                or nodeid.startswith(target + "::")
                or nodeid.startswith(target + "[")
            ):
                name = nodeid.split("::")[-1]
                if prefixes and not any(name.startswith(p) for p in prefixes):
                    continue
                selected.append(result)
                break
    return selected


# ---------------------------------------------------------------------------
# Frontend (jest) tests
# ---------------------------------------------------------------------------


ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;]*m")


def clean_jest_message(message):
    """Strip colors and node_modules stack frames from a jest failure message."""
    lines = []
    for line in ANSI_ESCAPE.sub("", message).splitlines():
        stripped = line.strip()
        if stripped.startswith("at ") and (
            "node_modules" in stripped or "node:internal" in stripped
        ):
            continue
        lines.append(line)
    return "\n".join(lines)


def run_frontend(targets):
    if not (ROOT / "node_modules").exists():
        return None, "node_modules is missing. Run `npm ci` from the repo root first."
    npx = shutil.which("npx")
    if npx is None:
        return None, "Could not find `npx`. Install Node.js/npm first (see README)."
    with tempfile.TemporaryDirectory() as tmp:
        out_file = Path(tmp) / "jest.json"
        _, out = run(
            [
                npx,
                "jest",
                "--coverage=false",
                "--json",
                f"--outputFile={out_file}",
                *targets,
            ],
            timeout=900,
        )
        if not out_file.exists():
            return None, out
        data = json.loads(out_file.read_text())

    results = {}
    for suite in data.get("testResults", []):
        path = Path(suite["name"]).resolve().relative_to(ROOT).as_posix()
        assertions = suite.get("assertionResults", [])
        if not assertions and suite.get("message"):
            # the whole file failed to run (e.g. a TypeScript compile error)
            results.setdefault(path, []).append(
                Result(path, False, clean_jest_message(suite["message"]))
            )
        for test in assertions:
            name = " > ".join([*test.get("ancestorTitles", []), test["title"]])
            details = clean_jest_message("\n".join(test.get("failureMessages", [])))
            results.setdefault(path, []).append(
                Result(name, test["status"] == "passed", details)
            )
    return results, None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def report_problem(problem, results, verbose):
    # pytest puts the assertion at the end of a traceback; jest puts it at the start
    keep = "head" if problem["kind"] == "frontend" else "tail"
    """Print the per-problem section and return True iff the problem passed."""
    print(LINE)
    print(bold(f"Problem {problem['id']} > {problem['title']}"))
    if problem.get("file"):
        print(dim(f"    ({problem['file']})"))

    if not results:
        print(red("    ✗ No tests were run for this problem."))
        return False

    shown_failure = False
    for result in results:
        name = result.name.split("::")[-1]
        if result.skipped:
            print(yellow(f"    ~ {name} (not checked)"))
            if result.details:
                print(dim(indent(result.details)))
        elif result.passed:
            print(green(f"    ✓ {name}"))
        else:
            print(red(f"    ✗ {name}"))
            if result.details and (verbose or not shown_failure):
                details = (
                    result.details if verbose else truncate(result.details, 20, keep)
                )
                print(indent(details))
                shown_failure = True
    return all(r.passed for r in results)


def list_problems():
    phase = None
    for problem in PROBLEMS:
        if problem["phase"] != phase:
            phase = problem["phase"]
            print(bold(phase))
        where = f"  {dim(problem['file'])}" if problem.get("file") else ""
        print(
            f"  Problem {problem['id']:>2}  {problem['title']:<42} ({problem['points']} pt){where}"
        )


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python3 grader",
        description="Autograder for the CSM Web onboarding project.",
    )
    parser.add_argument(
        "-q",
        "--question",
        action="append",
        metavar="N",
        help="grade only problem N (repeatable)",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="show every failure"
    )
    parser.add_argument(
        "--list", action="store_true", help="list all problems and exit"
    )
    env_group = parser.add_mutually_exclusive_group()
    env_group.add_argument(
        "--docker",
        action="store_true",
        help="run backend tests in the django container",
    )
    env_group.add_argument(
        "--local",
        action="store_true",
        help="run backend tests in your local virtualenv",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10,
        help="per-test timeout in seconds for backend tests (default: 10)",
    )
    args = parser.parse_args(argv)

    os.chdir(ROOT)

    if args.list:
        list_problems()
        return 0

    if args.question:
        unknown = [q for q in args.question if q not in PROBLEMS_BY_ID]
        if unknown:
            parser.error(f"unknown problem(s): {', '.join(unknown)}. Try --list.")
        problems = [p for p in PROBLEMS if p["id"] in args.question]
    else:
        problems = PROBLEMS

    print(DLINE)
    print(bold("CSM Web Onboarding · Project 1: Waitlists"))
    print("Autograder · run `python3 grader --help` for options")
    print(DLINE)

    # --- backend: run everything needed in a single pytest session -------------
    backend_problems = [p for p in problems if p["kind"] == "backend"]
    backend_results, backend_error = {}, None
    if backend_problems:
        if args.local:
            mode = "local"
        elif args.docker or docker_django_running():
            mode = "docker"
        elif local_django_available():
            mode = "local"
        else:
            mode = None
            backend_error = (
                "Could not find a way to run the backend tests.\n"
                "  - Start Docker and run `docker compose up -d` (recommended), or\n"
                "  - activate your virtualenv (`source .venv/bin/activate`) and use --local."
            )
        if mode:
            print(dim(f"Running backend tests ({mode})..."))
            targets = sorted({t for p in backend_problems for t in p["tests"]})
            backend_results, raw, backend_error = run_backend(
                targets, mode, args.timeout
            )
            if backend_error:
                backend_error = "pytest did not run any tests. Output:\n" + truncate(
                    raw, 40
                )

    # --- frontend: one jest run ---------------------------------------------
    frontend_problems = [p for p in problems if p["kind"] == "frontend"]
    frontend_results, frontend_error = {}, None
    if frontend_problems:
        print(dim("Running frontend tests (jest)..."))
        targets = sorted({t for p in frontend_problems for t in p["tests"]})
        frontend_results, frontend_error = run_frontend(targets)
        frontend_results = frontend_results or {}

    # --- report -------------------------------------------------------------
    summary = []
    for problem in problems:
        if problem["kind"] == "git":
            results = grade_git(problem)
        elif problem["kind"] == "backend":
            if backend_error:
                print(LINE)
                print(bold(f"Problem {problem['id']} > {problem['title']}"))
                print(red(indent(backend_error, "    ")))
                summary.append((problem, False))
                continue
            results = backend_results_for(problem, backend_results)
        else:
            if frontend_error:
                print(LINE)
                print(bold(f"Problem {problem['id']} > {problem['title']}"))
                print(red(indent(truncate(frontend_error, 40), "    ")))
                summary.append((problem, False))
                continue
            results = [r for t in problem["tests"] for r in frontend_results.get(t, [])]
        summary.append((problem, report_problem(problem, results, args.verbose)))

    print(DLINE)
    print(bold("Summary"))
    earned = total = 0
    for problem, passed in summary:
        total += problem["points"]
        earned += problem["points"] if passed else 0
        mark = green("✓ passed") if passed else red("✗ not yet")
        print(f"  Problem {problem['id']:>2}  {problem['title']:<42} {mark}")
    print(LINE)
    print(bold(f"  Score: {earned}/{total}"))
    if earned == total and not args.question:
        print(green("  🎉 All done! Ping your onboarding lead with a link to your PR."))
    print(DLINE)
    return 0 if earned == total else 1
