from django import forms
from django.utils import timezone

from school.form_styles import apply_bootstrap
from school.models import Term

from .models import Assessment, Homework


class AssessmentForm(forms.ModelForm):
    class Meta:
        model = Assessment
        fields = ["subject", "term", "title", "max_mark", "date"]
        widgets = {"date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}

    def __init__(self, *args, subjects=None, **kwargs):
        super().__init__(*args, **kwargs)
        if subjects is not None:
            self.fields["subject"].queryset = subjects
        self.fields["term"].queryset = Term.objects.select_related("year").order_by("-year__start_date", "-number")
        current = Term.current()
        if current and not self.initial.get("term"):
            self.initial["term"] = current.pk
        self.fields["title"].widget.attrs["placeholder"] = "e.g. Maths test 1"
        apply_bootstrap(self)


class HomeworkForm(forms.ModelForm):
    class Meta:
        model = Homework
        fields = ["subject", "title", "instructions", "due_date"]
        labels = {"title": "Assignment"}
        widgets = {
            "due_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "instructions": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, subjects=None, **kwargs):
        super().__init__(*args, **kwargs)
        if subjects is not None:
            self.fields["subject"].queryset = subjects
        self.fields["title"].widget.attrs["placeholder"] = "e.g. Read pages 12–15 and answer questions 1–5"
        apply_bootstrap(self)

    def clean_due_date(self):
        due = self.cleaned_data["due_date"]
        if due < timezone.localdate():
            raise forms.ValidationError("The due date can't be in the past.")
        return due
