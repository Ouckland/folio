export function initConnections(stage) {
    const world = stage.querySelector('[data-camera-world]') || stage.querySelector('[data-marketing-world]');
    if (!world) return;
    const svg = world.querySelector('.world-connections');
    if (!svg) return;

    const update = () => {
        const worldRect = world.getBoundingClientRect();
        const scaleX = world.offsetWidth ? worldRect.width / world.offsetWidth : 1;
        const scaleY = world.offsetHeight ? worldRect.height / world.offsetHeight : 1;
        const getCenter = (object) => {
            const rect = object.getBoundingClientRect();
            return {
                x: (rect.left - worldRect.left) / scaleX + rect.width / scaleX / 2,
                y: (rect.top - worldRect.top) / scaleY + rect.height / scaleY / 2,
            };
        };

        const pairs = [
            ['a-b', '[data-document-id="a"]', '[data-document-id="b"]'],
            ['b-c', '[data-document-id="b"]', '[data-document-id="c"]'],
            ['library-a', '[data-document-id="c"]', '[data-document-id="library-a"]'],
            ['ai-a', '[data-document-id="ai-a"]', '.ai-trigger'],
            ['ai-b', '.ai-trigger', '[data-document-id="ai-b"]'],
        ];
        pairs.forEach(([name, fromSelector, toSelector]) => {
            const from = world.querySelector(fromSelector);
            const to = world.querySelector(toSelector);
            const path = svg.querySelector(`[data-link="${name}"]`);
            if (!from || !to || !path) return;
            const a = getCenter(from);
            const b = getCenter(to);
            const middle = (a.x + b.x) / 2;
            path.setAttribute('d', `M${a.x} ${a.y} C${middle} ${a.y} ${middle} ${b.y} ${b.x} ${b.y}`);
        });
    };

    world.addEventListener('camera-change', update);
    world.addEventListener('objects-moved', update);
    window.addEventListener('resize', update);
    update();
}
