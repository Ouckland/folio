document.addEventListener('DOMContentLoaded', () => {
    const form = document.querySelector('[data-document-upload-form]');
    if (!form) return;

    const progress = form.querySelector('[data-upload-progress]');
    const status = form.querySelector('[data-upload-status]');
    const submit = form.querySelector('button[type="submit"]');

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
        status.textContent = 'Uploading and checking your PDF…';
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
            status.textContent = messages.join(' ') || 'Upload failed. Please check the PDF and try again.';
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
