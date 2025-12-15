from django import forms

class CsvUploadForm(forms.Form):
    file = forms.FileField(label="Select CSV file")
    model_type = forms.ChoiceField(
        choices=[
            ("package", "Packages"),
            ("order", "Orders"),
        ]
    )
