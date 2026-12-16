document.addEventListener('DOMContentLoaded', () => {
    const form = document.querySelector('[data-document-upload-form]');
    if (!form) return;

    const progress = form.querySelector('[data-upload-progress]');
    const status = form.querySelector('[data-upload-status]');
    const fileStatus = form.querySelector('[data-upload-file-status]');
    const fileInput = form.querySelector('input[type="file"]');
    const dropzone = form.querySelector('[data-upload-dropzone]');
    const fileName = form.querySelector('[data-upload-file-name]');
    const submit = form.querySelector('button[type="submit"]');

    const formatFileSize = (size) => {
        if (size < 1024 * 1024) return `${Math.max(1, Math.round(size / 1024))} KB`;
        return `${(size / (1024 * 1024)).toFixed(1)} MB`;
    };

    const showFile = (file) => {
        fileName.textContent = file ? `${file.name} · ${formatFileSize(file.size)}` : 'No file selected';
        fileStatus.textContent = '';
        fileStatus.classList.remove('upload-status-error');
        dropzone.classList.remove('is-invalid');
    };

    const isSupported = (file) => /\.(pdf|png|jpe?g|webp|docx|pptx)$/i.test(file.name);

    fileInput.addEventListener('change', () => showFile(fileInput.files[0]));

    dropzone.addEventListener('dragenter', (event) => {
        event.preventDefault();
        dropzone.classList.add('is-dragging');
    });
    dropzone.addEventListener('dragover', (event) => {
        event.preventDefault();
        event.dataTransfer.dropEffect = 'copy';
        dropzone.classList.add('is-dragging');
    });
    dropzone.addEventListener('dragleave', (event) => {
        if (!event.relatedTarget || !dropzone.contains(event.relatedTarget)) {
            dropzone.classList.remove('is-dragging');
        }
    });
    dropzone.addEventListener('drop', (event) => {
        event.preventDefault();
        dropzone.classList.remove('is-dragging');

        if (event.dataTransfer.files.length > 1) {
            fileInput.value = '';
            showFile(null);
            fileStatus.textContent = 'Drop one file at a time.';
            fileStatus.classList.add('upload-status-error');
            dropzone.classList.add('is-invalid');
            return;
        }

        const [file] = event.dataTransfer.files;
        if (!file) return;
        if (!isSupported(file)) {
            fileInput.value = '';
            showFile(null);
            fileStatus.textContent = 'Choose a supported document or image file.';
            fileStatus.classList.add('upload-status-error');
            dropzone.classList.add('is-invalid');
            return;
        }

        const transfer = new DataTransfer();
        transfer.items.add(file);
        fileInput.files = transfer.files;
        showFile(file);
    });

    form.addEventListener('submit', (event) => {
        event.preventDefault();
        if (!form.reportValidity()) return;

        const request = new XMLHttpRequest();
        request.open(form.method, form.action);
        request.setRequestHeader('X-Requested-With', 'XMLHttpRequest');
        request.setRequestHeader('Accept', 'application/json');
        progress.hidden = false;
        progress.value = 0;
        status.classList.remove('upload-status-error');
        status.textContent = 'Uploading and checking your file…';
        submit.disabled = true;

        request.upload.addEventListener('progress', (progressEvent) => {
            if (!progressEvent.lengthComputable) return;
            progress.value = Math.round((progressEvent.loaded / progressEvent.total) * 100);
        });

        request.addEventListener('load', () => {
            let result;
            try {
                result = JSON.parse(request.responseText);
            } catch {
                status.textContent = 'The server returned an unreadable response. Please try again.';
                submit.disabled = false;
                progress.hidden = true;
                return;
            }

            if (request.status >= 200 && request.status < 300 && result.success) {
                status.textContent = 'Upload complete. Opening your documents…';
                window.location.assign(result.redirect_url);
                return;
            }

            const messages = Object.values(result.errors || {})
                .flatMap((errors) => errors.map((error) => error.message));
            status.textContent = messages.join(' ') || 'Upload failed. Check the file and try again.';
            status.classList.add('upload-status-error');
            submit.disabled = false;
            progress.hidden = true;
        });

        request.addEventListener('error', () => {
            status.textContent = 'A network error interrupted the upload. Please try again.';
            status.classList.add('upload-status-error');
            submit.disabled = false;
            progress.hidden = true;
        });

        request.send(new FormData(form));
    });
});
