from django import forms
from .models import Library


class LibraryForm(forms.ModelForm):
    class Meta:
        model = Library
        fields = ['name', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'e.g. Cognitive Science'}),
            'description': forms.Textarea(attrs={'rows': 4, 'placeholder': 'What is this library for?'}),
        }
