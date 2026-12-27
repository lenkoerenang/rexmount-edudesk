from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from school.models import ClassRoom, Term

from .forms import AssessmentForm, HomeworkForm
from .models import Assessment, Homework, Mark
from .services import (
    can_teach,
    class_performance,
    classes_for,
    notify_parents_of_homework,
    subjects_for,
)


def _class_for_user(user, pk):
    classroom = get_object_or_404(ClassRoom.objects.select_related("grade"), pk=pk)
    if not classes_for(user).filter(pk=classroom.pk).exists():
        raise PermissionDenied("You don't teach this class.")
    return classroom


@login_required
@permission_required("academics.view_assessment", raise_exception=True)
def my_classes(request):
    term = Term.current()
    rows = []
    for c in classes_for(request.user):
        subjects = list(subjects_for(request.user, c))
        learners = c.students.filter(is_active=True).count()
        perf = class_performance(c, subjects, term)
        overall = [v["overall"] for v in perf.values() if v.get("overall") is not None]
        avg = (sum(overall) / len(overall)).quantize(Decimal("0.1")) if overall else None
        rows.append({"classroom": c, "subjects": subjects, "learners": learners, "average": avg})
    homework = Homework.objects.filter(classroom__in=[r["classroom"] for r in rows]).select_related(
        "classroom__grade", "subject"
    )[:8]
    return render(request, "academics/my_classes.html", {"rows": rows, "term": term, "homework": homework,
                                                         "total_learners": sum(r["learners"] for r in rows)})


@login_required
@permission_required("academics.view_assessment", raise_exception=True)
def class_detail(request, pk):
    classroom = _class_for_user(request.user, pk)
    term = Term.current()
    subjects = list(subjects_for(request.user, classroom))
    students = list(classroom.students.filter(is_active=True))
    perf = class_performance(classroom, subjects, term)
    rows = []
    for s in students:
        p = perf.get(s.pk, {})
        rows.append({"student": s, "by_subject": [p.get(sub.pk) for sub in subjects], "overall": p.get("overall")})
    ranked = sorted([r for r in rows if r["overall"] is not None], key=lambda r: -r["overall"])
    for i, r in enumerate(ranked, start=1):
        r["position"] = i
    assessments = classroom.assessments.filter(subject__in=subjects).select_related("subject", "term")[:20]
    homework = classroom.homework.filter(subject__in=subjects).select_related("subject")[:10]
    return render(request, "academics/class_detail.html", {
        "classroom": classroom, "term": term, "subjects": subjects, "rows": rows,
        "assessments": assessments, "homework": homework,
        "with_email": sum(1 for s in students if s.guardian_email),
    })


@login_required
@permission_required("academics.add_assessment", raise_exception=True)
def assessment_create(request, pk):
    classroom = _class_for_user(request.user, pk)
    subjects = subjects_for(request.user, classroom)
    form = AssessmentForm(request.POST or None, subjects=subjects)
    if request.method == "POST" and form.is_valid():
        assessment = form.save(commit=False)
        assessment.classroom = classroom
        assessment.created_by = request.user
        assessment.save()
        messages.success(request, "Assessment created. Now enter the marks.")
        return redirect("marks_entry", pk=assessment.pk)
    return render(request, "academics/assessment_form.html", {"form": form, "classroom": classroom})


@login_required
@permission_required("academics.add_mark", raise_exception=True)
def marks_entry(request, pk):
    assessment = get_object_or_404(Assessment.objects.select_related("classroom__grade", "subject", "term"), pk=pk)
    if not can_teach(request.user, assessment.classroom, assessment.subject):
        raise PermissionDenied("You don't teach this subject in this class.")
    students = list(assessment.classroom.students.filter(is_active=True))
    existing = {m.student_id: m for m in assessment.marks.all()}
    errors = {}
    values = {}
    if request.method == "POST":
        parsed = {}
        for s in students:
            raw = request.POST.get(f"score_{s.pk}", "").strip()
            values[s.pk] = raw
            if raw == "":
                parsed[s.pk] = None
                continue
            try:
                score = Decimal(raw.replace(",", "."))
            except InvalidOperation:
                errors[s.pk] = "Not a number"
                continue
            if score < 0 or score > assessment.max_mark:
                errors[s.pk] = f"Must be 0 to {assessment.max_mark}"
                continue
            parsed[s.pk] = score
        if not errors:
            with transaction.atomic():
                for sid, score in parsed.items():
                    Mark.objects.update_or_create(assessment=assessment, student_id=sid, defaults={"score": score})
            messages.success(request, "Marks saved.")
            return redirect("class_detail", pk=assessment.classroom.pk)
        messages.error(request, "Some marks need fixing. Check the highlighted rows.")
    rows = []
    for s in students:
        m = existing.get(s.pk)
        value = values.get(s.pk, "" if m is None or m.score is None else f"{m.score.normalize():f}")
        rows.append({"student": s, "value": value, "error": errors.get(s.pk)})
    return render(request, "academics/marks_entry.html", {"assessment": assessment, "rows": rows})


@login_required
@permission_required("academics.add_homework", raise_exception=True)
def homework_create(request, pk):
    classroom = _class_for_user(request.user, pk)
    subjects = subjects_for(request.user, classroom)
    form = HomeworkForm(request.POST or None, subjects=subjects)
    students = classroom.students.filter(is_active=True)
    with_email = students.exclude(guardian_email="").count()
    if request.method == "POST" and form.is_valid():
        homework = form.save(commit=False)
        homework.classroom = classroom
        homework.created_by = request.user
        homework.save()
        queued, missing = notify_parents_of_homework(homework)
        note = f" {missing} learner(s) have no parent email on file." if missing else ""
        messages.success(request, f"Assignment saved. {queued} parent email(s) are being sent.{note}")
        return redirect("class_detail", pk=classroom.pk)
    return render(request, "academics/homework_form.html", {
        "form": form, "classroom": classroom, "learners": students.count(), "with_email": with_email,
    })
