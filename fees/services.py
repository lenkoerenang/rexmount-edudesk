"""Balance calculations.

A learner is charged the fee items of their grade for every *billable* term of a
year: terms that have started, plus the term marked as current. Payments are
recorded against a term. Balance = charged - paid (negative = credit).
"""

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone

from school.models import Term

from .models import FeeItem, Payment

ZERO = Decimal("0.00")


def billable_terms(year):
    if year is None:
        return Term.objects.none()
    today = timezone.localdate()
    return year.terms.filter(Q(start_date__lte=today) | Q(is_current=True)).order_by("number")


@dataclass
class TermLine:
    term: Term
    charged: Decimal = ZERO
    paid: Decimal = ZERO
    items: list = field(default_factory=list)

    @property
    def balance(self):
        return self.charged - self.paid


@dataclass
class Statement:
    lines: list

    @property
    def charged(self):
        return sum((l.charged for l in self.lines), ZERO)

    @property
    def paid(self):
        return sum((l.paid for l in self.lines), ZERO)

    @property
    def balance(self):
        return self.charged - self.paid


def student_statement(student, year):
    terms = list(billable_terms(year))
    items = FeeItem.objects.filter(grade=student.classroom.grade, term__in=terms)
    paid = dict(
        Payment.objects.filter(student=student, term__in=terms)
        .values_list("term")
        .annotate(total=Sum("amount"))
    )
    lines = []
    for term in terms:
        term_items = [i for i in items if i.term_id == term.pk]
        lines.append(
            TermLine(
                term=term,
                charged=sum((i.amount for i in term_items), ZERO),
                paid=paid.get(term.pk, ZERO),
                items=term_items,
            )
        )
    return Statement(lines=lines)


def balances_for(students, year):
    """Return {student_id: (charged, paid, balance)} for many learners in 3 queries."""
    students = list(students)
    terms = list(billable_terms(year))
    fee_by_grade = defaultdict(lambda: ZERO)
    for grade_id, total in (
        FeeItem.objects.filter(term__in=terms).values_list("grade").annotate(total=Sum("amount"))
    ):
        fee_by_grade[grade_id] = total
    paid_by_student = dict(
        Payment.objects.filter(term__in=terms, student__in=students)
        .values_list("student")
        .annotate(total=Sum("amount"))
    )
    result = {}
    for s in students:
        charged = fee_by_grade[s.classroom.grade_id]
        paid = paid_by_student.get(s.pk, ZERO)
        result[s.pk] = (charged, paid, charged - paid)
    return result


def term_totals(students, term):
    """Expected and collected for one term across the given learners."""
    students = list(students)
    fee_by_grade = dict(
        FeeItem.objects.filter(term=term).values_list("grade").annotate(total=Sum("amount"))
    )
    expected = sum((fee_by_grade.get(s.classroom.grade_id, ZERO) for s in students), ZERO)
    collected = Payment.objects.filter(term=term).aggregate(t=Sum("amount"))["t"] or ZERO
    return expected, collected
