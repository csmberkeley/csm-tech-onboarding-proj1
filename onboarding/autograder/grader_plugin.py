"""
pytest plugin used by the onboarding autograder.

- Enforces a per-test timeout (some tests loop until a section is full, so a
  half-finished implementation can otherwise spin forever).
- Prints one machine-readable line per test result so the grader can parse it.

You should never need to load this yourself; `python3 grader` does it for you.
"""

import json
import signal
import sys

import pytest

MARKER = "@@GRADER@@"


def pytest_addoption(parser):
    parser.addoption(
        "--grader-timeout",
        type=float,
        default=10.0,
        help="Per-test timeout in seconds (onboarding autograder).",
    )


class GraderTimeout(BaseException):
    """
    Raised when a test runs too long.

    This subclasses BaseException (like KeyboardInterrupt) on purpose: application code
    often has `except Exception:` blocks, which would otherwise swallow the timeout and
    let an infinite loop keep running.
    """


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    timeout = item.config.getoption("--grader-timeout")
    use_alarm = timeout > 0 and hasattr(signal, "SIGALRM")

    def on_timeout(signum, frame):  # pylint: disable=unused-argument
        raise GraderTimeout(
            f"Test took longer than {timeout:g}s. Do you have an infinite loop? "
            "(Hint: many tests loop `while not section.is_section_full`.)"
        )

    if use_alarm:
        previous = signal.signal(signal.SIGALRM, on_timeout)
        # keep firing every second after the deadline, in case the first one is swallowed
        signal.setitimer(signal.ITIMER_REAL, timeout, 1.0)
    try:
        yield
    finally:
        if use_alarm:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)


def pytest_runtest_logreport(report):
    # report each test once: on failure in any phase, or on success of the call phase
    if report.when != "call" and not report.failed:
        return
    outcome = report.outcome
    if report.failed and report.when != "call":
        outcome = "error"
    payload = {
        "nodeid": report.nodeid,
        "outcome": outcome,
        "details": report.longreprtext if report.failed else "",
    }
    # write to the real stdout so pytest's output capturing can't swallow it
    sys.__stdout__.write(f"\n{MARKER} {json.dumps(payload)}\n")
    sys.__stdout__.flush()
