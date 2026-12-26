"""Handle course navigation, enrollment, and exam submissions."""

import logging

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponseBadRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import generic
from django.views.decorators.http import require_POST

from .models import Course, Enrollment, Question, Choice, Submission


logger = logging.getLogger(__name__)


def registration_request(request):
    """Register a new user and authenticate them after account creation."""
    context = {}

    if request.method == 'GET':
        return render(
            request,
            'onlinecourse/user_registration_bootstrap.html',
            context
        )

    elif request.method == 'POST':
        username = request.POST['username']
        password = request.POST['psw']
        first_name = request.POST['firstname']
        last_name = request.POST['lastname']

        # Check whether the username is already registered.
        user_exist = False

        try:
            User.objects.get(username=username)
            user_exist = True
        except User.DoesNotExist:
            logger.info("Registering a new user")

        if not user_exist:
            user = User.objects.create_user(
                username=username,
                first_name=first_name,
                last_name=last_name,
                password=password
            )

            login(request, user)
            return redirect('onlinecourse:index')

        else:
            context['message'] = "User already exists."

            return render(
                request,
                'onlinecourse/user_registration_bootstrap.html',
                context
            )


def login_request(request):
    """Authenticate a user using the submitted login credentials."""
    context = {}

    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['psw']

        user = authenticate(
            username=username,
            password=password
        )

        if user is not None:
            login(request, user)
            return redirect('onlinecourse:index')

        else:
            context['message'] = "Invalid username or password."

            return render(
                request,
                'onlinecourse/user_login_bootstrap.html',
                context
            )

    else:
        return render(
            request,
            'onlinecourse/user_login_bootstrap.html',
            context
        )


def logout_request(request):
    """End the current user's session and return to the course list."""
    logout(request)

    return redirect('onlinecourse:index')


def check_if_enrolled(user, course):
    """Determine whether the user is enrolled in the selected course.

    Return False for users without an associated account or enrollment.
    """
    is_enrolled = False

    if user.id is not None:
        num_results = Enrollment.objects.filter(
            user=user,
            course=course
        ).count()

        if num_results > 0:
            is_enrolled = True

    return is_enrolled


# Course list view
class CourseListView(generic.ListView):
    """Display the ten courses with the highest enrollment counts."""

    template_name = 'onlinecourse/course_list_bootstrap.html'
    context_object_name = 'course_list'

    def get_queryset(self):
        """Retrieve popular courses and identify existing enrollments."""
        user = self.request.user

        courses = Course.objects.order_by(
            '-total_enrollment'
        )[:10]

        for course in courses:
            if user.is_authenticated:
                course.is_enrolled = check_if_enrolled(
                    user,
                    course
                )

        return courses


# Course detail view
class CourseDetailView(generic.DetailView):
    """Display the selected course, its lessons, and its exam."""

    model = Course

    # Match the existing template filename in the project.
    template_name = 'onlinecourse/course_detail_bootstrap.html'


@require_POST
def enroll(request, course_id):
    """Enroll an authenticated user in a course.

    Preserve existing enrollments and increment the course enrollment
    counter when a new enrollment is created.
    """
    course = get_object_or_404(
        Course,
        pk=course_id
    )

    user = request.user

    is_enrolled = check_if_enrolled(user, course)

    if not is_enrolled and user.is_authenticated:
        # Create an enrollment for the current user.
        Enrollment.objects.create(
            user=user,
            course=course,
            mode='honor'
        )

        course.total_enrollment += 1
        course.save()

    return HttpResponseRedirect(
        reverse(
            viewname='onlinecourse:course_details',
            args=(course.id,)
        )
    )


def extract_answers(request):
    """Extract and validate selected choice IDs from the exam form.

    Each checkbox uses the name choice_<id> and submits the same ID
    as its value. Unchecked checkboxes are absent from request.POST.

    Return a set of integer IDs to prevent duplicate selections.
    Raise ValueError if a submitted choice field is malformed.
    """
    submitted_answers = set()

    for key in request.POST:
        if key.startswith('choice_'):
            values = request.POST.getlist(key)

            if len(values) != 1:
                raise ValueError("Invalid choice field.")

            value = values[0]

            if not value.isascii() or not value.isdecimal():
                raise ValueError("Invalid choice ID.")

            choice_id = int(value)

            if key != f'choice_{choice_id}':
                raise ValueError(
                    "Choice field does not match its value."
                )

            submitted_answers.add(choice_id)

    return submitted_answers


@login_required(login_url='onlinecourse:login')
@require_POST
@transaction.atomic
def submit(request, course_id):
    """Record an authenticated learner's exam submission.

    Resolve the course enrollment and validate that every selected
    choice belongs to a question in the course.

    Save the submission and its selected choices within a single
    transaction, then redirect to the result page.
    """
    course = get_object_or_404(
        Course,
        pk=course_id
    )

    # Only enrolled learners can submit an exam for this course.
    enrollment = get_object_or_404(
        Enrollment,
        user=request.user,
        course=course
    )

    if not Question.objects.filter(course=course).exists():
        return HttpResponseBadRequest(
            "This course does not have an exam yet."
        )

    # Extract the selected answers from the submitted form.
    try:
        selected_ids = extract_answers(request)

    except ValueError:
        return HttpResponseBadRequest(
            "Invalid exam answers."
        )

    # Restrict selected choices to the current course.
    choices = Choice.objects.filter(
        id__in=selected_ids,
        question__course=course
    )

    if choices.count() != len(selected_ids):
        return HttpResponseBadRequest(
            "One or more choices do not belong to this course."
        )

    # Create the submission associated with this enrollment.
    submission = Submission.objects.create(
        enrollment=enrollment
    )

    # Store the selected choices in the many-to-many relationship.
    submission.choices.set(choices)

    # Redirect to the result page for this specific submission.
    return redirect(
        'onlinecourse:show_exam_result',
        course_id=course.id,
        submission_id=submission.id
    )


@login_required(login_url='onlinecourse:login')
def show_exam_result(request, course_id, submission_id):
    """Evaluate and display a learner's saved exam submission.

    Verify that the submission belongs to the requested course
    and the authenticated user.

    Award each question's grade when its selected choices exactly
    match its correct choices. Calculate the percentage score and
    provide the selected choices to the result template.
    """
    course = get_object_or_404(
        Course,
        pk=course_id
    )

    submission = get_object_or_404(
        Submission,
        pk=submission_id,
        enrollment__course=course
    )

    # Prevent access to another learner's submission.
    if submission.enrollment.user_id != request.user.id:
        raise PermissionDenied

    # Retrieve the choices selected in this submission.
    choices = submission.choices.all()

    selected_ids = set(
        choices.values_list('id', flat=True)
    )

    # Retrieve all questions belonging to the course.
    questions = course.question_set.all()

    total_points = 0
    earned_points = 0

    for question in questions:
        # Identify the choices selected for this question.
        question_selected_ids = set(
            question.choice_set.filter(
                id__in=selected_ids
            ).values_list('id', flat=True)
        )

        total_points += question.grade

        # Award points only for an exact match.
        if question.is_get_score(question_selected_ids):
            earned_points += question.grade

    # Convert earned points to a score out of 100.
    grade = (
        round(100 * earned_points / total_points, 2)
        if total_points > 0
        else 0
    )

    # Provide the result template with the course, answers, and score.
    context = {
        'course': course,
        'choices': choices,
        'grade': grade,
        'earned_points': earned_points,
        'total_points': total_points,
    }

    return render(
        request,
        'onlinecourse/exam_result_bootstrap.html',
        context
    )
