import warnings
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, ImageOps
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .models import Document


@dataclass(frozen=True)
class UploadInspection:
    document_type: str
    mime_type: str
    page_count: int | None = None
    width: int | None = None
    height: int | None = None


class PDFDocumentHandler:
    extensions = {'.pdf'}
    mime_type = 'application/pdf'

    @classmethod
    def inspect(cls, uploaded_file):
        if not uploaded_file.name.lower().endswith('.pdf'):
            raise ValidationError('Choose a file with a .pdf extension.')
        _validate_size(uploaded_file, settings.MAX_PDF_UPLOAD_SIZE_MB)
        try:
            uploaded_file.seek(0)
            if b'%PDF-' not in uploaded_file.read(1024):
                raise ValidationError('The selected file is not a PDF.')
            uploaded_file.seek(0)
            reader = PdfReader(uploaded_file, strict=True)
            if reader.is_encrypted:
                raise ValidationError(
                    'Password-protected PDFs are not supported. Remove the password and try again.'
                )
            page_count = len(reader.pages)
        except ValidationError:
            raise
        except (PdfReadError, OSError, ValueError, EOFError) as error:
            raise ValidationError('The PDF is damaged or could not be read.') from error
        finally:
            uploaded_file.seek(0)
        if page_count == 0:
            raise ValidationError('The PDF must contain at least one page.')
        return UploadInspection(Document.Type.PDF, cls.mime_type, page_count=page_count)


class ImageDocumentHandler:
    extensions = {'.png', '.jpg', '.jpeg', '.webp'}
    format_mime_types = {
        'PNG': 'image/png',
        'JPEG': 'image/jpeg',
        'WEBP': 'image/webp',
    }

    @classmethod
    def inspect(cls, uploaded_file):
        suffix = _suffix(uploaded_file.name)
        if suffix not in cls.extensions:
            raise ValidationError('Choose a PNG, JPG, JPEG, or WEBP image.')
        _validate_size(uploaded_file, settings.MAX_IMAGE_UPLOAD_SIZE_MB)
        try:
            uploaded_file.seek(0)
            with warnings.catch_warnings():
                warnings.simplefilter('error', Image.DecompressionBombWarning)
                with Image.open(uploaded_file) as image:
                    image_format = image.format
                    width, height = image.size
                    image.verify()
            expected_format = {
                '.png': 'PNG',
                '.jpg': 'JPEG',
                '.jpeg': 'JPEG',
                '.webp': 'WEBP',
            }[suffix]
            mime_type = cls.format_mime_types.get(image_format or '')
            if image_format != expected_format or mime_type is None:
                raise ValidationError('The image content does not match its file extension.')
            if (
                width < 1
                or height < 1
                or width > settings.MAX_IMAGE_DIMENSION
                or height > settings.MAX_IMAGE_DIMENSION
                or width * height > settings.MAX_IMAGE_PIXELS
            ):
                raise ValidationError(
                    'The image dimensions exceed the supported size '
                    f'({settings.MAX_IMAGE_DIMENSION}px per side and '
                    f'{settings.MAX_IMAGE_PIXELS:,} pixels total).'
                )
        except ValidationError:
            raise
        except (
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
            OSError,
            SyntaxError,
            ValueError,
        ) as error:
            raise ValidationError('The selected image is damaged or could not be read.') from error
        finally:
            uploaded_file.seek(0)
        return UploadInspection(
            Document.Type.IMAGE,
            mime_type,
            width=width,
            height=height,
        )

    @classmethod
    def create_thumbnail(cls, uploaded_file):
        try:
            uploaded_file.seek(0)
            with warnings.catch_warnings():
                warnings.simplefilter('error', Image.DecompressionBombWarning)
                with Image.open(uploaded_file) as source:
                    image = ImageOps.exif_transpose(source)
                    image.thumbnail(
                        (settings.IMAGE_THUMBNAIL_SIZE, settings.IMAGE_THUMBNAIL_SIZE),
                        Image.Resampling.LANCZOS,
                    )
                    if image.mode not in {'RGB', 'RGBA'}:
                        image = image.convert('RGBA' if 'transparency' in image.info else 'RGB')
                    from io import BytesIO

                    output = BytesIO()
                    image.save(output, format='WEBP', quality=82, method=5)
                    return output.getvalue()
        except (
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
            OSError,
            SyntaxError,
            ValueError,
        ) as error:
            raise ValidationError('The image preview could not be generated.') from error
        finally:
            uploaded_file.seek(0)


