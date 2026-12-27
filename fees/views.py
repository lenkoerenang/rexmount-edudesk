import csv
from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import Count, Sum
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from school.models import AcademicYear, ClassRoom, Student, Term

from .forms import PaymentForm
from .models import Payment
from .services import ZERO, balances_for, term_totals


def _parse_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


@login_required
def dashboard(request):
    if not request.user.has_perm("fees.view_payment"):
        if request.user.has_perm("academics.view_assessment"):
            return redirect("my_classes")
        raise PermissionDenied
    term = Term.current()
    year = AcademicYear.current()
    students = list(Student.objects.filter(is_active=True).select_related("classroom__grade"))
    expected = collected = ZERO
    if term:
        expected, collected = term_totals(students, term)
    balances = balances_for(students, year)
    owing = [b for b in balances.values() if b[2] > 0]
    by_method = (
        Payment.objects.filter(term=term).values("method").annotate(total=Sum("amount"), n=Count("id")).order_by("-total")
        if term
        else []
    )
    method_names = dict(Payment.METHOD_CHOICES)
    context = {
        "term": term,
        "year": year,
        "learners": len(students),
        "expected": expected,
        "collected": collected,
        "outstanding_term": expected - collected,
        "rate": round(collected / expected * 100) if expected else 0,
        "owing_count": len(owing),
        "owing_total": sum((b[2] for b in owing), ZERO),
        "by_method": [{"name": method_names.get(m["method"], m["method"]), **m} for m in by_method],
        "recent": Payment.objects.select_related("student", "term")[:8],
    }
    return render(request, "fees/dashboard.html", context)


@login_required
@permission_required("fees.add_payment", raise_exception=True)
def payment_create(request, student_pk=None):
    initial = {}
    student = None
    if student_pk:
        student = get_object_or_404(Student, pk=student_pk)
        initial["student"] = student.pk
    form = PaymentForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        payment = form.save(commit=False)
        payment.recorded_by = request.user
        payment.save()
        messages.success(request, f"Payment recorded. Receipt {payment.receipt_number}.")
        return redirect("receipt", pk=payment.pk)
    return render(request, "fees/payment_form.html", {"form": form, "student": student})


@login_required
@permission_required("fees.view_payment", raise_exception=True)
def receipt(request, pk):
    payment = get_object_or_404(
        Payment.objects.select_related("student__classroom__grade", "term__year", "recorded_by"), pk=pk
    )
    balances = balances_for([payment.student], payment.term.year)
    return render(request, "fees/receipt.html", {"p": payment, "balance": balances[payment.student.pk][2]})


@login_required
@permission_required("fees.view_payment", raise_exception=True)
def payment_list(request):
    payments = Payment.objects.select_related("student__classroom__grade", "term", "recorded_by")
    start = _parse_date(request.GET.get("start"))
    end = _parse_date(request.GET.get("end"))
    method = request.GET.get("method", "")
    if start:
        payments = payments.filter(paid_on__gte=start)
    if end:
        payments = payments.filter(paid_on__lte=end)
    if method:
        payments = payments.filter(method=method)
    total = payments.aggregate(t=Sum("amount"))["t"] or ZERO

    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="payments.csv"'
        w = csv.writer(response)
        w.writerow(["Receipt", "Date", "Student number", "Learner", "Class", "Term", "Method", "Reference", "Amount"])
        for p in payments:
            w.writerow([
                p.receipt_number, p.paid_on.isoformat(), p.student.student_number, p.student.full_name,
                str(p.student.classroom), str(p.term), p.get_method_display(), p.reference, f"{p.amount:.2f}",
            ])
        return response

    return render(
        request,
        "fees/payment_list.html",
        {
            "payments": payments[:500],
            "total": total,
            "count": payments.count(),
            "start": request.GET.get("start", ""),
            "end": request.GET.get("end", ""),
            "method": method,
            "methods": Payment.METHOD_CHOICES,
        },
    )


@login_required
@permission_required("fees.view_payment", raise_exception=True)
def arrears(request):
    year = AcademicYear.current()
    class_id = request.GET.get("class", "")
    students = Student.objects.filter(is_active=True).select_related("classroom__grade")
    if class_id:
        students = students.filter(classroom_id=class_id)
    students = list(students)
    balances = balances_for(students, year)
    rows = sorted(
        [(s, *balances[s.pk]) for s in students if balances[s.pk][2] > 0],
        key=lambda r: (r[0].classroom.grade.order, r[0].classroom.stream, -r[3]),
    )
    total = sum((r[3] for r in rows), ZERO)

    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="arrears.csv"'
        w = csv.writer(response)
        w.writerow(["Student number", "Learner", "Class", "Guardian", "Guardian phone", "Charged", "Paid", "Balance"])
        for s, charged, paid, bal in rows:
            w.writerow([s.student_number, s.full_name, str(s.classroom), s.guardian_name, s.guardian_phone,
                        f"{charged:.2f}", f"{paid:.2f}", f"{bal:.2f}"])
        return response

    return render(
        request,
        "fees/arrears.html",
        {"rows": rows, "total": total, "year": year, "classes": ClassRoom.objects.select_related("grade"),
         "class_id": class_id},
    )
