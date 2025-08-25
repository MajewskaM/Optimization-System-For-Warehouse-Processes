from django import forms

class PlanUploadForm(forms.Form):
    config = forms.FileField(help_text="JSON config")
    image = forms.ImageField(help_text="Warehouse plan image (PNG/JPG)")
    # optional: existing mapping to continue editing
    mapping = forms.FileField(required=False, help_text="Existing node mapping JSON")
