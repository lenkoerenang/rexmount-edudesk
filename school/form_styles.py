from django import forms


def apply_bootstrap(form):
    """Add Bootstrap classes to every widget of a form."""
    for field in form.fields.values():
        w = field.widget
        if isinstance(w, forms.CheckboxInput):
            css = "form-check-input"
        elif isinstance(w, (forms.Select, forms.SelectMultiple)):
            css = "form-select"
        else:
            css = "form-control"
        w.attrs["class"] = (w.attrs.get("class", "") + " " + css).strip()
