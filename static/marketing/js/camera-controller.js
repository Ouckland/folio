export class CameraController {
    constructor(viewport, world) {
        this.viewport = viewport;
        this.world = world;
        this.scale = 1;
        this.x = 0;
        this.y = 0;
        this.initial = null;
        this.pointers = new Map();
        this.interacted = false;
        this.frame = 0;
        this.bind();
        this.fitOverview();
    }

    bind() {
        this.onWheel = (event) => {
            const localScroll = event.target.closest('[data-local-scroll]');
            if (localScroll && this.scale > 1.15 && localScroll.scrollHeight > localScroll.clientHeight) {
                const canScroll = event.deltaY < 0
                    ? localScroll.scrollTop > 0
                    : localScroll.scrollTop + localScroll.clientHeight < localScroll.scrollHeight;
                if (canScroll) return;
            }

            event.preventDefault();
            this.markExploring();

            if (Math.abs(event.deltaX) > Math.abs(event.deltaY) * 1.25) {
                this.x -= event.deltaX;
                this.y -= event.deltaY;
                this.scheduleRender();
                return;
            }

            const rect = this.viewport.getBoundingClientRect();
            const pointerX = event.clientX - rect.left;
            const pointerY = event.clientY - rect.top;
            const factor = Math.exp(-event.deltaY * 0.0015);
            this.zoomAt(pointerX, pointerY, this.scale * factor);
        };

        this.onPointerDown = (event) => {
            if (event.target.closest('[data-document],a,button,input,textarea,select,[role="button"]')) return;
            this.pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
            this.viewport.setPointerCapture?.(event.pointerId);
            this.lastPointer = { x: event.clientX, y: event.clientY };
            if (this.pointers.size === 1) this.viewport.classList.add('is-panning');
            if (this.pointers.size === 2) {
                this.pinchDistance = this.pointerDistance();
                this.pinchScale = this.scale;
                this.pinchCenter = this.pointerCenter();
            }
        };

        this.onPointerMove = (event) => {
            if (!this.pointers.has(event.pointerId)) return;
            this.pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
            this.markExploring();

            if (this.pointers.size >= 2) {
                const rect = this.viewport.getBoundingClientRect();
                const center = this.pointerCenter();
                const distance = this.pointerDistance();
                const ratio = distance / Math.max(this.pinchDistance, 1);
                this.zoomAt(center.x - rect.left, center.y - rect.top, this.pinchScale * ratio);
                return;
            }

            if (this.lastPointer) {
                this.x += event.clientX - this.lastPointer.x;
                this.y += event.clientY - this.lastPointer.y;
                this.constrainPosition();
                this.lastPointer = { x: event.clientX, y: event.clientY };
                this.scheduleRender();
            }
        };

        this.onPointerUp = (event) => {
            this.pointers.delete(event.pointerId);
            if (this.pointers.size === 0) {
                this.lastPointer = null;
                this.viewport.classList.remove('is-panning');
            } else if (this.pointers.size === 1) {
                this.lastPointer = [...this.pointers.values()][0];
            }
        };

        this.viewport.addEventListener('wheel', this.onWheel, { passive: false });
        this.viewport.addEventListener('pointerdown', this.onPointerDown);
        window.addEventListener('pointermove', this.onPointerMove);
        window.addEventListener('pointerup', this.onPointerUp);
        window.addEventListener('pointercancel', this.onPointerUp);
        this.onResize = () => {
            if (!this.interacted) this.fitOverview();
            else {
                this.constrainPosition();
                this.scheduleRender();
            }
        };
        window.addEventListener('resize', this.onResize);

        this.viewport.querySelector('[data-zoom-in]')?.addEventListener('click', () => this.zoomAtCenter(this.scale * 1.2));
        this.viewport.querySelector('[data-zoom-out]')?.addEventListener('click', () => this.zoomAtCenter(this.scale / 1.2));
        this.viewport.querySelector('[data-reset-view]')?.addEventListener('click', () => this.reset());
        document.querySelector('[data-expand-nav]')?.addEventListener('click', () => this.expandNavigation());
    }

    pointerDistance() {
        const points = [...this.pointers.values()];
        return Math.hypot(points[0].x - points[1].x, points[0].y - points[1].y);
    }

    pointerCenter() {
        const points = [...this.pointers.values()];
        return { x: (points[0].x + points[1].x) / 2, y: (points[0].y + points[1].y) / 2 };
    }

    fitOverview() {
        const width = Number(this.world.dataset.worldWidth) || this.world.offsetWidth;
        const height = Number(this.world.dataset.worldHeight) || this.world.offsetHeight;
        this.world.style.width = `${width}px`;
        this.world.style.height = `${height}px`;
        const viewport = this.viewport.getBoundingClientRect();
        const padding = Math.min(64, viewport.width * 0.04);
        const scale = Math.min((viewport.width - padding * 2) / width, (viewport.height - padding * 2) / height, 1);
        this.initial = {
            scale,
            x: (viewport.width - width * scale) / 2,
            y: (viewport.height - height * scale) / 2,
        };
        if (!this.interacted) this.reset();
    }

    zoomAt(pointerX, pointerY, nextScale) {
        const scale = Math.max(this.initial.scale * 0.72, Math.min(2.4, nextScale));
        const worldX = (pointerX - this.x) / this.scale;
        const worldY = (pointerY - this.y) / this.scale;
        this.scale = scale;
        this.x = pointerX - worldX * scale;
        this.y = pointerY - worldY * scale;
        this.constrainPosition();
        this.scheduleRender();
    }

    zoomAtCenter(nextScale) {
        const rect = this.viewport.getBoundingClientRect();
        this.markExploring();
        this.zoomAt(rect.width / 2, rect.height / 2, nextScale);
    }

    reset() {
        if (!this.initial) return;
        this.interacted = false;
        this.scale = this.initial.scale;
        this.x = this.initial.x;
        this.y = this.initial.y;
        this.pointers.clear();
        this.render();
        this.setNavigationState('expanded');
    }

    markExploring() {
        if (this.interacted) return;
        this.interacted = true;
        this.setNavigationState('hidden');
        window.clearTimeout(this.navTimer);
        this.navTimer = window.setTimeout(() => {
            if (this.interacted) this.setNavigationState('collapsed');
        }, 650);
    }

    setNavigationState(state) {
        const nav = document.querySelector('[data-marketing-nav]');
        const icon = document.querySelector('[data-expand-nav]');
        if (!nav || !icon) return;
        nav.classList.toggle('is-hidden', state === 'hidden');
        nav.classList.toggle('is-collapsed', state === 'collapsed');
        nav.inert = state !== 'expanded';
        nav.setAttribute('aria-hidden', String(state !== 'expanded'));
        icon.classList.toggle('is-visible', state === 'collapsed');
        icon.tabIndex = state === 'collapsed' ? 0 : -1;
    }

    expandNavigation() {
        this.setNavigationState('expanded');
        this.navTimer = window.setTimeout(() => {
            if (this.interacted) this.setNavigationState('collapsed');
        }, 2400);
    }

    scheduleRender() {
        if (this.frame) return;
        this.frame = window.requestAnimationFrame(() => {
            this.frame = 0;
            this.render();
        });
    }

    constrainPosition() {
        const viewport = this.viewport.getBoundingClientRect();
        const worldWidth = this.world.offsetWidth * this.scale;
        const worldHeight = this.world.offsetHeight * this.scale;
        const margin = 180;
        const constrainAxis = (position, viewportSize, worldSize) => {
            if (worldSize + margin * 2 < viewportSize) return (viewportSize - worldSize) / 2;
            return Math.min(margin, Math.max(viewportSize - worldSize - margin, position));
        };
        this.x = constrainAxis(this.x, viewport.width, worldWidth);
        this.y = constrainAxis(this.y, viewport.height, worldHeight);
    }

    render() {
        this.world.style.transform = `translate3d(${this.x}px,${this.y}px,0) scale(${this.scale})`;
        const label = this.viewport.querySelector('[data-zoom-level]');
        if (label) label.textContent = `${Math.round(this.scale * 100)}%`;
        this.world.dispatchEvent(new CustomEvent('camera-change'));
    }

    destroy() {
        this.viewport.removeEventListener('wheel', this.onWheel);
        this.viewport.removeEventListener('pointerdown', this.onPointerDown);
        window.removeEventListener('pointermove', this.onPointerMove);
        window.removeEventListener('pointerup', this.onPointerUp);
        window.removeEventListener('pointercancel', this.onPointerUp);
        window.removeEventListener('resize', this.onResize);
        window.clearTimeout(this.navTimer);
        if (this.frame) window.cancelAnimationFrame(this.frame);
    }
}
