import { CameraController } from './camera-controller.js';
import { initDocumentObjects } from './document-objects.js';
import { initConnections } from './connections.js';

export function initCameraExperience() {
    const stage = document.querySelector('[data-canvas-viewport]');
    const world = stage?.querySelector('[data-marketing-world]');
    if (!stage || !world) return null;

    const camera = new CameraController(stage, world);
    initDocumentObjects(stage);
    initConnections(stage);

    const aiTrigger = stage.querySelector('.ai-trigger');
    aiTrigger?.addEventListener('click', () => {
        const region = aiTrigger.closest('.ai-region');
        const open = region.classList.toggle('is-explained');
        aiTrigger.setAttribute('aria-expanded', String(open));
    });

    const dialog = document.querySelector('[data-document-dialog]');
    dialog?.querySelector('.dialog-close')?.addEventListener('click', () => dialog.close());
    dialog?.addEventListener('click', (event) => {
        if (event.target === dialog) dialog.close();
    });

    stage.querySelectorAll('[data-page]').forEach((button) => {
        button.addEventListener('click', (event) => {
            event.stopPropagation();
            stage.querySelectorAll('[data-page]').forEach((item) => item.classList.remove('is-selected'));
            button.classList.add('is-selected');
        });
    });

    window.CameraExperience = camera;
    return camera;
}
