document.addEventListener('DOMContentLoaded', () => {
    const body = document.body;
    const toggles = [...document.querySelectorAll('[data-theme-toggle]')];
    const statuses = [...document.querySelectorAll('[data-theme-status]')];
    const csrfInput = document.querySelector('input[name="csrfmiddlewaretoken"]');
    let updateInProgress = false;

    const applyTheme = (theme) => {
        body.dataset.theme = theme;
        const nextTheme = theme === 'dark' ? 'light' : 'dark';
        toggles.forEach((toggle) => {
            const label = toggle.querySelector('[data-theme-label]');
            const icon = toggle.querySelector('[data-theme-icon]');
            toggle.setAttribute('aria-label', `Switch to ${nextTheme} theme`);
            toggle.title = `Switch to ${nextTheme} theme`;
            toggle.setAttribute('aria-pressed', String(theme === 'light'));
            if (label) label.textContent = nextTheme === 'light' ? 'Light appearance' : 'Dark appearance';
            if (icon) icon.dataset.theme = theme;
        });
        window.dispatchEvent(new CustomEvent('folio:themechange', { detail: { theme } }));
    };

    const setStatus = (message) => statuses.forEach((status) => {
        status.textContent = message;
    });

    toggles.forEach((toggle) => {
        toggle.addEventListener('click', async () => {
            if (updateInProgress) return;
            updateInProgress = true;
            const savedTheme = body.dataset.theme === 'light' ? 'light' : 'dark';
            const requestedTheme = savedTheme === 'dark' ? 'light' : 'dark';
            toggles.forEach((button) => { button.disabled = true; });
            setStatus('');
            applyTheme(requestedTheme);

            try {
                const response = await fetch(body.dataset.themeUrl, {
                    method: 'POST',
                    credentials: 'same-origin',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': csrfInput?.value || readCookie('csrftoken'),
                    },
                    body: JSON.stringify({ theme: requestedTheme }),
                });
                let result;
                try {
                    result = await response.json();
                } catch {
                    throw new Error('The server returned an unreadable response.');
                }
                if (!response.ok || result.theme !== requestedTheme) {
                    throw new Error(result.error || 'The theme preference was not saved.');
                }
                if (window.parent !== window) {
                    window.parent.postMessage({type: 'folio:theme', theme: requestedTheme}, window.location.origin);
                }
                setStatus(`${requestedTheme} appearance saved to your account.`);
            } catch (error) {
                applyTheme(savedTheme);
                setStatus(`Appearance not saved. Reverted to ${savedTheme}. ${error.message}`);
            } finally {
                toggles.forEach((button) => { button.disabled = false; });
                updateInProgress = false;
            }
        });
    });

    window.addEventListener('message', (event) => {
        if (event.origin !== window.location.origin || event.data?.type !== 'folio:theme') return;
        if (!['dark', 'light'].includes(event.data.theme)) return;
        applyTheme(event.data.theme);
    });

    function readCookie(name) {
        const prefix = `${name}=`;
        const cookie = document.cookie.split('; ').find((value) => value.startsWith(prefix));
        return cookie ? decodeURIComponent(cookie.slice(prefix.length)) : '';
    }
});
