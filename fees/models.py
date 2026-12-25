from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils import timezone

from school.models import Grade, Student, Term


class FeeItem(models.Model):
    """An amount every learner in a grade is charged for a term, e.g. Tuition M1,200."""

    grade = models.ForeignKey(Grade, on_delete=models.CASCADE, related_name="fee_items")
    term = models.ForeignKey(Term, on_delete=models.CASCADE, related_name="fee_items")
    description = models.CharField(max_length=100, default="Tuition")
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])

    class Meta:
        ordering = ["term__year__start_date", "term__number", "grade__order", "description"]
        unique_together = [("grade", "term", "description")]

    def __str__(self):
        return f"{self.grade} · {self.term} · {self.description}: {self.amount}"


class Payment(models.Model):
    CASH = "cash"
    MPESA = "mpesa"
    ECOCASH = "ecocash"
    BANK = "bank"
    METHOD_CHOICES = [
        (CASH, "Cash"),
        (MPESA, "M-Pesa"),
        (ECOCASH, "EcoCash"),
        (BANK, "Bank deposit / transfer"),
    ]

    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="payments")
    term = models.ForeignKey(Term, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    paid_on = models.DateField(default=timezone.localdate)
    method = models.CharField(max_length=10, choices=METHOD_CHOICES, default=CASH)
    reference = models.CharField(max_length=100, blank=True, help_text="M-Pesa/EcoCash code or bank reference")
    notes = models.CharField(max_length=255, blank=True)
    receipt_number = models.CharField(max_length=30, unique=True, blank=True, editable=False)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="payments_recorded"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-paid_on", "-created_at"]

    def __str__(self):
        return f"{self.receipt_number or 'unsaved'} · {self.student.full_name} · {self.amount}"

    def save(self, *args, **kwargs):
        with transaction.atomic():
            super().save(*args, **kwargs)
            if not self.receipt_number:
                self.receipt_number = f"RCP-{self.paid_on.year}-{self.pk:05d}"
                super().save(update_fields=["receipt_number"])
