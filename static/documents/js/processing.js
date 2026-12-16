document.addEventListener('DOMContentLoaded', () => {
    const csrfToken = document.querySelector('[name="csrfmiddlewaretoken"]')?.value || '';

    const showRetryButton = (statusNode) => {
        if (statusNode.parentElement.querySelector('[data-retry-processing]')) return;
        const button = document.createElement('button');
        button.className = 'quiet-button';
        button.type = 'button';
        button.dataset.retryProcessing = '';
        button.textContent = 'Retry preview';
        statusNode.after(button);
    };

    const poll = async (statusNode) => {
        let attempts = 0;
        while (attempts < 120) {
            attempts += 1;
            let response;
            try {
                response = await fetch(statusNode.dataset.statusUrl, {
                    credentials: 'same-origin',
                    headers: {Accept: 'application/json'},
                });
            } catch (error) {
                statusNode.textContent = `Could not check preview status: ${error.message}`;
                return;
            }
            if (!response.ok) {
                statusNode.textContent = `Could not check preview status (${response.status}).`;
                return;
            }
            const result = await response.json();
            statusNode.textContent = result.status;
            if (result.status === 'failed') {
                statusNode.textContent = `Failed · ${result.error}`;
                showRetryButton(statusNode);
                return;
            }
            if (result.status === 'completed' && result.preview_ready) {
                window.location.reload();
                return;
            }
            await new Promise((resolve) => window.setTimeout(resolve, 5000));
        }
    };

    const officePanel = document.querySelector('[data-office-processing]');
    if (officePanel) {
        const message = officePanel.querySelector('[data-office-processing-message]');
        const retryButton = officePanel.querySelector('[data-retry-office-processing]');
        const pollOffice = async () => {
            while (true) {
                let response;
                try {
                    response = await fetch(officePanel.dataset.statusUrl, {
                        credentials: 'same-origin',
                        headers: {Accept: 'application/json'},
                    });
                } catch (error) {
                    message.textContent = `Could not check preview status: ${error.message}`;
                    return;
                }
                if (!response.ok) {
                    message.textContent = `Could not check preview status (${response.status}).`;
                    return;
                }
                const result = await response.json();
                message.textContent = result.error
                    ? `${result.status} · ${result.error}`
                    : result.status;
                if (result.status === 'failed') {
                    if (!officePanel.querySelector('[data-retry-office-processing]')) {
                        const button = document.createElement('button');
                        button.className = 'reader-control';
                        button.type = 'button';
                        button.dataset.retryOfficeProcessing = '';
                        button.textContent = 'Retry preview';
                        message.after(button);
                    }
                    return;
                }
                if (result.preview_ready) {
                    window.location.reload();
                    return;
                }
                await new Promise((resolve) => window.setTimeout(resolve, 5000));
            }
        };

        if (!retryButton) pollOffice();

        officePanel.addEventListener('click', async (event) => {
            const button = event.target.closest('[data-retry-office-processing]');
            if (!button) return;
            button.disabled = true;
            try {
                const response = await fetch(officePanel.dataset.retryUrl, {
                    method: 'POST',
                    credentials: 'same-origin',
                    headers: {'X-CSRFToken': csrfToken, Accept: 'application/json'},
                });
                const result = await response.json();
                if (!response.ok || !result.queued) {
                    throw new Error(result.error || 'Could not retry the preview.');
                }
                message.textContent = result.status;
                button.remove();
                pollOffice();
            } catch (error) {
                message.textContent = error.message || 'Could not retry the preview.';
                button.disabled = false;
            }
        });
    }

    document.querySelectorAll('[data-document-processing]').forEach((statusNode) => {
        if (statusNode.textContent.toLowerCase().includes('pending')
            || statusNode.textContent.toLowerCase().includes('processing')) {
            poll(statusNode);
        }
    });

    document.addEventListener('click', async (event) => {
        const button = event.target.closest('[data-retry-processing]');
        if (!button) return;
        const statusNode = button.parentElement.querySelector('[data-document-processing]');
        if (!statusNode) return;
        button.disabled = true;
        try {
            const response = await fetch(statusNode.dataset.retryUrl, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {'X-CSRFToken': csrfToken, Accept: 'application/json'},
            });
            const result = await response.json();
            if (!response.ok || !result.queued) {
                throw new Error(result.error || 'Could not retry the preview.');
            }
            statusNode.textContent = result.status;
            button.remove();
            poll(statusNode);
        } catch (error) {
            statusNode.textContent = error.message || 'Could not retry the preview.';
            button.disabled = false;
        }
    });
});
