from django import forms

from .models import Document
from .services import inspect_pdf


class PDFUploadFormMixin:
    page_count = None

    def clean_file(self):
        uploaded_file = self.cleaned_data['file']
        self.page_count = inspect_pdf(uploaded_file)
        return uploaded_file


class DocumentUploadForm(PDFUploadFormMixin, forms.Form):
    title = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Use the filename if left blank'}),
    )
    file = forms.FileField(
        widget=forms.FileInput(attrs={'accept': '.pdf,application/pdf'})
    )


class DocumentReplaceForm(PDFUploadFormMixin, forms.Form):
    file = forms.FileField(
        widget=forms.FileInput(attrs={'accept': '.pdf,application/pdf'})
    )


class DocumentRenameForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ['title']
        widgets = {
            'title': forms.TextInput(attrs={'autocomplete': 'off'}),
        }
