export function initAccessibility() {
    const menuToggle = document.querySelector('.menu-toggle');
    const mobileMenu = document.querySelector('.mobile-menu');
    if (menuToggle && mobileMenu) {
        menuToggle.addEventListener('click', () => {
            const open = menuToggle.getAttribute('aria-expanded') === 'true';
            menuToggle.setAttribute('aria-expanded', String(!open));
            mobileMenu.hidden = open;
        });
    }

    const authTabs = [...document.querySelectorAll('[data-auth-tab]')];
    const authPanels = [...document.querySelectorAll('[data-auth-panel]')];
    if (!authTabs.length || !authPanels.length) return;

    const selectAuthMode = (mode, focus = false) => {
        authTabs.forEach((tab) => {
            const selected = tab.dataset.authTab === mode;
            tab.setAttribute('aria-selected', String(selected));
            tab.tabIndex = selected ? 0 : -1;
            if (selected && focus) tab.focus();
        });
        authPanels.forEach((panel) => {
            panel.hidden = panel.dataset.authPanel !== mode;
        });
    };

    authTabs.forEach((tab, index) => {
        tab.addEventListener('click', (event) => {
            event.preventDefault();
            selectAuthMode(tab.dataset.authTab);
        });
        tab.addEventListener('keydown', (event) => {
            let nextIndex;
            if (event.key === 'ArrowRight') nextIndex = (index + 1) % authTabs.length;
            if (event.key === 'ArrowLeft') nextIndex = (index - 1 + authTabs.length) % authTabs.length;
            if (event.key === 'Home') nextIndex = 0;
            if (event.key === 'End') nextIndex = authTabs.length - 1;
            if (event.key === ' ') {
                event.preventDefault();
                selectAuthMode(tab.dataset.authTab);
                return;
            }
            if (nextIndex === undefined) return;
            event.preventDefault();
            selectAuthMode(authTabs[nextIndex].dataset.authTab, true);
        });
    });
}
