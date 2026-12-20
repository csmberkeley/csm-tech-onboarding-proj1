from django.db import transaction
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from scheduler.serializers import WaitlistedStudentSerializer
from scheduler.views.utils import get_object_or_error

from ..models import Section, User, WaitlistedStudent
from .section import add_from_waitlist, add_student, swap_into_section
from .utils import logger


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def view(request, pk=None):
    """
    Endpoint: /api/waitlist/<pk>
    pk = section id

    GET: View all students on the waitlist for a section
    """
    section = get_object_or_error(Section.objects, pk=pk, active=True)
    if section.mentor is None:
        raise NotFound("This section has no mentor assigned.")
    is_mentor = request.user == section.mentor.user
    is_coord = bool(
        section.mentor.course.coordinator_set.filter(user=request.user).count()
    )
    if not is_mentor and not is_coord:
        raise PermissionDenied("You do not have permission to view this waitlist")

    waitlist_queryset = WaitlistedStudent.objects.filter(active=True, section=section)
    return Response(WaitlistedStudentSerializer(waitlist_queryset, many=True).data)


@api_view(["PUT"])
@permission_classes([IsAuthenticated])
def add(request, pk=None):
    """
    Endpoint: /api/waitlist/<pk>/add
    pk= section id

    PUT: Add a new waitlist student to section. Pass in section id. Called by user
    who wants to be waitlisted. NOT by coordinator on behalf of student.
    - if user cannot enroll in section, deny permission
    - if user is already on waitlist for this section, deny
    - if waitlist is full, deny permission
    - if section is not full, enroll instead.
    """

    with transaction.atomic():
        section = get_object_or_error(Section.objects, pk=pk, active=True)
        section = Section.objects.select_for_update().get(pk=section.pk, active=True)
        student = request.user

        response = _add_to_waitlist_or_section(
            section,
            student,
            bypass_enrollment_time=False,
        )
        if response is not None:
            # User was auto-enrolled (section had room), return the enrollment response
            return response

    # User was added to the waitlist (not enrolled)
    log_enroll_result(True, request.user, section)
    return Response(status=status.HTTP_201_CREATED)


