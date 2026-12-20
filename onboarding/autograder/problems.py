"""
Problem definitions for the onboarding autograder.

Each problem maps to either:
- "git":      checks run against your local git repository,
- "backend":  pytest files / node ids (relative to the `csm_web/` directory),
              optionally narrowed by `select` (a list of test-name prefixes), or
- "frontend": a jest test file (relative to the repo root).

Staff: when you add/rename tests, update this file. Everything else is generic.
"""

WAITLIST_TESTS = "scheduler/tests/models/test_waitlisted_student.py"
CAPACITY_TESTS = "scheduler/tests/models/test_capacity_increase_waitlist_add.py"
MODEL_TESTS = "scheduler/tests/onboarding/test_models_onboarding.py"
FRONTEND_TESTS = "csm_web/frontend/src/tests/onboarding"


def _waitlist(*names):
    return [f"{WAITLIST_TESTS}::{name}" for name in names]


PROBLEMS = [
    {
        "id": "0",
        "title": "Git: set up your branch",
        "phase": "Phase 0: Setup",
        "kind": "git",
        "checks": ["git_identity", "on_onboarding_branch"],
        "points": 1,
    },
    {
        "id": "1",
        "title": "Section capacity properties",
        "phase": "Phase 1: Models",
        "file": "csm_web/scheduler/models.py",
        "kind": "backend",
        "tests": [MODEL_TESTS],
        "select": ["test_p1_"],
        "points": 1,
    },
    {
        "id": "2",
        "title": "Waitlist positions",
        "phase": "Phase 1: Models",
        "file": "csm_web/scheduler/models.py",
        "kind": "backend",
        "tests": [MODEL_TESTS] + _waitlist("test_positions_update_properly"),
        "select": ["test_p2_", "test_positions_update_properly"],
        "points": 1,
    },
    {
        "id": "3",
        "title": "Waitlist eligibility",
        "phase": "Phase 1: Models",
        "file": "csm_web/scheduler/models.py",
        "kind": "backend",
        "tests": [MODEL_TESTS],
        "select": ["test_p3_"],
        "points": 2,
    },
    {
        "id": "4",
        "title": "Drop from waitlist endpoint",
        "phase": "Phase 2: API",
        "file": "csm_web/scheduler/views/waitlistedStudent.py",
        "kind": "backend",
        "tests": _waitlist(
            "test_user_drops_themselves_successfully",
            "test_coordinator_drops_student_successfully",
            "test_user_drops_without_permission",
            "test_user_drops_from_nonexistent_waitlisted_student",
            "test_drop_preserves_position",
        ),
        "points": 2,
    },
    {
        "id": "5",
        "title": "Waitlist position endpoint",
        "phase": "Phase 2: API",
        "file": "csm_web/scheduler/views/waitlistedStudent.py",
        "kind": "backend",
        "tests": _waitlist(
            "test_position_endpoint_returns_rank",
            "test_waitlist_count_endpoint",
        ),
        "points": 2,
    },
    {
        "id": "6",
        "title": "Join a section or its waitlist",
        "phase": "Phase 2: API",
        "file": "csm_web/scheduler/views/waitlistedStudent.py",
        "kind": "backend",
        "tests": _waitlist(
            "test_create_waitlisted_student",
            "test_user_cannot_enroll_in_course",
            "test_user_can_waitlist_only_once",
            "test_waitlist_is_full",
            "test_user_exceeds_max_waitlists_for_course",
            "test_enrolled_student_swaps_to_open_section",
            "test_enrolled_student_can_waitlist_other_section",
            "test_waitlist_respects_priority_enrollment",
            "test_waitlist_denied_outside_enrollment_window",
            "test_waitlist_restricted_course_requires_whitelist",
            "test_coord_add_requires_coordinator",
            "test_coord_add_success_and_mixed_results",
            "test_view_waitlist_permissions",
        ),
        "points": 3,
    },
    {
        "id": "7",
        "title": "Promote students off the waitlist",
        "phase": "Phase 2: API",
        "file": "csm_web/scheduler/views/section.py",
        "kind": "backend",
        "tests": _waitlist(
            "test_user_enrolled_from_waitlist_and_dropped_from_others",
            "test_waitlist_promotion_swaps_section",
            "test_waitlist_cascades_to_previous_section",
            "test_waitlist_promotion_drops_failed_student",
            "test_coordinator_add_cleans_waitlists_and_promotes",
        ),
        "points": 3,
    },
    {
        "id": "8",
        "title": "Capacity increase fills from the waitlist",
        "phase": "Phase 2: API",
        "file": "csm_web/scheduler/views/section.py",
        "kind": "backend",
        "tests": [CAPACITY_TESTS],
        "points": 1,
    },
    {
        "id": "9",
        "title": "Waitlist query hooks",
        "phase": "Phase 3: Frontend",
        "file": "csm_web/frontend/src/utils/queries/sections.tsx",
        "kind": "frontend",
        "tests": [f"{FRONTEND_TESTS}/WaitlistHooks.test.tsx"],
        "points": 2,
    },
    {
        "id": "10",
        "title": "Section card enroll button",
        "phase": "Phase 3: Frontend",
        "file": "csm_web/frontend/src/components/course/SectionCard.tsx",
        "kind": "frontend",
        "tests": [f"{FRONTEND_TESTS}/SectionCard.test.tsx"],
        "points": 2,
    },
    {
        "id": "11",
        "title": "Git: ship it",
        "phase": "Phase 4: Ship it",
        "kind": "git",
        "checks": [
            "on_onboarding_branch",
            "enough_commits",
            "clean_working_tree",
            "pushed_to_remote",
            "pull_request_open",
        ],
        "points": 1,
    },
]

PROBLEMS_BY_ID = {p["id"]: p for p in PROBLEMS}
