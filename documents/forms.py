from django import forms

from .models import Document
from .handlers import inspect_upload


ACCEPTED_DOCUMENTS = (
    '.pdf,.png,.jpg,.jpeg,.webp,.docx,.pptx,'
    'application/pdf,image/png,image/jpeg,image/webp,'
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document,'
    'application/vnd.openxmlformats-officedocument.presentationml.presentation'
)


class DocumentUploadFormMixin:
    inspection = None

    def clean_file(self):
        uploaded_file = self.cleaned_data['file']
        self.inspection = inspect_upload(uploaded_file)
        return uploaded_file


class DocumentUploadForm(DocumentUploadFormMixin, forms.Form):
    title = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Use the filename if left blank'}),
    )
    file = forms.FileField(
        widget=forms.FileInput(attrs={
            'accept': ACCEPTED_DOCUMENTS,
            'class': 'upload-file-input visually-hidden',
            'aria-describedby': 'upload-file-hint upload-file-status',
        })
    )


class DocumentReplaceForm(DocumentUploadFormMixin, forms.Form):
    file = forms.FileField(
        widget=forms.FileInput(attrs={
            'accept': ACCEPTED_DOCUMENTS,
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