@api_view(["PUT"])
@permission_classes([IsAuthenticated])
def add_by_coord(request, pk=None):
    """
    Endpoint: /api/waitlist/<pk>/coordadd
    pk = section id

    PUT: Add students to waitlist (or section if room) by coordinator.
    Processes each email independently — failures for one email do not
    prevent other emails from being processed.

    Request body:
        emails: list of {"email": str}
    """

    section = get_object_or_error(Section.objects, pk=pk, active=True)

    is_coord = bool(
        section.mentor.course.coordinator_set.filter(user=request.user).count()
    )
    if not is_coord:
        raise PermissionDenied("You must be a coord to perform this action.")

    data = request.data or {}

    if not data.get("emails"):
        return Response(
            {"error": "Must specify emails of students to waitlist"},
            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    # Deduplicate and validate email list
    email_set = set()
    emails = []
    for obj in data.get("emails"):
        email = obj.get("email") if isinstance(obj, dict) else obj
        if email and email not in email_set:
            emails.append(email)
            email_set.add(email)

    if not emails:
        return Response(
            {"error": "Must specify email of student to waitlist"},
            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    results = []
    any_errors = False
    for email in emails:
        with transaction.atomic():
            section = Section.objects.select_for_update().get(
                pk=section.pk, active=True
            )
            user, _ = User.objects.get_or_create(
                username=email.split("@")[0], email=email
            )
            try:
                _add_to_waitlist_or_section(
                    section,
                    user,
                    bypass_enrollment_time=True,
                )
                results.append({"email": email, "status": "OK"})
                logger.info(
                    "<Waitlist:Success> User %s added to Waitlist for Section %s by coordinator %s",
                    user,
                    section,
                    request.user,
                )
            except PermissionDenied as exc:
                any_errors = True
                results.append(
                    {
                        "email": email,
                        "status": "CONFLICT",
                        "detail": {"reason": str(exc.detail)},
                    }
                )
                logger.warning(
                    "<Waitlist:Failure> User %s not added to Waitlist for Section %s: %s",
                    user,
                    section,
                    exc.detail,
                )

    response_data = {"errors": {}, "progress": results}
    if any_errors:
        return Response(response_data, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    return Response(status=status.HTTP_200_OK)


def _add_to_waitlist_or_section(section, user, *, bypass_enrollment_time=False):
    """Add a user to a section or its waitlist.

    Returns a Response when the user was enrolled (or swapped) into the section,
    or None when the user was added to the waitlist.
    """
    course = section.mentor.course

    # PROBLEM 6. Implement the following checks *in this order*. Each failing check
    # should `raise PermissionDenied(<message>)` with the message given in quotes.
    #
    #  1. The user must be allowed to waitlist in the course (Problem 3a; remember to
    #     pass along `bypass_enrollment_time`).   -> "User cannot waitlist in this course."
    #  2. The user must not already be an active student in *this* section.
    #                                              -> "User is already enrolled in this section."
    #  3. The user must not be a mentor for this course.
    #                                              -> "Mentors cannot waitlist in a course they mentor."
    #  4. If the section is NOT full (Problem 1), skip the waitlist entirely:
    #       - if the user is an active student in another section of this course,
    #         `swap_into_section` them, then if they left an old section call
    #         `add_from_waitlist` on it; return a 200 OK Response.
    #       - otherwise, return the result of `add_student(section, user)`.
    #  5. The waitlist must not be full.           -> "There is no space available in this waitlist."
    #  6. The user must be able to join another waitlist (Problem 3b).
    #                                              -> "User is waitlisted in the max amount of waitlists for this course."
    #  7. The user must not already be actively waitlisted for this section.
    #                                              -> "User is already waitlisted in this section."
    #
    # If every check passes, create the WaitlistedStudent and return None.
    # BEGIN PROBLEM 6
    "*** YOUR CODE HERE ***"
    # END PROBLEM 6


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def drop(request, pk=None):
    """
    Endpoint: /api/waitlist/<pk>/drop
    pk = waitlisted student id

    PATCH: Drop a student off the waitlist.
    - sets to inactive. Called by user or coordinator.

    """
    # PROBLEM 4. Implement this endpoint:
    # - Look up the WaitlistedStudent with primary key `pk`. If none exists, raise
    #   NotFound("Student is not on the waitlist for this section").
    # - Only the waitlisted student themself OR a coordinator of the section's course may
    #   drop them; anyone else gets PermissionDenied.
    # - Do NOT delete the row: mark it inactive and save it (we keep history).
    # - Log the drop with `logger.info` and return an HTTP 204 (no content) Response.
    # BEGIN PROBLEM 4
    "*** YOUR CODE HERE ***"
    # END PROBLEM 4


def log_enroll_result(success, user, section, reason=None):
    """Logs waitlist success or failure for a user in a section."""
    if success:
        logger.info(
            "<Waitlist:Success> User %s enrolled into Waitlist for Section %s",
            user,
            section,
        )
    else:
        logger.warning(
            "<Waitlist:Failure> User %s not enroll in Waitlist for Section %s: %s",
            user,
            section,
            reason,
        )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def count_waitlist(request, pk=None):
    """
    Endpoint: /api/waitlist/<pk>/count_waitlist
    pk= section id
    """
    section = get_object_or_error(Section.objects, pk=pk, active=True)
    return Response(section.current_waitlist_count)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def position(request, pk=None):
    """
    Endpoint: /api/waitlist/<pk>/position
    pk = section id

    GET: Get the current user's position on the waitlist for a section.
    Returns {"position": <int>} where position is 1-indexed rank among
    active waitlisted students.
    """
    section = get_object_or_error(Section.objects, pk=pk, active=True)
    # PROBLEM 5.
    # - Find the requesting user's *active* WaitlistedStudent for this section. If there
    #   isn't one, raise NotFound("You are not on the waitlist for this section.").
    # - Compute `rank`: 1 + the number of active waitlisted students in this section
    #   with a strictly smaller `position`. (Positions can have gaps -- see Problem 2 --
    #   so you cannot just return the raw `position` field!)
    # BEGIN PROBLEM 5
    rank = "*** YOUR CODE HERE ***"
    # END PROBLEM 5

    return Response({"position": rank})
