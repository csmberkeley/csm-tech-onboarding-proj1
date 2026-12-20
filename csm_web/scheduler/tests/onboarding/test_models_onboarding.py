"""
Focused unit tests for the onboarding project's model problems (Problems 1-3).

These are run by the autograder (`python3 grader -q 1`, etc.), but you can also run
them directly with pytest. Read them! Tests are the best spec you will ever get.
"""

from datetime import timedelta

import pytest
from django.utils import timezone
from scheduler.factories import (
    CourseFactory,
    MentorFactory,
    SectionFactory,
    UserFactory,
)
from scheduler.models import Student, WaitlistedStudent


@pytest.fixture(name="section")
def fixture_section(db):  # pylint: disable=unused-argument
    """A section with capacity 2 and waitlist capacity 2 in an open course."""
    course = CourseFactory.create()
    mentor = MentorFactory.create(course=course, user=UserFactory.create())
    return SectionFactory.create(mentor=mentor, capacity=2, waitlist_capacity=2)


def waitlist(user, section, **kwargs):
    """Helper to put a user on a section's waitlist."""
    return WaitlistedStudent.objects.create(
        user=user, section=section, course=section.mentor.course, **kwargs
    )


def make_course(**kwargs):
    """Create a course whose enrollment window is relative to now (in days)."""
    now = timezone.now()
    start = kwargs.pop("start_days", -7)
    end = kwargs.pop("end_days", 7)
    return CourseFactory.create(
        enrollment_start=now + timedelta(days=start),
        enrollment_end=now + timedelta(days=end),
        section_start=(now + timedelta(days=max(start, end) + 1)).date(),
        valid_until=(now + timedelta(days=max(start, end) + 60)).date(),
        **kwargs,
    )


# ---------------------------------------------------------------------------
# Problem 1: Section capacity properties
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_p1_empty_section(section):
    assert section.current_waitlist_count == 0
    assert section.is_waitlist_full is False
    assert section.is_section_full is False


@pytest.mark.django_db
def test_p1_current_waitlist_count_only_counts_active(section):
    first, second, third = UserFactory.create_batch(3)
    waitlist(first, section)
    waitlist(second, section)
    dropped = waitlist(third, section)
    dropped.active = False
    dropped.save()
    assert section.current_waitlist_count == 2


@pytest.mark.django_db
def test_p1_is_waitlist_full(section):
    first, second = UserFactory.create_batch(2)
    waitlist(first, section)
    assert section.is_waitlist_full is False
    waitlist(second, section)
    assert section.is_waitlist_full is True


@pytest.mark.django_db
def test_p1_is_section_full_only_counts_active_students(section):
    course = section.mentor.course
    first, second = UserFactory.create_batch(2)
    Student.objects.create(user=first, section=section, course=course)
    assert section.is_section_full is False
    student = Student.objects.create(user=second, section=section, course=course)
    assert section.is_section_full is True
    student.active = False
    student.save()
    assert section.is_section_full is False


# ---------------------------------------------------------------------------
# Problem 2: WaitlistedStudent positions
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_p2_first_position_is_one(section):
    assert waitlist(UserFactory.create(), section).position == 1


@pytest.mark.django_db
def test_p2_positions_increment(section):
    section.waitlist_capacity = 10
    section.save()
    positions = [waitlist(u, section).position for u in UserFactory.create_batch(4)]
    assert positions == [1, 2, 3, 4]


@pytest.mark.django_db
def test_p2_positions_are_per_section(section):
    other = SectionFactory.create(
        mentor=MentorFactory.create(course=section.mentor.course)
    )
    first, second = UserFactory.create_batch(2)
    assert waitlist(first, section).position == 1
    assert waitlist(second, other).position == 1


@pytest.mark.django_db
def test_p2_explicit_position_is_kept(section):
    assert waitlist(UserFactory.create(), section, position=7).position == 7
    # the next student goes after the largest existing position
    assert waitlist(UserFactory.create(), section).position == 8


@pytest.mark.django_db
def test_p2_resaving_does_not_change_position(section):
    first, second = UserFactory.create_batch(2)
    ws1 = waitlist(first, section)
    waitlist(second, section)
    ws1.save()
    ws1.refresh_from_db()
    assert ws1.position == 1


# ---------------------------------------------------------------------------
# Problem 3: User waitlist eligibility
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_p3_can_waitlist_open_course():
    assert UserFactory.create().can_waitlist_in_course(make_course()) is True


@pytest.mark.django_db
def test_p3_cannot_waitlist_closed_course():
    course = make_course(start_days=7, end_days=14)
    assert UserFactory.create().can_waitlist_in_course(course) is False


@pytest.mark.django_db
def test_p3_bypass_enrollment_time():
    course = make_course(start_days=7, end_days=14)
    user = UserFactory.create()
    assert user.can_waitlist_in_course(course, bypass_enrollment_time=True) is True


@pytest.mark.django_db
def test_p3_priority_enrollment():
    course = make_course(start_days=7, end_days=14)
    early, late = UserFactory.create_batch(2)
    early.priority_enrollment = timezone.now() - timedelta(days=1)
    late.priority_enrollment = timezone.now() + timedelta(days=1)
    assert early.can_waitlist_in_course(course) is True
    assert late.can_waitlist_in_course(course) is False


@pytest.mark.django_db
def test_p3_restricted_course_requires_whitelist():
    course = make_course(is_restricted=True)
    outsider, insider = UserFactory.create_batch(2)
    course.whitelist.add(insider)
    assert outsider.can_waitlist_in_course(course) is False
    # restriction applies even when bypassing enrollment time
    assert outsider.can_waitlist_in_course(course, bypass_enrollment_time=True) is False
    assert insider.can_waitlist_in_course(course) is True


@pytest.mark.django_db
def test_p3_can_enroll_in_waitlist_respects_cap():
    course = make_course(max_waitlist_enroll=2)
    mentors = MentorFactory.create_batch(3, course=course)
    sections = [SectionFactory.create(mentor=m) for m in mentors]
    user = UserFactory.create()

    assert user.can_enroll_in_waitlist(course) is True
    waitlist(user, sections[0])
    assert user.can_enroll_in_waitlist(course) is True
    dropped = waitlist(user, sections[1])
    assert user.can_enroll_in_waitlist(course) is False
    # inactive waitlist entries do not count toward the cap
    dropped.active = False
    dropped.save()
    assert user.can_enroll_in_waitlist(course) is True


@pytest.mark.django_db
def test_p3_can_enroll_in_waitlist_is_per_course():
    course, other_course = make_course(max_waitlist_enroll=1), make_course()
    user = UserFactory.create()
    waitlist(
        user, SectionFactory.create(mentor=MentorFactory.create(course=other_course))
    )
    assert user.can_enroll_in_waitlist(course) is True
