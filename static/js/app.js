document.documentElement.classList.add('motion-ready');

const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

function setRevealVisibility() {
    const items = document.querySelectorAll('[data-reveal]');
    const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
            if (entry.isIntersecting) {
                entry.target.classList.add('is-visible');
                observer.unobserve(entry.target);
            }
        });
    }, { threshold: 0.12 });

    items.forEach((item, index) => {
        item.style.setProperty('--reveal-delay', `${Math.min(index * 55, 275)}ms`);
        observer.observe(item);
    });
}

function setupCardMotion() {
    if (reducedMotion.matches || !window.matchMedia('(pointer: fine)').matches) return;

    document.querySelectorAll('[data-motion="tilt"]').forEach((card) => {
        card.addEventListener('pointermove', (event) => {
            const rect = card.getBoundingClientRect();
            const x = (event.clientX - rect.left) / rect.width - 0.5;
            const y = (event.clientY - rect.top) / rect.height - 0.5;
            card.style.setProperty('--tilt-x', `${y * -7}deg`);
            card.style.setProperty('--tilt-y', `${x * 7}deg`);
            card.style.setProperty('--glow-x', `${(x + 0.5) * 100}%`);
            card.style.setProperty('--glow-y', `${(y + 0.5) * 100}%`);
        });

        card.addEventListener('pointerleave', () => {
            card.style.setProperty('--tilt-x', '0deg');
            card.style.setProperty('--tilt-y', '0deg');
        });
    });
}

function setupMagneticButtons() {
    if (reducedMotion.matches || !window.matchMedia('(pointer: fine)').matches) return;

    document.querySelectorAll('.magnetic').forEach((button) => {
        button.addEventListener('pointermove', (event) => {
            const rect = button.getBoundingClientRect();
            const x = event.clientX - (rect.left + rect.width / 2);
            const y = event.clientY - (rect.top + rect.height / 2);
            button.style.setProperty('--magnet-x', `${x * 0.12}px`);
            button.style.setProperty('--magnet-y', `${y * 0.12}px`);
        });
        button.addEventListener('pointerleave', () => {
            button.style.setProperty('--magnet-x', '0px');
            button.style.setProperty('--magnet-y', '0px');
        });
    });
}

function setupCursorGlow() {
    if (reducedMotion.matches || !window.matchMedia('(pointer: fine)').matches) return;
    const glow = document.querySelector('.cursor-glow');
    window.addEventListener('pointermove', (event) => {
        glow.style.setProperty('--cursor-x', `${event.clientX}px`);
        glow.style.setProperty('--cursor-y', `${event.clientY}px`);
        glow.classList.add('is-active');
    });
    document.addEventListener('pointerleave', () => glow.classList.remove('is-active'));
}

function setupNavigation() {
    document.querySelectorAll('a[href]').forEach((link) => {
        if (!link.href || link.origin !== window.location.origin || link.hasAttribute('download')) return;
        link.addEventListener('click', (event) => {
            if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            if (reducedMotion.matches) return;
            event.preventDefault();
            document.body.classList.add('is-leaving');
            window.setTimeout(() => {
                window.location.href = link.href;
            }, 180);
        });
    });
}

setRevealVisibility();
setupCardMotion();
setupMagneticButtons();
setupCursorGlow();
setupNavigation();
