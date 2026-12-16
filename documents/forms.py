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
        widget=forms.FileInput(attrs={
            'accept': '.pdf,application/pdf',
            'class': 'upload-file-input visually-hidden',
            'aria-describedby': 'upload-file-hint upload-file-status',
        })
    )


class DocumentReplaceForm(PDFUploadFormMixin, forms.Form):
    file = forms.FileField(
        widget=forms.FileInput(attrs={
            'accept': '.pdf,application/pdf',
            'class': 'upload-file-input visually-hidden',
        })
    )


class DocumentRenameForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ['title']
        widgets = {
            'title': forms.TextInput(attrs={'autocomplete': 'off'}),
        }
