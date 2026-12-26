"""Models for courses, participants, lessons, and exam attempts."""

import sys
from django.utils.timezone import now
try:
    from django.db import models
except Exception:
    print("There was an error loading django modules. Do you have django installed?")
    sys.exit()

from django.conf import settings
import uuid

# Instructor model
class Instructor(models.Model):
    """Store an instructor profile associated with a user account.

    total_learners is a stored count maintained by application code.
    The user foreign key does not enforce one instructor profile per account.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    full_time = models.BooleanField(default=True)
    total_learners = models.IntegerField()

    def __str__(self):
        """Use the associated username as the instructor's display label."""
        return self.user.username

# Learner model
class Learner(models.Model):
    """Store a learner's occupation and social link.

    OCCUPATION_CHOICES supplies the permitted values for Django forms and
    model validation; saving a model does not call full_clean automatically.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    STUDENT = 'student'
    DEVELOPER = 'developer'
    DATA_SCIENTIST = 'data_scientist'
    DATABASE_ADMIN = 'dba'
    OCCUPATION_CHOICES = [
        (STUDENT, 'Student'),
        (DEVELOPER, 'Developer'),
        (DATA_SCIENTIST, 'Data Scientist'),
        (DATABASE_ADMIN, 'Database Admin')
    ]
    occupation = models.CharField(
        null=False,
        max_length=20,
        choices=OCCUPATION_CHOICES,
        default=STUDENT
    )
    social_link = models.URLField(max_length=200)

    def __str__(self):
        """Identify the learner by username and occupation."""
        return self.user.username + "," + \
               self.occupation

# Course model
class Course(models.Model):
    """Represent a course with instructors and enrolled users.

    The users relationship goes through Enrollment, which stores details
    about each registration. total_enrollment must be maintained by
    application code. is_enrolled is a display flag, not a database field.
    """

    name = models.CharField(null=False, max_length=30, default='online course')
    image = models.ImageField(upload_to='course_images/')
    description = models.CharField(max_length=1000)
    pub_date = models.DateField(null=True)
    instructors = models.ManyToManyField(Instructor)
    users = models.ManyToManyField(settings.AUTH_USER_MODEL, through='Enrollment')
    total_enrollment = models.IntegerField(default=0)
    is_enrolled = False

    def __str__(self):
        """Display the course name and description as its text label."""
        return "Name: " + self.name + "," + \
               "Description: " + self.description

# Lesson model
class Lesson(models.Model):
    """Store lesson content belonging to a course.

    order records the intended lesson sequence; queries must explicitly
    sort by this field when that sequence needs to be guaranteed.
    """

    title = models.CharField(max_length=200, default="title")
    order = models.IntegerField(default=0)
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    content = models.TextField()

# Enrollment model
# <HINT> Once a user enrolled a class, an enrollment entry should be created between the user and course
# And we could use the enrollment to track information such as exam submissions
class Enrollment(models.Model):
    """Record a user's participation in a course.

    The record holds enrollment details and can be referenced by multiple
    exam submissions, allowing a learner to make more than one attempt.
    """

    AUDIT = 'audit'
    HONOR = 'honor'
    BETA = 'BETA'
    COURSE_MODES = [
        (AUDIT, 'Audit'),
        (HONOR, 'Honor'),
        (BETA, 'BETA')
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    date_enrolled = models.DateField(default=now)
    mode = models.CharField(max_length=5, choices=COURSE_MODES, default=AUDIT)
    rating = models.FloatField(default=5.0)

class Question(models.Model):
    """Store a graded exam question belonging to a course.

    A course can have multiple questions. Its possible answers are stored
    as related Choice records, and grade holds this question's point value.
    """

    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    content = models.CharField(max_length=200)
    grade = models.IntegerField(default=50)

    def __str__(self):
        """Provide a readable question label in Django admin and the shell."""
        return "Question: " + self.content

    def is_get_score(self, selected_ids):
        """Check whether the learner selected exactly the correct choices.

        selected_ids must contain integer Choice IDs for this question.
        Return False if no choice has been marked correct, so an incomplete
        answer key cannot award points. This method returns a Boolean;
        the caller uses grade to calculate the numeric score.
        """
        correct_ids = set(
            self.choice_set.filter(is_correct=True)
            .values_list('id', flat=True)
        )
        return bool(correct_ids) and set(selected_ids) == correct_ids

class Choice(models.Model):
    """Store one possible answer to an exam question.

    Multiple choices for the same question may be marked correct, allowing
    the learner to select more than one answer.
    """

    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    content = models.CharField(max_length=200)
    is_correct = models.BooleanField(default=False)

class Submission(models.Model):
    """Record one exam attempt and its selected choices.

    Multiple submissions may belong to one enrollment. The many-to-many
    relationship records the choices selected in this particular attempt.
    """

    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE)
    choices = models.ManyToManyField(Choice)
