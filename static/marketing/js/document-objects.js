export function initDocumentObjects(stage) {
    const world = stage.querySelector('[data-camera-world]') || stage.querySelector('[data-marketing-world]');
    if (!world) return;
    const dialog = document.querySelector('[data-document-dialog]');
    const objects = world.querySelectorAll('[data-document]');
    let topZ = 20;

    objects.forEach((object) => {
        let drag = null;

        object.addEventListener('pointerenter', () => object.classList.add('is-focused'));
        object.addEventListener('pointerleave', () => object.classList.remove('is-focused'));

        object.addEventListener('pointerdown', (event) => {
            object.dataset.moved = 'false';
            if (event.target.closest('button') && event.type === 'pointerdown') {
                object.dataset.pressStart = String(event.clientX + event.clientY);
            }
            const rect = world.getBoundingClientRect();
            const scale = rect.width / world.offsetWidth;
            drag = {
                x: event.clientX,
                y: event.clientY,
                left: object.offsetLeft,
                top: object.offsetTop,
                scale: scale || 1,
                moved: false,
            };
            object.style.zIndex = String(++topZ);
        });

        object.addEventListener('pointermove', (event) => {
            if (!drag) return;
            const dx = (event.clientX - drag.x) / drag.scale;
            const dy = (event.clientY - drag.y) / drag.scale;
            if (!drag.moved && Math.abs(dx) + Math.abs(dy) > 5) {
                drag.moved = true;
                object.setPointerCapture?.(event.pointerId);
            }
            if (drag.moved) object.dataset.moved = 'true';
            object.style.left = `${drag.left + dx}px`;
            object.style.top = `${drag.top + dy}px`;
            world.dispatchEvent(new CustomEvent('objects-moved'));
        });

        object.addEventListener('pointerup', () => {
            drag = null;
        });

        object.querySelectorAll('.document-open').forEach((button) => {
            button.addEventListener('click', (event) => {
                if (object.dataset.moved === 'true') return;
                event.stopPropagation();
                const title = object.querySelector('h2')?.textContent || object.querySelector('b')?.textContent || 'Document preview';
                if (dialog) {
                    dialog.querySelector('[data-dialog-title]').textContent = title;
                    dialog.showModal();
                }
            });
        });
    });
}
