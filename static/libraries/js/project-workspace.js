document.addEventListener('DOMContentLoaded', () => {
    const studio = document.querySelector('[data-project-studio]');
    if (!studio) return;

    const sidebar = studio.querySelector('[data-project-sidebar]');
    const searchInputs = [...studio.querySelectorAll('[data-project-search]')];
    const cards = [...studio.querySelectorAll('[data-project-card]')];
    const filterButtons = [...studio.querySelectorAll('[data-project-filter]')];
    const noResults = studio.querySelector('[data-project-no-results]');
    const status = studio.querySelector('[data-project-status]');
    const mobileQuery = window.matchMedia('(max-width: 760px)');
    const requestedFilter = new URLSearchParams(window.location.search).get('filter');
    let activeFilter = requestedFilter === 'favorites' ? 'favorites' : 'all';
    let searchTerm = '';

    const setSidebarState = (open) => {
        const mobile = mobileQuery.matches;
        if (mobile) {
            studio.classList.toggle('is-sidebar-open', open);
        } else {
            studio.classList.toggle('is-sidebar-collapsed', !open);
            studio.classList.remove('is-sidebar-open');
        }

        studio.querySelectorAll('[data-sidebar-toggle]').forEach((button) => {
            const expanded = mobile ? open : !studio.classList.contains('is-sidebar-collapsed');
            const label = mobile
                ? (expanded ? 'Close project navigation' : 'Open project navigation')
                : (expanded ? 'Collapse sidebar' : 'Expand sidebar');
            button.setAttribute('aria-expanded', String(expanded));
            button.setAttribute('aria-label', label);
            button.title = label;
        });
    };

    studio.querySelectorAll('[data-sidebar-toggle]').forEach((button) => {
        button.addEventListener('click', () => {
            const isOpen = mobileQuery.matches
                ? studio.classList.contains('is-sidebar-open')
                : !studio.classList.contains('is-sidebar-collapsed');
            setSidebarState(!isOpen);
        });
    });

    mobileQuery.addEventListener('change', () => {
        setSidebarState(!mobileQuery.matches);
    });
    setSidebarState(!mobileQuery.matches);

    const applyFilters = () => {
        let visibleCount = 0;
        cards.forEach((card) => {
            const matchesSearch = card.dataset.search.toLocaleLowerCase().includes(searchTerm);
            const matchesFilter = activeFilter === 'all' || card.dataset.favorite === 'true';
            const visible = matchesSearch && matchesFilter;
            card.hidden = !visible;
            if (visible) visibleCount += 1;
        });

        if (noResults) noResults.hidden = visibleCount > 0;
        filterButtons.forEach((button) => {
            const selected = button.dataset.projectFilter === activeFilter;
            button.setAttribute('aria-pressed', String(selected));
            button.classList.toggle('is-active', selected);
        });
    };

    searchInputs.forEach((input) => {
        input.addEventListener('input', () => {
            searchTerm = input.value.trim().toLocaleLowerCase();
            searchInputs.forEach((otherInput) => {
                if (otherInput !== input) otherInput.value = input.value;
            });
            applyFilters();
        });
    });

    filterButtons.forEach((button) => {
        button.addEventListener('click', () => {
            activeFilter = button.dataset.projectFilter;
            applyFilters();
        });
    });

    document.addEventListener('keydown', (event) => {
        if (event.key === '/' && !['INPUT', 'TEXTAREA'].includes(event.target.tagName)) {
            event.preventDefault();
            searchInputs[0]?.focus();
        } else if (event.key === 'Escape' && mobileQuery.matches) {
            setSidebarState(false);
        }
    });

    studio.querySelectorAll('[data-project-create], [data-open-project]').forEach((link) => {
        link.addEventListener('click', () => {
            if (!status) return;
            status.hidden = false;
            status.textContent = link.hasAttribute('data-project-create')
                ? 'Opening project setup…'
                : 'Opening project canvas…';
            studio.setAttribute('aria-busy', 'true');
        });
    });

    applyFilters();
});
