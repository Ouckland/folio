const reader = document.querySelector('[data-image-reader]');

if (reader) {
    const image = reader.querySelector('[data-image-source]');
    const regionLayer = reader.querySelector('[data-image-region-layer]');
    const status = reader.querySelector('[data-image-reader-status]');
    const error = reader.querySelector('[data-image-reader-error]');
    const labelInput = reader.querySelector('[data-image-reference-label]');
    const selectRegionButton = reader.querySelector('[data-toggle-image-region]');
    const saveReferenceButton = reader.querySelector('[data-save-image-reference]');
    const addToCanvasButton = reader.querySelector('[data-add-image-canvas]');
    const references = reader.querySelector('[data-reference-list]');
    const referenceCount = reader.querySelector('[data-reference-count]');
    const referenceEmpty = reader.querySelector('[data-reference-empty]');
    const csrfToken = reader.querySelector('[name="csrfmiddlewaretoken"]')?.value || '';
    const initialElement = document.getElementById('reader-initial-reference');
    const initialReference = initialElement ? JSON.parse(initialElement.textContent) : null;
    let selectingRegion = false;
    let selectionStart = null;
    let selectionBox = null;
    let selectedRegion = null;

    const showError = (message) => {
        error.textContent = message;
        error.hidden = false;
    };

    const clearSelectionBox = (resetStart = true) => {
        selectionBox?.remove();
        selectionBox = null;
        if (resetStart) selectionStart = null;
    };

    const normalizedPoint = (event) => {
        const bounds = regionLayer.getBoundingClientRect();
        return {
            x: Math.max(0, Math.min(1, (event.clientX - bounds.left) / bounds.width)),
            y: Math.max(0, Math.min(1, (event.clientY - bounds.top) / bounds.height)),
        };
    };

    const drawRegion = (region, className = 'is-selected') => {
        clearSelectionBox(false);
        selectionBox = document.createElement('div');
        selectionBox.className = `image-region-selection ${className}`;
        selectionBox.style.left = `${region.x * 100}%`;
        selectionBox.style.top = `${region.y * 100}%`;
        selectionBox.style.width = `${region.width * 100}%`;
        selectionBox.style.height = `${region.height * 100}%`;
        regionLayer.append(selectionBox);
    };

    const currentRegion = () => {
        if (!selectionBox) return selectedRegion;
        const bounds = regionLayer.getBoundingClientRect();
        const left = parseFloat(selectionBox.style.left) / 100;
        const top = parseFloat(selectionBox.style.top) / 100;
        const width = parseFloat(selectionBox.style.width) / 100;
        const height = parseFloat(selectionBox.style.height) / 100;
        if (width < 4 / bounds.width || height < 4 / bounds.height) return null;
        return {x: left, y: top, width, height};
    };

    const referenceLabel = (reference) => (
        reference.label || (reference.position?.region ? 'Image region' : 'Image')
    );

    const appendReference = (reference) => {
        if (references.querySelector(`[data-reference-id="${reference.id}"]`)) return;
        const item = document.createElement('li');
        item.className = 'reader-reference-item';
        item.dataset.referenceId = String(reference.id);
        const link = document.createElement('a');
        link.href = reference.url;
        const title = document.createElement('span');
        title.className = 'reader-reference-item-title';
        title.textContent = referenceLabel(reference);
        const meta = document.createElement('span');
        meta.className = 'reader-reference-item-meta';
        meta.textContent = reference.position?.region ? 'Image region' : 'Whole image';
        link.append(title, meta);
        item.append(link);
        references.prepend(item);
        referenceCount.textContent = String(Number(referenceCount.textContent) + 1);
        referenceEmpty.hidden = true;
    };

    const saveImageReference = async (position) => {
        saveReferenceButton.disabled = true;
        error.hidden = true;
        try {
            const response = await fetch(reader.dataset.referenceSaveUrl, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken,
                },
                body: JSON.stringify({
                    kind: 'image',
                    page_number: null,
                    label: labelInput.value.trim(),
                    selected_text: '',
                    position,
                }),
            });
            const result = await response.json();
            if (!response.ok || !result.reference) {
                throw new Error(result.error || 'Could not save this image reference.');
            }
            appendReference(result.reference);
            labelInput.value = '';
            status.hidden = false;
            status.textContent = 'Image reference saved.';
        } catch (saveError) {
            showError(saveError.message || 'Could not save this image reference.');
        } finally {
            saveReferenceButton.disabled = false;
        }
    };

    const addImageToCanvas = async () => {
        addToCanvasButton.disabled = true;
        error.hidden = true;
        try {
            const response = await fetch(reader.dataset.imageCardsUrl, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken,
                },
                body: JSON.stringify({
                    document_id: Number(reader.dataset.documentId),
                    document_revision: Number(reader.dataset.documentRevision),
                }),
            });
            const result = await response.json();
            if (!response.ok || !Array.isArray(result.items)) {
                throw new Error(result.error || 'Could not add this image to the canvas.');
            }
            if (result.created_count && result.items[0]) {
                const added = result.items[0];
                const embeddedQuery = reader.dataset.embeddedReader === 'true'
                    ? '?embed=1&workspace=1'
                    : '';
                appendReference({
                    id: added.reference_id,
                    label: added.title,
                    position: {},
                    url: `${added.reader_url}${embeddedQuery}`,
                });
            }
            if (reader.dataset.embeddedReader === 'true' && window.parent !== window) {
                window.parent.postMessage(
                    {type: 'folio:canvas-items-change', action: 'upsert', items: result.items},
                    window.location.origin,
                );
            }
            status.hidden = false;
            status.textContent = result.created_count
                ? 'Image added to the canvas.'
                : 'This image is already on the canvas.';
        } catch (addError) {
            showError(addError.message || 'Could not add this image to the canvas.');
        } finally {
            addToCanvasButton.disabled = false;
        }
    };

    const handleImageLoad = () => {
        status.hidden = true;
        if (initialReference?.position?.region && !initialReference.is_stale) {
            selectedRegion = initialReference.position.region;
            drawRegion(selectedRegion, 'is-saved');
        }
    };

    const handleImageError = () => {
        status.hidden = true;
        showError('The protected image could not be loaded.');
    };

    image.addEventListener('load', handleImageLoad);
    image.addEventListener('error', handleImageError);
    if (image.complete) {
        if (image.naturalWidth) handleImageLoad();
        else handleImageError();
    }

    selectRegionButton.addEventListener('click', () => {
        selectingRegion = !selectingRegion;
        selectRegionButton.setAttribute('aria-pressed', String(selectingRegion));
        selectRegionButton.textContent = selectingRegion ? 'Cancel region selection' : 'Select image region';
        regionLayer.classList.toggle('is-selecting', selectingRegion);
        if (!selectingRegion) clearSelectionBox();
        if (!selectingRegion) selectedRegion = null;
    });

    regionLayer.addEventListener('pointerdown', (event) => {
        if (!selectingRegion) return;
        event.preventDefault();
        regionLayer.setPointerCapture(event.pointerId);
        selectionStart = normalizedPoint(event);
        drawRegion({x: selectionStart.x, y: selectionStart.y, width: 0, height: 0});
    });

    regionLayer.addEventListener('pointermove', (event) => {
        if (!selectingRegion || !selectionStart) return;
        const end = normalizedPoint(event);
        drawRegion({
            x: Math.min(selectionStart.x, end.x),
            y: Math.min(selectionStart.y, end.y),
            width: Math.abs(selectionStart.x - end.x),
            height: Math.abs(selectionStart.y - end.y),
        });
    });

    regionLayer.addEventListener('pointerup', (event) => {
        if (!selectingRegion || !selectionStart) return;
        const region = currentRegion();
        if (!region) {
            clearSelectionBox();
            showError('Drag to select a larger image region.');
            return;
        }
        selectionStart = {x: region.x, y: region.y};
        selectedRegion = region;
        selectingRegion = false;
        selectRegionButton.setAttribute('aria-pressed', 'false');
        selectRegionButton.textContent = 'Select image region';
        regionLayer.classList.remove('is-selecting');
        regionLayer.releasePointerCapture(event.pointerId);
    });

    saveReferenceButton.addEventListener('click', () => {
        const region = currentRegion();
        void saveImageReference(region ? {region} : {});
    });
    addToCanvasButton.addEventListener('click', addImageToCanvas);
}
