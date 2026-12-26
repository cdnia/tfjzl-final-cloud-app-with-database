"""Configure the Django admin interface for courses and assessments."""

from django.contrib import admin
# <HINT> Import any new Models here
from .models import Course, Lesson, Instructor, Learner, Question, Choice, Submission

# <HINT> Register QuestionInline and ChoiceInline classes here

class LessonInline(admin.StackedInline):
    """Edit lessons directly on their parent course's admin page.

    Five empty forms are displayed to make adding lessons convenient.
    """

    model = Lesson
    extra = 5

class ChoiceInline(admin.StackedInline):
    """Edit answer choices on their parent question's admin page.

    Each choice belongs to the question being edited. Two empty forms
    are displayed for adding new choices.
    """

    model = Choice
    extra = 2

class QuestionInline(admin.StackedInline):
    """Edit exam questions directly on their parent course's admin page.

    Two empty forms are displayed for adding questions to the course.
    Choices are added later from each question's admin page.
    """

    model = Question
    extra = 2

# Register your models here.
class CourseAdmin(admin.ModelAdmin):
    """Manage course details, lessons, and questions in Django admin.

    The change list shows the course name and publication date, supports
    filtering by date, and searches course names and descriptions.
    """

    inlines = [LessonInline, QuestionInline]
    list_display = ('name', 'pub_date')
    list_filter = ['pub_date']
    search_fields = ['name', 'description']

class QuestionAdmin(admin.ModelAdmin):
    """Manage each question and its related choices on one admin page."""

    inlines = [ChoiceInline]
    list_display = ['content']

class LessonAdmin(admin.ModelAdmin):
    """Show lesson titles in the lesson administration list."""

    list_display = ['title']

# <HINT> Register Question and Choice models here

admin.site.register(Course, CourseAdmin)
admin.site.register(Lesson, LessonAdmin)
admin.site.register(Instructor)
admin.site.register(Learner)
admin.site.register(Question, QuestionAdmin)
admin.site.register(Choice)
admin.site.register(Submission)
