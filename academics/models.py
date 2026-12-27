from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from school.models import ClassRoom, Student, Term


class Subject(models.Model):
    name = models.CharField(max_length=80, unique=True)
    code = models.CharField(max_length=10, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class TeachingAssignment(models.Model):
    """Which teacher teaches which subject to which class."""

    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="teaching")
    classroom = models.ForeignKey(ClassRoom, on_delete=models.CASCADE, related_name="teaching", verbose_name="class")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="teaching")

    class Meta:
        unique_together = [("teacher", "classroom", "subject")]
        ordering = ["classroom__grade__order", "classroom__stream", "subject__name"]
        permissions = [("view_all_classes", "Can see every class, not only their own")]

    def __str__(self):
        return f"{self.teacher.get_full_name() or self.teacher.username}: {self.subject} · {self.classroom}"


class Assessment(models.Model):
    """A test, exam or classwork that is marked, e.g. 'Maths test 1 out of 50'."""

    classroom = models.ForeignKey(ClassRoom, on_delete=models.CASCADE, related_name="assessments", verbose_name="class")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="assessments")
    term = models.ForeignKey(Term, on_delete=models.PROTECT, related_name="assessments")
    title = models.CharField(max_length=120)
    max_mark = models.DecimalField(
        "out of", max_digits=6, decimal_places=1, validators=[MinValueValidator(Decimal("1"))]
    )
    date = models.DateField(default=timezone.localdate)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["-date", "title"]

    def __str__(self):
        return f"{self.title} ({self.subject}, {self.classroom})"


class Mark(models.Model):
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="marks")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="marks")
    score = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True,
                                validators=[MinValueValidator(Decimal("0"))])

    class Meta:
        unique_together = [("assessment", "student")]

    def clean(self):
        if self.score is not None and self.score > self.assessment.max_mark:
            raise ValidationError({"score": f"The mark can't be more than {self.assessment.max_mark}."})

    @property
    def percent(self):
        if self.score is None:
            return None
        return self.score / self.assessment.max_mark * 100


class Homework(models.Model):
    """An assignment given to a class. Saving one emails the learners' parents."""

    classroom = models.ForeignKey(ClassRoom, on_delete=models.CASCADE, related_name="homework", verbose_name="class")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="homework")
    title = models.CharField(max_length=150)
    instructions = models.TextField(blank=True)
    due_date = models.DateField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    parents_notified = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "assignment"
        verbose_name_plural = "assignments"

    def __str__(self):
        return f"{self.title} ({self.subject}, {self.classroom})"
