from django import forms

from school.form_styles import apply_bootstrap
from school.models import Student, Term

from .models import Payment


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["student", "term", "amount", "paid_on", "method", "reference", "notes"]
        labels = {"student": "Learner", "paid_on": "Date paid"}
        widgets = {"paid_on": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = Student.objects.filter(is_active=True).select_related("classroom__grade")
        self.fields["term"].queryset = Term.objects.select_related("year").order_by("-year__start_date", "-number")
        current = Term.current()
        if current and not self.initial.get("term"):
            self.initial["term"] = current.pk
        apply_bootstrap(self)

    def clean(self):
        cleaned = super().clean()
        method = cleaned.get("method")
        if method in (Payment.MPESA, Payment.ECOCASH, Payment.BANK) and not cleaned.get("reference"):
            self.add_error("reference", "Enter the transaction reference for mobile money or bank payments.")
        return cleaned
