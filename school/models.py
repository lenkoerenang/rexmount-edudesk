from django.core.exceptions import ValidationError
from django.db import models


class SchoolProfile(models.Model):
    """The school using this installation. Only one row is expected."""

    name = models.CharField(max_length=200)
    motto = models.CharField(max_length=200, blank=True)
    address = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)

    class Meta:
        verbose_name = "school profile"

    def __str__(self):
        return self.name

    @classmethod
    def get(cls):
        return cls.objects.first()


class AcademicYear(models.Model):
    name = models.CharField(max_length=20, unique=True, help_text="e.g. 2027")
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_current:
            AcademicYear.objects.exclude(pk=self.pk).update(is_current=False)

    @classmethod
    def current(cls):
        return cls.objects.filter(is_current=True).first() or cls.objects.first()


class Term(models.Model):
    year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name="terms")
    number = models.PositiveSmallIntegerField()
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ["year__start_date", "number"]
        unique_together = [("year", "number")]

    def __str__(self):
        return f"Term {self.number} {self.year.name}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_current:
            Term.objects.exclude(pk=self.pk).update(is_current=False)

    @classmethod
    def current(cls):
        return cls.objects.filter(is_current=True).select_related("year").first()


class Grade(models.Model):
    name = models.CharField(max_length=50, unique=True, help_text="e.g. Grade 1, Reception")
    order = models.PositiveSmallIntegerField(default=0, help_text="Used for sorting")

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class ClassRoom(models.Model):
    grade = models.ForeignKey(Grade, on_delete=models.PROTECT, related_name="classes")
    stream = models.CharField(max_length=20, blank=True, help_text="e.g. A, B. Leave blank if one class")
    class_teacher = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["grade__order", "stream"]
        unique_together = [("grade", "stream")]
        verbose_name = "class"
        verbose_name_plural = "classes"

    def __str__(self):
        return f"{self.grade.name}{self.stream}"


class Student(models.Model):
    GENDER_CHOICES = [("F", "Female"), ("M", "Male")]

    student_number = models.CharField(max_length=30, unique=True)
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    classroom = models.ForeignKey(ClassRoom, on_delete=models.PROTECT, related_name="students", verbose_name="class")
    guardian_name = models.CharField(max_length=120, blank=True)
    guardian_phone = models.CharField(max_length=30, blank=True)
    guardian_email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True, help_text="Untick when a learner leaves the school")
    enrolled_on = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ["classroom__grade__order", "classroom__stream", "last_name", "first_name"]

    def __str__(self):
        return f"{self.full_name} ({self.student_number})"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def clean(self):
        if self.guardian_phone and not any(ch.isdigit() for ch in self.guardian_phone):
            raise ValidationError({"guardian_phone": "Enter a phone number."})
