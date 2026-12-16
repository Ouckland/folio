document.addEventListener('DOMContentLoaded', () => {
    const shell = document.querySelector('[data-product-shell]');
    if (!shell) return;

    const collapseButton = shell.querySelector('[data-product-sidebar-collapse]');
    const openButton = shell.querySelector('[data-product-sidebar-open]');
    const closeButton = shell.querySelector('[data-product-sidebar-close]');
    const firstSidebarLink = shell.querySelector('.product-sidebar-create');

    collapseButton?.addEventListener('click', () => {
        const collapsed = shell.classList.toggle('is-sidebar-collapsed');
        collapseButton.setAttribute('aria-expanded', String(!collapsed));
        collapseButton.setAttribute('aria-label', collapsed ? 'Expand sidebar' : 'Collapse sidebar');
        collapseButton.title = collapsed ? 'Expand sidebar' : 'Collapse sidebar';
    });

    const setMobileSidebarOpen = (open) => {
        shell.classList.toggle('is-sidebar-open', open);
        openButton?.setAttribute('aria-expanded', String(open));
        if (open) firstSidebarLink?.focus();
    };

    openButton?.addEventListener('click', () => setMobileSidebarOpen(true));
    closeButton?.addEventListener('click', () => {
        setMobileSidebarOpen(false);
        openButton?.focus();
    });
    shell.querySelectorAll('.product-sidebar a').forEach((link) => {
        link.addEventListener('click', () => setMobileSidebarOpen(false));
    });
    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && shell.classList.contains('is-sidebar-open')) {
            setMobileSidebarOpen(false);
            openButton?.focus();
        }
    });
});
