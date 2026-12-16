from django import forms
from .models import Library


class LibraryForm(forms.ModelForm):
    class Meta:
        model = Library
        fields = ['name', 'description']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-input',
                'autocomplete': 'off',
                'placeholder': 'e.g. Cognitive Science',
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-input',
                'rows': 4,
                'placeholder': 'What is this project for?',
            }),
        }
