from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from fees.services import balances_for, student_statement

from .forms import ImportForm, StudentForm
from .importer import import_students
from .models import AcademicYear, ClassRoom, Student


@login_required
@permission_required("fees.view_payment", raise_exception=True)
def student_list(request):
    year = AcademicYear.current()
    students = Student.objects.select_related("classroom__grade")
    q = request.GET.get("q", "").strip()
    class_id = request.GET.get("class", "")
    status = request.GET.get("status", "active")
    if q:
        students = students.filter(
            Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(student_number__icontains=q)
            | Q(guardian_phone__icontains=q)
        )
    if class_id:
        students = students.filter(classroom_id=class_id)
    if status == "active":
        students = students.filter(is_active=True)
    elif status == "left":
        students = students.filter(is_active=False)

    students = list(students)
    balances = balances_for(students, year)
    rows = [(s, *balances[s.pk]) for s in students]
    if request.GET.get("owing") == "1":
        rows = [r for r in rows if r[3] > 0]

    return render(
        request,
        "school/student_list.html",
        {
            "rows": rows,
            "year": year,
            "classes": ClassRoom.objects.select_related("grade"),
            "q": q,
            "class_id": class_id,
            "status": status,
            "owing": request.GET.get("owing") == "1",
        },
    )


@login_required
@permission_required("fees.view_payment", raise_exception=True)
def student_detail(request, pk):
    student = get_object_or_404(Student.objects.select_related("classroom__grade"), pk=pk)
    years = AcademicYear.objects.all()
    year = AcademicYear.objects.filter(pk=request.GET.get("year")).first() if request.GET.get("year") else None
    year = year or AcademicYear.current()
    statement = student_statement(student, year)
    payments = student.payments.filter(term__year=year).select_related("term", "recorded_by")
    return render(
        request,
        "school/student_detail.html",
        {"student": student, "statement": statement, "payments": payments, "year": year, "years": years},
    )


@login_required
@permission_required("school.add_student", raise_exception=True)
def student_create(request):
    form = StudentForm(request.POST or None, initial={"is_active": True})
    if request.method == "POST" and form.is_valid():
        student = form.save()
        messages.success(request, f"{student.full_name} was added.")
        return redirect("student_detail", pk=student.pk)
    return render(request, "school/student_form.html", {"form": form, "title": "Add learner"})


@login_required
@permission_required("school.change_student", raise_exception=True)
def student_update(request, pk):
    student = get_object_or_404(Student, pk=pk)
    form = StudentForm(request.POST or None, instance=student)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Learner details saved.")
        return redirect("student_detail", pk=student.pk)
    return render(request, "school/student_form.html", {"form": form, "title": f"Edit {student.full_name}"})


@login_required
@permission_required("school.add_student", raise_exception=True)
def student_import(request):
    form = ImportForm(request.POST or None, request.FILES or None)
    result = None
    if request.method == "POST" and form.is_valid():
        created, updated, errors = import_students(form.cleaned_data["file"])
        result = {"created": created, "updated": updated, "errors": errors}
        if created or updated:
            messages.success(request, f"Import finished: {created} added, {updated} updated.")
    return render(request, "school/student_import.html", {"form": form, "result": result})


@login_required
def import_template(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="learners-template.csv"'
    response.write(
        "student_number,first_name,last_name,class,gender,guardian_name,guardian_phone,guardian_email\n"
        "2027-001,Lerato,Mokoena,Grade 1A,F,Palesa Mokoena,+266 5800 0000,\n"
    )
    return response
