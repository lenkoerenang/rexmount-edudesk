from collections import defaultdict
from decimal import Decimal

from notifications.services import queue_email
from school.models import ClassRoom, SchoolProfile

from .models import Mark, Subject, TeachingAssignment


def sees_all_classes(user):
    return user.is_superuser or user.has_perm("academics.view_all_classes")


def classes_for(user):
    """Classes this user may open: their own, or all of them for admins."""
    qs = ClassRoom.objects.select_related("grade")
    if sees_all_classes(user):
        return qs
    return qs.filter(teaching__teacher=user).distinct()


def subjects_for(user, classroom):
    """Subjects this user teaches in a class (all subjects for admins)."""
    if sees_all_classes(user):
        return Subject.objects.all()
    return Subject.objects.filter(teaching__teacher=user, teaching__classroom=classroom).distinct()


def can_teach(user, classroom, subject):
    return sees_all_classes(user) or TeachingAssignment.objects.filter(
        teacher=user, classroom=classroom, subject=subject
    ).exists()


def average_percent(marks):
    values = [m.score / m.assessment.max_mark * 100 for m in marks if m.score is not None]
    if not values:
        return None
    return (sum(values) / len(values)).quantize(Decimal("0.1"))


def class_performance(classroom, subjects, term=None):
    """Per learner: {student_id: {subject_id: avg%, 'overall': avg%}} for the given subjects."""
    marks = Mark.objects.filter(
        assessment__classroom=classroom, assessment__subject__in=subjects, score__isnull=False
    ).select_related("assessment")
    if term is not None:
        marks = marks.filter(assessment__term=term)
    by_student = defaultdict(lambda: defaultdict(list))
    for m in marks:
        by_student[m.student_id][m.assessment.subject_id].append(m)
        by_student[m.student_id]["overall"].append(m)
    return {sid: {k: average_percent(v) for k, v in subj.items()} for sid, subj in by_student.items()}


def notify_parents_of_homework(homework):
    """Queue one email per guardian email address. Returns (queued, learners_without_email)."""
    school = SchoolProfile.get()
    school_name = school.name if school else "the school"
    teacher = homework.created_by
    teacher_name = (teacher.get_full_name() or teacher.username) if teacher else "The teacher"
    students = homework.classroom.students.filter(is_active=True)
    queued = missing = 0
    seen = set()
    for s in students:
        email = (s.guardian_email or "").strip().lower()
        if not email:
            missing += 1
            continue
        if (email, s.pk) in seen:
            continue
        seen.add((email, s.pk))
        body = (
            f"Dear {s.guardian_name or 'Parent/Guardian'},\n\n"
            f"{s.first_name} ({homework.classroom}) has a new {homework.subject} assignment:\n\n"
            f"  {homework.title}\n"
            f"  Due: {homework.due_date:%A, %d %B %Y}\n\n"
            + (f"{homework.instructions}\n\n" if homework.instructions else "")
            + "Please remind your child to complete it on time.\n\n"
            f"{teacher_name}\n{school_name}\n\n"
            "Sent by EduDesk. Please do not reply to this email."
        )
        if queue_email(email, f"New {homework.subject} assignment for {s.first_name}: due {homework.due_date:%d %b}", body):
            queued += 1
    homework.parents_notified = queued
    homework.save(update_fields=["parents_notified"])
    return queued, missing
