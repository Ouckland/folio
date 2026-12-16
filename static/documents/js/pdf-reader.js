const PDFJS_VERSION = '4.10.38';
const PDFJS_BASE_URL = `https://cdnjs.cloudflare.com/ajax/libs/pdf.js/${PDFJS_VERSION}`;

const reader = document.querySelector('[data-pdf-reader]');

if (reader) {
    let pdfjsLib;
    const status = reader.querySelector('[data-reader-status]');
    const errorBox = reader.querySelector('[data-reader-error]');
    const viewport = reader.querySelector('[data-reader-viewport]');
    const pageContainer = reader.querySelector('[data-pdf-page]');
    const canvas = reader.querySelector('[data-pdf-canvas]');
    const textLayer = reader.querySelector('[data-pdf-text-layer]');
    const searchLayer = reader.querySelector('[data-pdf-search-layer]');
    const referenceLayer = reader.querySelector('[data-pdf-reference-layer]');
    const pageNumberInput = reader.querySelector('[data-page-number]');
    const pageCount = reader.querySelector('[data-page-count]');
    const previousButton = reader.querySelector('[data-previous-page]');
    const nextButton = reader.querySelector('[data-next-page]');
    const zoomLabel = reader.querySelector('[data-zoom-level]');
    const searchForm = reader.querySelector('[data-search-form]');
    const searchInput = reader.querySelector('[data-search-input]');
    const searchCount = reader.querySelector('[data-search-count]');
    const previousSearchButton = reader.querySelector('[data-search-previous]');
    const nextSearchButton = reader.querySelector('[data-search-next]');
    const closeReaderButton = reader.querySelector('[data-close-reader]');
    const referenceComposer = reader.querySelector('[data-reference-composer]');
    const referenceForm = reader.querySelector('[data-reference-form]');
    const referenceContext = reader.querySelector('[data-reference-context]');
    const referencePreview = reader.querySelector('[data-reference-preview]');
    const referenceLabel = reader.querySelector('[data-reference-label]');
    const referenceError = reader.querySelector('[data-reference-error]');
    const referenceNotice = reader.querySelector('[data-reference-notice]');
    const referenceList = reader.querySelector('[data-reference-list]');
    const referenceCount = reader.querySelector('[data-reference-count]');
    const referenceEmpty = reader.querySelector('[data-reference-empty]');
    const pageReferenceButton = reader.querySelector('[data-save-page-reference]');
    const referenceSubmitButton = reader.querySelector('.reader-reference-submit');
    const cancelReferenceButton = reader.querySelector('[data-cancel-reference]');
    const pageSelectionToggle = reader.querySelector('[data-toggle-page-selection]');
    const pageSelectionPanel = reader.querySelector('[data-page-selection]');
    const currentPageSelection = reader.querySelector('[data-current-page-selection]');
    const toggleCurrentPageButton = reader.querySelector('[data-toggle-current-page]');
    const selectedPagesList = reader.querySelector('[data-selected-pages]');
    const selectedPageCount = reader.querySelector('[data-selected-page-count]');
    const selectedPagesEmpty = reader.querySelector('[data-selected-pages-empty]');
    const addSelectedPagesButton = reader.querySelector('[data-add-selected-pages]');
    const clearSelectedPagesButton = reader.querySelector('[data-clear-selected-pages]');
    const pageSelectionStatus = reader.querySelector('[data-page-selection-status]');
    const pageSelectionError = reader.querySelector('[data-page-selection-error]');
    const connectionComposer = reader.querySelector('[data-connection-composer]');
    const connectionForm = reader.querySelector('[data-connection-form]');
    const connectionHeading = reader.querySelector('[data-connection-heading]');
    const connectionSource = reader.querySelector('[data-connection-source]');
    const connectionTarget = reader.querySelector('[data-connection-target]');
    const connectionType = reader.querySelector('[data-connection-type]');
    const connectionLabel = reader.querySelector('[data-connection-label]');
    const connectionExplanation = reader.querySelector('[data-connection-explanation]');
    const connectionError = reader.querySelector('[data-connection-error]');
    const connectionSubmit = reader.querySelector('[data-connection-submit]');
    const cancelConnectionButton = reader.querySelector('[data-cancel-connection]');
    const connectionList = reader.querySelector('[data-connection-list]');
    const connectionCount = reader.querySelector('[data-connection-count]');
    const connectionEmpty = reader.querySelector('[data-connection-empty]');
    const connectionDetails = reader.querySelector('[data-connections]');
    const contentUnit = reader.dataset.documentType === 'pptx' ? 'slide' : 'page';
    const contentUnitTitle = contentUnit[0].toUpperCase() + contentUnit.slice(1);
    const referenceLocation = (reference) => {
        if (reference.kind === 'image') return reference.location_label || 'Image';
        const unit = reference.content_unit_label || contentUnit;
        const unitTitle = unit[0].toUpperCase() + unit.slice(1);
        return `${reference.kind === 'page' ? unitTitle : `${unitTitle} passage`} · ${unit} ${reference.page_number}`;
    };
    if (window.location.hash === '#references') {
        reader.querySelector('.reader-references').open = true;
    } else if (window.location.hash === '#connections') {
        connectionDetails.open = true;
    }

    let pdfDocument;
    let currentPage = 1;
    let scale = 0;
    let fitScale = 1;
    let currentRenderScale = 1;
    let renderTask;
    let renderSequence = 0;
    let searchMatches = [];
    let activeMatch = -1;
    let textItemSpans = new Map();
    let activeReference = null;
    let pendingReference = null;
    let editingConnectionUrl = null;
    const selectedPages = new Set();

    const initialReferenceElement = document.getElementById('reader-initial-reference');
    const initialReference = initialReferenceElement
        ? JSON.parse(initialReferenceElement.textContent)
        : null;

    const showError = (message) => {
        status.hidden = true;
        errorBox.hidden = false;
        errorBox.textContent = message;
    };

    const updateControls = () => {
        pageNumberInput.value = String(currentPage);
        pageNumberInput.max = String(pdfDocument.numPages);
        pageCount.textContent = String(pdfDocument.numPages);
        previousButton.disabled = currentPage <= 1;
        nextButton.disabled = currentPage >= pdfDocument.numPages;
        zoomLabel.textContent = `${Math.round(currentRenderScale * 100)}%`;
        previousSearchButton.disabled = searchMatches.length < 2;
        nextSearchButton.disabled = searchMatches.length < 2;
        updatePageSelectionControls();
    };

    const updatePageSelectionControls = () => {
        const isSelected = selectedPages.has(currentPage);
        currentPageSelection.textContent =
            `${contentUnitTitle} ${currentPage} is ${isSelected ? 'selected' : 'not selected'}.`;
        toggleCurrentPageButton.textContent = isSelected
            ? 'Remove current page'
            : 'Select current page';
        toggleCurrentPageButton.setAttribute('aria-pressed', String(isSelected));
        selectedPageCount.textContent = String(selectedPages.size);
        selectedPagesEmpty.hidden = selectedPages.size > 0;
        addSelectedPagesButton.disabled = selectedPages.size === 0;
        clearSelectedPagesButton.disabled = selectedPages.size === 0;
        selectedPagesList.replaceChildren();
        [...selectedPages].sort((first, second) => first - second).forEach((pageNumber) => {
            const item = document.createElement('li');
            const label = document.createElement('span');
            label.textContent = `${contentUnitTitle} ${pageNumber}`;
            const removeButton = document.createElement('button');
            removeButton.type = 'button';
            removeButton.className = 'reader-control';
            removeButton.textContent = 'Remove';
            removeButton.setAttribute('aria-label', `Remove ${contentUnit} ${pageNumber} from selection`);
            removeButton.addEventListener('click', () => {
                selectedPages.delete(pageNumber);
                pageSelectionError.hidden = true;
                updatePageSelectionControls();
            });
            item.append(label, removeButton);
            selectedPagesList.append(item);
        });
    };

    const drawSearchMatches = () => {
        searchLayer.replaceChildren();
        searchCount.textContent = searchMatches.length
            ? `${activeMatch + 1} of ${searchMatches.length}`
            : (searchInput.value.trim() ? 'No matches' : '');

        for (let index = 0; index < searchMatches.length; index += 1) {
            const match = searchMatches[index];
            if (match.page !== currentPage) continue;
            const span = textItemSpans.get(match.itemIndex);
            if (!span) continue;

            const marker = document.createElement('span');
            marker.className = `pdf-search-highlight${index === activeMatch ? ' is-active' : ''}`;
            marker.textContent = match.text;
            marker.style.left = `${span.offsetLeft}px`;
            marker.style.top = `${span.offsetTop}px`;
            marker.style.width = `${span.offsetWidth}px`;
            marker.style.height = `${span.offsetHeight}px`;
            searchLayer.append(marker);
        }
    };

    const renderPage = async () => {
        const sequence = ++renderSequence;
        if (renderTask) renderTask.cancel();
        const page = await pdfDocument.getPage(currentPage);
        if (sequence !== renderSequence) return;

        const baseViewport = page.getViewport({ scale: 1 });
        const outputScale = window.devicePixelRatio || 1;
        const availableWidth = Math.max(240, viewport.clientWidth - 32);
        fitScale = availableWidth / baseViewport.width;
        const effectiveScale = scale === 0 ? fitScale : scale;
        currentRenderScale = effectiveScale;
        const pageViewport = page.getViewport({ scale: effectiveScale });

        pageContainer.style.width = `${pageViewport.width}px`;
        pageContainer.style.height = `${pageViewport.height}px`;
        canvas.width = Math.floor(pageViewport.width * outputScale);
        canvas.height = Math.floor(pageViewport.height * outputScale);
        canvas.style.width = `${pageViewport.width}px`;
        canvas.style.height = `${pageViewport.height}px`;
        textLayer.replaceChildren();
        textItemSpans = new Map();
        textLayer.style.width = `${pageViewport.width}px`;
        textLayer.style.height = `${pageViewport.height}px`;
        searchLayer.style.width = `${pageViewport.width}px`;
        searchLayer.style.height = `${pageViewport.height}px`;
        referenceLayer.style.width = `${pageViewport.width}px`;
        referenceLayer.style.height = `${pageViewport.height}px`;
        referenceLayer.replaceChildren();

        renderTask = page.render({
            canvasContext: canvas.getContext('2d'),
            viewport: pageViewport,
            transform: outputScale !== 1 ? [outputScale, 0, 0, outputScale, 0, 0] : null,
        });

        try {
            await renderTask.promise;
        } catch (error) {
            if (error.name === 'RenderingCancelledException') return;
            throw error;
        }
        if (sequence !== renderSequence) return;

        const textContent = await page.getTextContent();
        for (let itemIndex = 0; itemIndex < textContent.items.length; itemIndex += 1) {
            const item = textContent.items[itemIndex];
            if (typeof item.str !== 'string' || !item.str) continue;
            const transform = pdfjsLib.Util.transform(pageViewport.transform, item.transform);
            const angle = Math.atan2(transform[1], transform[0]);
            const fontHeight = Math.hypot(transform[2], transform[3]);
            const style = textContent.styles[item.fontName] || {};
            const ascent = style.ascent
                ? style.ascent * fontHeight
                : style.descent
                    ? (1 + style.descent) * fontHeight
                    : fontHeight;
            const textSpan = document.createElement('span');
            textSpan.textContent = item.str;
            textSpan.dataset.textItemIndex = String(itemIndex);
            textSpan.style.left = `${transform[4] + ascent * Math.sin(angle)}px`;
            textSpan.style.top = `${transform[5] - ascent * Math.cos(angle)}px`;
            textSpan.style.fontSize = `${fontHeight}px`;
            textSpan.style.fontFamily = style.fontFamily || 'sans-serif';
            textSpan.style.transform = `rotate(${angle}rad)`;
            textLayer.append(textSpan);
            textItemSpans.set(itemIndex, textSpan);
        }
        updateControls();
        drawSearchMatches();
        if (activeReference && !activeReference.is_stale && activeReference.page_number === currentPage) {
            const passageRange = findReferenceRange(activeReference);
            if (passageRange) drawReferenceHighlight(passageRange);
        }
        status.hidden = true;
    };

    const collectSearchMatches = async (term) => {
        const normalizedTerm = term.toLocaleLowerCase();
        const matches = [];
        for (let pageIndex = 1; pageIndex <= pdfDocument.numPages; pageIndex += 1) {
            const page = await pdfDocument.getPage(pageIndex);
            const content = await page.getTextContent();
            content.items.forEach((item, itemIndex) => {
                if (typeof item.str !== 'string') return;
                const text = item.str;
                const index = text.toLocaleLowerCase().indexOf(normalizedTerm);
                if (index !== -1) matches.push({ page: pageIndex, itemIndex, text });
            });
        }
        searchMatches = matches;
        activeMatch = matches.length ? 0 : -1;
        updateControls();
        if (activeMatch !== -1) {
            currentPage = searchMatches[activeMatch].page;
            await renderPage();
        } else {
            drawSearchMatches();
        }
    };

    const normalizeQuote = (value) => value.replace(/\s+/g, ' ').trim().toLocaleLowerCase();

    const selectionEndpoint = (container, offset) => {
        const element = container.nodeType === Node.ELEMENT_NODE
            ? container
            : container.parentElement;
        const span = element?.closest('[data-text-item-index]');
        if (!span) return null;

        const textNode = container.nodeType === Node.TEXT_NODE
            ? container
            : span.firstChild;
        if (!textNode || !span.contains(textNode)) return null;
        const textOffset = container.nodeType === Node.TEXT_NODE
            ? offset
            : (offset === 0 ? 0 : textNode.textContent.length);
        if (textOffset < 0 || textOffset > textNode.textContent.length) return null;

        return {
            endpoint: {
                item_index: Number(span.dataset.textItemIndex),
                offset: textOffset,
            },
            textNode,
            textOffset,
        };
    };

    const rangePosition = (range) => {
        const start = selectionEndpoint(range.startContainer, range.startOffset);
        const end = selectionEndpoint(range.endContainer, range.endOffset);
        const pageBounds = pageContainer.getBoundingClientRect();
        const rects = Array.from(range.getClientRects())
            .filter((rect) => rect.width > 0 && rect.height > 0)
            .map((rect) => {
                const left = Math.max(0, rect.left - pageBounds.left);
                const top = Math.max(0, rect.top - pageBounds.top);
                const right = Math.min(pageBounds.width, rect.right - pageBounds.left);
                const bottom = Math.min(pageBounds.height, rect.bottom - pageBounds.top);
                return {
                    x: left / pageBounds.width,
                    y: top / pageBounds.height,
                    width: Math.max(0, right - left) / pageBounds.width,
                    height: Math.max(0, bottom - top) / pageBounds.height,
                };
            })
            .filter((rect) => rect.width > 0 && rect.height > 0);
        rects.splice(100);

        const position = {rects};
        if (start && end) {
            position.start = start.endpoint;
            position.end = end.endpoint;
        }
        return position;
    };

    const openReferenceComposer = (kind, selectedText = '', position = {}) => {
        pendingReference = {
            kind,
            page_number: currentPage,
            selected_text: selectedText,
            position,
        };
        referenceContext.textContent = `${kind === 'page' ? contentUnitTitle : `${contentUnitTitle} passage`} · ${reader.dataset.pdfName} · ${contentUnit} ${currentPage}`;
        referencePreview.textContent = selectedText;
        referencePreview.hidden = !selectedText;
        referenceLabel.value = '';
        referenceError.hidden = true;
        referenceNotice.hidden = true;
        referenceComposer.hidden = false;
        referenceLabel.focus();
    };

    const appendReference = (reference) => {
        const item = document.createElement('li');
        item.className = 'reader-reference-item';
        const option = document.createElement('option');
        option.value = String(reference.id);
        const referenceTitle = reference.label || referenceLocation(reference);
        option.textContent = `${reader.dataset.pdfName} · ${referenceTitle}${reference.is_stale ? ' · Source replaced' : ''}`;
        connectionSource.add(option.cloneNode(true));
        connectionTarget.add(option);
        const link = document.createElement('a');
        link.href = reference.url;

        const title = document.createElement('span');
        title.className = 'reader-reference-item-title';
        title.textContent = reference.label || referenceLocation(reference);
        const metadata = document.createElement('span');
        metadata.className = 'reader-reference-item-meta';
        metadata.textContent = referenceLocation(reference);
        link.append(title, metadata);
        if (reference.selected_text) {
            const excerpt = document.createElement('span');
            excerpt.className = 'reader-reference-excerpt';
            excerpt.textContent = reference.selected_text;
            link.append(excerpt);
        }
        item.append(link);
        const connectButton = document.createElement('button');
        connectButton.className = 'reader-reference-connect';
        connectButton.type = 'button';
        connectButton.dataset.startConnection = '';
        connectButton.dataset.referenceId = String(reference.id);
        connectButton.textContent = 'Connect';
        item.append(connectButton);
        referenceList.prepend(item);
        referenceCount.textContent = String(Number(referenceCount.textContent) + 1);
        referenceEmpty.hidden = true;
        reader.querySelector('.reader-references').open = true;
    };

    const readCsrfToken = () => referenceForm.querySelector('[name=csrfmiddlewaretoken]').value;

    const updateConnectionCount = () => {
        connectionCount.textContent = String(connectionList.children.length);
        connectionEmpty.hidden = connectionList.children.length > 0;
    };

    const notifyWorkspaceConnection = (action, connectionOrId) => {
        if (window.parent === window || reader.dataset.embeddedReader !== 'true') return;
        const message = action === 'upsert'
            ? {type: 'folio:connection-change', action, connection: connectionOrId}
            : {type: 'folio:connection-change', action, connectionId: connectionOrId};
        window.parent.postMessage(message, window.location.origin);
    };

    const renderConnection = (connection) => {
        const item = document.createElement('li');
        item.className = 'reader-connection-item';
        item.dataset.connectionItem = '';
        item.dataset.connectionId = String(connection.id);
        item.dataset.detailUrl = connection.detail_url;

        const heading = document.createElement('div');
        heading.className = 'reader-connection-heading';
        const type = document.createElement('strong');
        type.textContent = connection.relationship_type_display;
        heading.append(type);
        if (connection.label) {
            const label = document.createElement('span');
            label.textContent = connection.label;
            heading.append(label);
        }
        item.append(heading);

        const endpoints = document.createElement('div');
        endpoints.className = 'reader-connection-endpoints';
        [connection.source, connection.target].forEach((reference, index) => {
            if (index) {
                const separator = document.createElement('span');
                separator.setAttribute('aria-label', connection.is_directional ? 'to' : 'and');
                separator.textContent = connection.is_directional ? '→' : '↔';
                endpoints.append(separator);
            }
            const link = document.createElement('a');
            link.href = reference.url;
            link.textContent = `${reference.document_title} · ${referenceLocation(reference)} · ${reference.display_title}`;
            endpoints.append(link);
        });
        item.append(endpoints);

        if (connection.explanation) {
            const explanation = document.createElement('p');
            explanation.className = 'reader-connection-explanation';
            explanation.textContent = connection.explanation;
            item.append(explanation);
        }
        const createdAt = new Date(connection.created_at);
        const creationMetadata = document.createElement('p');
        creationMetadata.className = 'reader-connection-meta';
        creationMetadata.textContent = `Created ${Number.isNaN(createdAt.getTime()) ? '' : createdAt.toLocaleString()}${connection.created_by ? ` by ${connection.created_by}` : ''}`;
        item.append(creationMetadata);

        const excerpts = document.createElement('details');
        excerpts.className = 'reader-connection-excerpts';
        const excerptsSummary = document.createElement('summary');
        excerptsSummary.textContent = 'Reference excerpts';
        excerpts.append(excerptsSummary);
        [connection.source, connection.target].forEach((reference, index) => {
            if (reference.selected_text) {
                const excerpt = document.createElement('blockquote');
                excerpt.textContent = reference.selected_text;
                excerpts.append(excerpt);
            } else {
                const pageNote = document.createElement('p');
                pageNote.textContent = `${index ? 'Target' : 'Source'} is a ${contentUnit} reference.`;
                excerpts.append(pageNote);
            }
            if (reference.is_stale) {
                const staleNotice = document.createElement('p');
                staleNotice.className = 'reader-reference-stale';
                staleNotice.textContent = `${index ? 'Target' : 'Source'} source replaced · check reference`;
                excerpts.append(staleNotice);
            }
        });
        item.append(excerpts);

        const actions = document.createElement('div');
        actions.className = 'reader-connection-actions';
        [
            ['Edit', 'editConnection'],
            ['Delete', 'deleteConnection'],
        ].forEach(([text, action]) => {
            const button = document.createElement('button');
            button.className = 'reader-control';
            button.type = 'button';
            button.dataset[action] = '';
            button.textContent = text;
            actions.append(button);
        });
        item.append(actions);
        return item;
    };

    const openConnectionComposer = (sourceId = '', connection = null, detailUrl = null) => {
        referenceComposer.hidden = true;
        connectionForm.reset();
        editingConnectionUrl = detailUrl;
        connectionHeading.textContent = connection ? 'Edit connection' : 'Connect references';
        connectionSubmit.textContent = connection ? 'Save changes' : 'Save connection';
        connectionSource.disabled = Boolean(connection);
        connectionTarget.disabled = Boolean(connection);
        connectionError.hidden = true;
        if (connection) {
            connectionSource.value = String(connection.source.id);
            connectionTarget.value = String(connection.target.id);
            connectionType.value = connection.relationship_type;
            connectionLabel.value = connection.label;
            connectionExplanation.value = connection.explanation;
        } else {
            connectionType.value = 'related_to';
            connectionSource.value = sourceId ? String(sourceId) : '';
        }
        connectionComposer.hidden = false;
        connectionDetails.open = true;
        if (connection || sourceId) {
            connectionTarget.focus();
        } else {
            connectionSource.focus();
        }
    };

    const closeConnectionComposer = () => {
        connectionComposer.hidden = true;
        connectionError.hidden = true;
        editingConnectionUrl = null;
        connectionSource.disabled = false;
        connectionTarget.disabled = false;
    };

    const showConnectionError = (message) => {
        connectionComposer.hidden = false;
        connectionError.textContent = message;
        connectionError.hidden = false;
    };

    referenceList.addEventListener('click', (event) => {
        const button = event.target.closest('[data-start-connection]');
        if (button) openConnectionComposer(button.dataset.referenceId);
    });

    connectionSource.addEventListener('change', () => {
        Array.from(connectionTarget.options).forEach((option) => {
            option.disabled = Boolean(option.value && option.value === connectionSource.value);
        });
        if (connectionTarget.value === connectionSource.value) connectionTarget.value = '';
    });

    cancelConnectionButton.addEventListener('click', closeConnectionComposer);

    connectionForm.addEventListener('submit', async (event) => {
        event.preventDefault();
        connectionSubmit.disabled = true;
        connectionError.hidden = true;
        const isEditing = Boolean(editingConnectionUrl);
        const payload = {
            relationship_type: connectionType.value,
            label: connectionLabel.value,
            explanation: connectionExplanation.value,
        };
        if (!isEditing) {
            payload.source_reference_id = Number(connectionSource.value);
            payload.target_reference_id = Number(connectionTarget.value);
        }
        try {
            const response = await fetch(
                editingConnectionUrl || reader.dataset.connectionCreateUrl,
                {
                    method: isEditing ? 'PATCH' : 'POST',
                    credentials: 'same-origin',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': readCsrfToken(),
                    },
                    body: JSON.stringify(payload),
                },
            );
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Could not save this connection.');
            const updatedItem = renderConnection(result.connection);
            const existingItem = Array.from(connectionList.children).find(
                (item) => item.dataset.detailUrl === result.connection.detail_url,
            );
            if (existingItem) {
                existingItem.replaceWith(updatedItem);
            } else {
                connectionList.prepend(updatedItem);
            }
            updateConnectionCount();
            connectionDetails.open = true;
            notifyWorkspaceConnection('upsert', result.connection);
            referenceNotice.textContent = isEditing ? 'Connection updated.' : 'Connection saved.';
            referenceNotice.hidden = false;
            closeConnectionComposer();
        } catch (error) {
            showConnectionError(error.message || 'Could not save this connection.');
        } finally {
            connectionSubmit.disabled = false;
        }
    });

    connectionList.addEventListener('click', async (event) => {
        const editButton = event.target.closest('[data-edit-connection]');
        const deleteButton = event.target.closest('[data-delete-connection]');
        if (!editButton && !deleteButton) return;
        const item = event.target.closest('[data-connection-item]');
        if (!item) return;
        if (editButton) {
            try {
                const response = await fetch(item.dataset.detailUrl, {
                    credentials: 'same-origin',
                    headers: {'Accept': 'application/json'},
                });
                const result = await response.json();
                if (!response.ok) throw new Error(result.error || 'Could not load this connection.');
                openConnectionComposer('', result.connection, item.dataset.detailUrl);
            } catch (error) {
                showConnectionError(error.message || 'Could not load this connection.');
            }
            return;
        }
        if (!window.confirm('Delete this connection? Its references and documents will remain.')) return;
        deleteButton.disabled = true;
        try {
            const response = await fetch(item.dataset.detailUrl, {
                method: 'DELETE',
                credentials: 'same-origin',
                headers: {'X-CSRFToken': readCsrfToken()},
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Could not delete this connection.');
            item.remove();
            updateConnectionCount();
            notifyWorkspaceConnection('delete', Number(item.dataset.connectionId));
            referenceNotice.textContent = 'Connection deleted.';
            referenceNotice.hidden = false;
        } catch (error) {
            showConnectionError(error.message || 'Could not delete this connection.');
        } finally {
            deleteButton.disabled = false;
        }
    });

    referenceForm.addEventListener('submit', async (event) => {
        event.preventDefault();
        if (!pendingReference) return;
        referenceSubmitButton.disabled = true;
        referenceError.hidden = true;
        try {
            const response = await fetch(reader.dataset.referenceSaveUrl, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': readCsrfToken(),
                },
                body: JSON.stringify({
                    ...pendingReference,
                    label: referenceLabel.value,
                }),
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Could not save this reference.');
            appendReference(result.reference);
            referenceComposer.hidden = true;
            pendingReference = null;
            window.getSelection()?.removeAllRanges();
        } catch (error) {
            referenceError.textContent = error.message || 'Could not save this reference.';
            referenceError.hidden = false;
        } finally {
            referenceSubmitButton.disabled = false;
        }
    });

    const closeReferenceComposer = () => {
        referenceComposer.hidden = true;
        pendingReference = null;
        referenceError.hidden = true;
    };

    pageReferenceButton.addEventListener('click', () => {
        openReferenceComposer('page');
    });
    cancelReferenceButton.addEventListener('click', closeReferenceComposer);

    pageSelectionToggle.addEventListener('click', () => {
        const opening = pageSelectionPanel.hidden;
        pageSelectionPanel.hidden = !opening;
        pageSelectionToggle.setAttribute('aria-expanded', String(opening));
        if (opening) toggleCurrentPageButton.focus();
    });

    toggleCurrentPageButton.addEventListener('click', () => {
        if (!selectedPages.has(currentPage) && selectedPages.size >= 100) {
            pageSelectionError.textContent = `Select up to 100 ${contentUnit}s at a time.`;
            pageSelectionError.hidden = false;
            return;
        }
        if (selectedPages.has(currentPage)) selectedPages.delete(currentPage);
        else selectedPages.add(currentPage);
        pageSelectionError.hidden = true;
        updatePageSelectionControls();
    });

    clearSelectedPagesButton.addEventListener('click', () => {
        selectedPages.clear();
        pageSelectionError.hidden = true;
        updatePageSelectionControls();
        toggleCurrentPageButton.focus();
    });

    addSelectedPagesButton.addEventListener('click', async () => {
        if (!selectedPages.size) return;
        addSelectedPagesButton.disabled = true;
        pageSelectionError.hidden = true;
        pageSelectionStatus.textContent = `Adding ${contentUnit} cards…`;
        const pageNumbers = [...selectedPages].sort((first, second) => first - second);
        try {
            const response = await fetch(reader.dataset.pageCardsUrl, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': readCsrfToken(),
                },
                body: JSON.stringify({
                    document_id: Number(reader.dataset.documentId),
                    document_revision: Number(reader.dataset.documentRevision),
                    page_numbers: pageNumbers,
                }),
            });
            let result;
            try {
                result = await response.json();
            } catch {
                throw new Error('The server returned an unreadable response.');
            }
            if (!response.ok) {
                throw new Error(result.error || `Could not add these ${contentUnit}s to the canvas.`);
            }
            if (!Array.isArray(result.items) || !Number.isInteger(result.created_count)) {
                throw new Error(`The server returned invalid ${contentUnit} cards.`);
            }
            if (reader.dataset.embeddedReader === 'true' && window.parent !== window) {
                window.parent.postMessage(
                    {type: 'folio:canvas-items-change', action: 'upsert', items: result.items},
                    window.location.origin,
                );
            }
            selectedPages.clear();
            updatePageSelectionControls();
            const createdText = result.created_count
                ? `Added ${result.created_count} ${contentUnit} card${result.created_count === 1 ? '' : 's'} to the canvas.`
                : `Those ${contentUnit} cards are already on the canvas.`;
            pageSelectionStatus.replaceChildren(document.createTextNode(createdText));
            if (reader.dataset.embeddedReader !== 'true') {
                const link = document.createElement('a');
                link.href = reader.dataset.workspaceUrl;
                link.textContent = ' Open canvas';
                pageSelectionStatus.append(link);
            }
        } catch (error) {
            pageSelectionError.textContent = error.message || `Could not add these ${contentUnit}s to the canvas.`;
            pageSelectionError.hidden = false;
            pageSelectionStatus.textContent = '';
        } finally {
            addSelectedPagesButton.disabled = selectedPages.size === 0;
        }
    });

    const capturePassageSelection = (event) => {
        if (event.type === 'mouseup' && !pageContainer.contains(event.target)) return;
        if (referenceComposer.contains(event.target)) return;
        const selection = window.getSelection();
        if (!selection || selection.isCollapsed || selection.rangeCount !== 1) return;
        const range = selection.getRangeAt(0);
        if (!pageContainer.contains(range.commonAncestorContainer)) return;
        const selectedText = selection.toString().trim();
        if (!selectedText) return;
        if (selectedText.length > 5000) {
            referenceNotice.textContent = 'Select a passage of 5,000 characters or fewer to save it.';
            referenceNotice.hidden = false;
            return;
        }
        openReferenceComposer('passage', selectedText, rangePosition(range));
    };

    reader.addEventListener('mouseup', (event) => {
        window.setTimeout(() => capturePassageSelection(event), 0);
    });
    reader.addEventListener('keyup', (event) => {
        if (event.key === 'Shift' || event.key.startsWith('Arrow')) {
            window.setTimeout(() => capturePassageSelection(event), 0);
        }
    });
    reader.addEventListener('touchend', (event) => {
        window.setTimeout(() => capturePassageSelection(event), 0);
    });

    const findReferenceRange = (reference) => {
        const position = reference.position || {};
        if (position.start && position.end) {
            const startSpan = textItemSpans.get(position.start.item_index);
            const endSpan = textItemSpans.get(position.end.item_index);
            const startNode = startSpan?.firstChild;
            const endNode = endSpan?.firstChild;
            if (
                startNode?.nodeType === Node.TEXT_NODE
                && endNode?.nodeType === Node.TEXT_NODE
                && position.start.offset <= startNode.textContent.length
                && position.end.offset <= endNode.textContent.length
            ) {
                const range = document.createRange();
                range.setStart(startNode, position.start.offset);
                range.setEnd(endNode, position.end.offset);
                if (normalizeQuote(range.toString()) === normalizeQuote(reference.selected_text)) {
                    return range;
                }
            }
        }

        const entries = Array.from(textItemSpans.entries()).sort((a, b) => a[0] - b[0]);
        const textNodes = [];
        let combinedText = '';
        entries.forEach(([, span]) => {
            const node = span.firstChild;
            if (!node || node.nodeType !== Node.TEXT_NODE) return;
            textNodes.push({node, start: combinedText.length, end: combinedText.length + node.textContent.length});
            combinedText += node.textContent;
        });
        const excerptStart = combinedText.indexOf(reference.selected_text);
        if (excerptStart === -1) return null;
        const excerptEnd = excerptStart + reference.selected_text.length;
        const start = textNodes.find((entry) => excerptStart >= entry.start && excerptStart < entry.end);
        const end = textNodes.find((entry) => excerptEnd > entry.start && excerptEnd <= entry.end);
        if (!start || !end) return null;
        const range = document.createRange();
        range.setStart(start.node, excerptStart - start.start);
        range.setEnd(end.node, excerptEnd - end.start);
        return range;
    };

    const drawReferenceHighlight = (range) => {
        referenceLayer.replaceChildren();
        const pageBounds = pageContainer.getBoundingClientRect();
        for (const rect of range.getClientRects()) {
            if (!rect.width || !rect.height) continue;
            const marker = document.createElement('span');
            marker.className = 'pdf-reference-highlight';
            marker.style.left = `${rect.left - pageBounds.left}px`;
            marker.style.top = `${rect.top - pageBounds.top}px`;
            marker.style.width = `${rect.width}px`;
            marker.style.height = `${rect.height}px`;
            referenceLayer.append(marker);
        }
    };

    const restoreInitialReference = async () => {
        if (!initialReference) return;
        activeReference = initialReference;
        const originalPage = initialReference.page_number;
        currentPage = Math.min(pdfDocument.numPages, Math.max(1, originalPage));
        await renderPage();
        if (initialReference.is_stale) {
            const excerpt = initialReference.selected_text
                ? ` Saved excerpt: “${initialReference.selected_text}”`
                : '';
            referenceNotice.textContent = `This source was replaced after the reference was saved. Showing ${contentUnit} ${currentPage}; the original reference was on ${contentUnit} ${originalPage}. Review its saved location before relying on it.${excerpt}`;
            referenceNotice.hidden = false;
            return;
        }
        if (initialReference.kind === 'passage') {
            const passageRange = findReferenceRange(initialReference);
            if (passageRange) {
                drawReferenceHighlight(passageRange);
            } else {
                referenceNotice.textContent = `Opened ${contentUnit} ${currentPage}, but could not relocate the saved passage. Saved excerpt: “${initialReference.selected_text}”`;
                referenceNotice.hidden = false;
            }
        }
    };

    searchForm.addEventListener('submit', async (event) => {
        event.preventDefault();
        const term = searchInput.value.trim();
        if (!term) {
            searchMatches = [];
            activeMatch = -1;
            drawSearchMatches();
            return;
        }
        searchCount.textContent = 'Searching…';
        try {
            await collectSearchMatches(term);
        } catch (error) {
            showError(`Could not search this document: ${error.message}`);
        }
    });

    const moveSearchMatch = async (direction) => {
        if (!searchMatches.length) return;
        activeMatch = (activeMatch + direction + searchMatches.length) % searchMatches.length;
        const match = searchMatches[activeMatch];
        if (match.page !== currentPage) {
            currentPage = match.page;
            await renderPage();
        } else {
            drawSearchMatches();
        }
    };

    previousSearchButton.addEventListener('click', () => {
        moveSearchMatch(-1).catch((error) => showError(`Could not navigate search results: ${error.message}`));
    });

    nextSearchButton.addEventListener('click', () => {
        moveSearchMatch(1).catch((error) => showError(`Could not navigate search results: ${error.message}`));
    });

    pageNumberInput.addEventListener('change', () => {
        const requestedPage = Number.parseInt(pageNumberInput.value, 10);
        if (!Number.isInteger(requestedPage)) {
            pageNumberInput.value = String(currentPage);
            return;
        }
        currentPage = Math.min(pdfDocument.numPages, Math.max(1, requestedPage));
        renderPage().catch((error) => showError(`Could not render this page: ${error.message}`));
    });

    previousButton.addEventListener('click', () => {
        if (currentPage > 1) {
            currentPage -= 1;
            renderPage().catch((error) => showError(`Could not render this page: ${error.message}`));
        }
    });

    nextButton.addEventListener('click', () => {
        if (currentPage < pdfDocument.numPages) {
            currentPage += 1;
            renderPage().catch((error) => showError(`Could not render this page: ${error.message}`));
        }
    });

    reader.querySelector('[data-zoom-in]').addEventListener('click', () => {
        scale = Math.min(3, (scale || fitScale) + 0.2);
        renderPage().catch((error) => showError(`Could not zoom this page: ${error.message}`));
    });

    reader.querySelector('[data-zoom-out]').addEventListener('click', () => {
        scale = Math.max(0.5, (scale || fitScale) - 0.2);
        renderPage().catch((error) => showError(`Could not zoom this page: ${error.message}`));
    });

    reader.querySelector('[data-fit-width]').addEventListener('click', () => {
        scale = 0;
        renderPage().catch((error) => showError(`Could not fit this page: ${error.message}`));
    });

    window.addEventListener('resize', () => {
        if (pdfDocument && scale === 0) {
            renderPage().catch((error) => showError(`Could not resize this page: ${error.message}`));
        }
    });

    closeReaderButton?.addEventListener('click', () => {
        if (window.parent !== window) {
            window.parent.postMessage({type: 'folio:reader-close'}, window.location.origin);
        }
    });

    window.addEventListener('message', (event) => {
        if (event.origin !== window.location.origin || event.data?.type !== 'folio:theme') return;
        if (!['dark', 'light'].includes(event.data.theme)) return;
        document.body.dataset.theme = event.data.theme;
    });

    import(`${PDFJS_BASE_URL}/pdf.min.mjs`).then(async (pdfjs) => {
        pdfjsLib = pdfjs;
        pdfjsLib.GlobalWorkerOptions.workerSrc = `${PDFJS_BASE_URL}/pdf.worker.min.mjs`;
        pdfDocument = await pdfjsLib.getDocument(reader.dataset.pdfUrl).promise;
        pageCount.textContent = String(pdfDocument.numPages);
        if (initialReference) {
            await restoreInitialReference();
        } else {
            await renderPage();
        }
    }).catch((error) => {
        showError(`Unable to open this PDF. ${error.message}`);
    });
}
