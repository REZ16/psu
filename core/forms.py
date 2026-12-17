from django import forms


class BootstrapFormMixin:
    """Bootstrap classes, HTML5 upload hints and live-counter hooks (see static/js/app.js)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            w = field.widget
            if isinstance(w, forms.Select):
                cls = "form-select"
            elif isinstance(w, forms.CheckboxInput):
                cls = "form-check-input"
            else:
                cls = "form-control"
            w.attrs["class"] = f"{w.attrs.get('class', '')} {cls}".strip()
            if getattr(field, "max_length", None) and isinstance(w, (forms.TextInput, forms.Textarea, forms.URLInput)):
                w.attrs["data-counter"] = "1"
            if isinstance(field, forms.ImageField):
                w.attrs["accept"] = "image/jpeg,image/png,image/webp"
            if isinstance(field, forms.URLField):
                field.assume_scheme = "https"
