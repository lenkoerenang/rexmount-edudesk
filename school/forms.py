from django import forms

from .form_styles import apply_bootstrap
from .models import Student


class StudentForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = [
            "student_number",
            "first_name",
            "last_name",
            "gender",
            "date_of_birth",
            "classroom",
            "guardian_name",
            "guardian_phone",
            "guardian_email",
            "is_active",
        ]
        widgets = {"date_of_birth": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_bootstrap(self)


class ImportForm(forms.Form):
    file = forms.FileField(help_text="CSV or Excel (.xlsx) file")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_bootstrap(self)

    def clean_file(self):
        f = self.cleaned_data["file"]
        if not f.name.lower().endswith((".csv", ".xlsx")):
            raise forms.ValidationError("Upload a .csv or .xlsx file.")
        if f.size > 5 * 1024 * 1024:
            raise forms.ValidationError("The file is too large (max 5 MB).")
        return f