class OfficeDocumentHandler:
    office_parts = {
        Document.Type.DOCX: ('word/document.xml', b'wordprocessingml.document.main+xml'),
        Document.Type.PPTX: ('ppt/presentation.xml', b'presentationml.presentation.main+xml'),
    }
    extensions = {
        '.docx': Document.Type.DOCX,
        '.pptx': Document.Type.PPTX,
    }
    max_entries = 5000
    max_uncompressed_size = 150 * 1024 * 1024
    max_entry_size = 50 * 1024 * 1024
    max_compression_ratio = 1000

    @classmethod
    def inspect(cls, uploaded_file):
        suffix = _suffix(uploaded_file.name)
        document_type = cls.extensions.get(suffix)
        if document_type is None:
            raise ValidationError('Choose a DOCX Word document or PPTX presentation.')
        _validate_size(uploaded_file, settings.MAX_OFFICE_UPLOAD_SIZE_MB)
        try:
            uploaded_file.seek(0)
            with zipfile.ZipFile(uploaded_file) as archive:
                members = archive.infolist()
                if not members or len(members) > cls.max_entries:
                    raise ValidationError('The Office document contains too many archive entries.')
                total_size = 0
                names = set()
                for member in members:
                    path = PurePosixPath(member.filename)
                    if (
                        path.is_absolute()
                        or '..' in path.parts
                        or '\\' in member.filename
                        or member.flag_bits & 1
                    ):
                        raise ValidationError('The Office document archive is unsafe.')
                    if member.file_size > cls.max_entry_size:
                        raise ValidationError('The Office document contains an oversized part.')
                    if member.compress_size and member.file_size / member.compress_size > cls.max_compression_ratio:
                        raise ValidationError('The Office document has an unsafe compression ratio.')
                    total_size += member.file_size
                    names.add(member.filename)
                if total_size > cls.max_uncompressed_size:
                    raise ValidationError('The Office document expands beyond the supported size.')
                required_part, expected_content_type = cls.office_parts[document_type]
                if '[Content_Types].xml' not in names or required_part not in names:
                    raise ValidationError('The file is not a valid Office document.')
                content_types = archive.read('[Content_Types].xml')
                if expected_content_type not in content_types:
                    raise ValidationError('The Office file content does not match its extension.')
                if archive.testzip() is not None:
                    raise ValidationError('The Office document archive is damaged.')
        except ValidationError:
            raise
        except (OSError, RuntimeError, zipfile.BadZipFile, zipfile.LargeZipFile) as error:
            raise ValidationError('The Office document is damaged or could not be read.') from error
        finally:
            uploaded_file.seek(0)
        mime_type = (
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            if document_type == Document.Type.DOCX
            else 'application/vnd.openxmlformats-officedocument.presentationml.presentation'
        )
        return UploadInspection(document_type, mime_type)


def _suffix(filename):
    return PurePosixPath(filename.replace('\\', '/')).suffix.lower()


def _validate_size(uploaded_file, maximum_mb):
    if uploaded_file.size > maximum_mb * 1024 * 1024:
        raise ValidationError(f'The file must be no larger than {maximum_mb} MB.')


def inspect_upload(uploaded_file):
    suffix = _suffix(uploaded_file.name)
    if suffix in PDFDocumentHandler.extensions:
        return PDFDocumentHandler.inspect(uploaded_file)
    if suffix in ImageDocumentHandler.extensions:
        return ImageDocumentHandler.inspect(uploaded_file)
    if suffix in OfficeDocumentHandler.extensions:
        return OfficeDocumentHandler.inspect(uploaded_file)
    raise ValidationError('Supported files are PDF, PNG, JPG, JPEG, WEBP, DOCX, and PPTX.')
