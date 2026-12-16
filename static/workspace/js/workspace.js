const root = document.querySelector('[data-workspace]');

if (root) {
    const host = root.querySelector('[data-konva-stage]');
    const canvas = root.querySelector('[data-canvas-container]');
const connectionSvg = root.querySelector('[data-canvas-connections]');
const connectionWorldGroup = root.querySelector('[data-connection-world-group]');
    const grid = root.querySelector('.canvas-grid');
    const saveStatus = root.querySelector('[data-workspace-save-status]');
    const retrySave = root.querySelector('[data-retry-save]');
    const inspector = root.querySelector('[data-document-inspector]');
    const selectionRail = root.querySelector('[data-selection-rail]');
    const readerOverlay = root.querySelector('[data-reader-overlay]');
    const readerFrame = root.querySelector('[data-reader-frame]');
    const emptyState = root.querySelector('[data-canvas-empty]');
    const csrfInput = document.querySelector('input[name="csrfmiddlewaretoken"]');
    const canvasItems = JSON.parse(document.getElementById('workspace-items-data').textContent);
    let canvasConnections = JSON.parse(document.getElementById('workspace-connections-data').textContent);
    const initialCamera = {
        x: JSON.parse(document.getElementById('workspace-camera-x').textContent),
        y: JSON.parse(document.getElementById('workspace-camera-y').textContent),
        zoom: JSON.parse(document.getElementById('workspace-camera-zoom').textContent),
    };

    const selectedIds = new Set();
    const groups = new Map();
    const thumbnails = new Map();
    const connectionNodes = new Map();
    const connectionDataById = new Map();
    const connectionsByItemId = new Map();
    let stage;
    let layer;
    let Konva;
    let pdfjs;
    let saveTimer;
    let saveInProgress = false;
    let saveAgain = false;
    let lastPinchDistance = 0;
    let activeDocument = null;
    let activeConnection = null;
    let thumbnailRefreshTimer;
    const svgNamespace = 'http://www.w3.org/2000/svg';
    const relationshipStyles = {
        related_to: 'related',
        explains: 'explains',
        contradicts: 'contradicts',
        depends_on: 'depends',
        example_of: 'example',
        extends: 'extends',
        causes: 'causes',
    };

    const readCookie = (name) => {
        const prefix = `${name}=`;
        const cookie = document.cookie.split('; ').find((value) => value.startsWith(prefix));
        return cookie ? decodeURIComponent(cookie.slice(prefix.length)) : '';
    };

    const csrfToken = () => csrfInput?.value || readCookie('csrftoken');

    const setSaveStatus = (state, message) => {
        saveStatus.dataset.state = state;
        saveStatus.textContent = message;
        retrySave.hidden = state !== 'error';
    };

    const loadScript = (url) => new Promise((resolve, reject) => {
        const script = document.createElement('script');
        script.src = url;
        script.onload = resolve;
        script.onerror = () => reject(new Error('Could not load the canvas interaction library.'));
        document.head.append(script);
    });

    const themeValue = (name) => getComputedStyle(root).getPropertyValue(name).trim();

    const measure = () => ({
        width: Math.max(1, canvas.clientWidth),
        height: Math.max(1, canvas.clientHeight),
    });

    const updateGrid = () => {
        const scale = stage.scaleX();
        const step = Math.max(18, Math.min(112, 56 * scale));
        grid.style.backgroundSize = `${step}px ${step}px`;
        grid.style.backgroundPosition = `${stage.x() % step}px ${stage.y() % step}px`;
    };

    const updateZoomLabel = () => {
        root.querySelector('[data-zoom-label]').textContent = `${Math.round(stage.scaleX() * 100)}%`;
        updateGrid();
        updateConnectionTransform();
    };

    const updateConnectionTransform = () => {
        if (!stage || !connectionWorldGroup) return;
        connectionWorldGroup.setAttribute(
            'transform',
            `translate(${stage.x()} ${stage.y()}) scale(${stage.scaleX()})`,
        );
    };

    const addConnectionToDocumentIndex = (connection) => {
        [connection.source_item_id, connection.target_item_id].forEach((itemId) => {
            if (!connectionsByItemId.has(itemId)) connectionsByItemId.set(itemId, new Set());
            connectionsByItemId.get(itemId).add(connection.id);
        });
    };

    const connectionForItem = (itemId) => canvasConnections.filter(
        (connection) => connection.source_item_id === itemId || connection.target_item_id === itemId,
    );

    const svgElement = (name, attributes = {}) => {
        const element = document.createElementNS(svgNamespace, name);
        Object.entries(attributes).forEach(([key, value]) => element.setAttribute(key, value));
        return element;
    };

    const connectionGeometry = (connection) => {
        const source = canvasItems.find((item) => item.id === connection.source_item_id);
        const target = canvasItems.find((item) => item.id === connection.target_item_id);
        const sourceGroup = groups.get(connection.source_item_id);
        const targetGroup = groups.get(connection.target_item_id);
        if (!source || !target || !sourceGroup || !targetGroup) return null;

        const sourceCenter = {
            x: sourceGroup.x() + source.width / 2,
            y: sourceGroup.y() + source.height / 2,
        };
        const targetCenter = {
            x: targetGroup.x() + target.width / 2,
            y: targetGroup.y() + target.height / 2,
        };
        if (connection.source_item_id === connection.target_item_id) {
            const x = sourceGroup.x() + source.width;
            const y = sourceGroup.y() + source.height / 2;
            return {
                path: `M ${x} ${y - 38} C ${x + 112} ${y - 96}, ${x + 112} ${y + 96}, ${x} ${y + 38}`,
                label: {x: x + 80, y},
            };
        }

        const dx = targetCenter.x - sourceCenter.x;
        const dy = targetCenter.y - sourceCenter.y;
        const distance = Math.max(1, Math.hypot(dx, dy));
        const ux = dx / distance;
        const uy = dy / distance;
        const sourceEdge = Math.min(
            source.width / 2 / Math.max(Math.abs(ux), 0.0001),
            source.height / 2 / Math.max(Math.abs(uy), 0.0001),
        );
        const targetEdge = Math.min(
            target.width / 2 / Math.max(Math.abs(ux), 0.0001),
            target.height / 2 / Math.max(Math.abs(uy), 0.0001),
        );
        const start = {x: sourceCenter.x + ux * sourceEdge, y: sourceCenter.y + uy * sourceEdge};
        const end = {x: targetCenter.x - ux * targetEdge, y: targetCenter.y - uy * targetEdge};
        const bend = Math.min(140, Math.max(54, distance * 0.2));
        const normal = {x: -uy, y: ux};
        const control1 = {
            x: start.x + dx * 0.34 + normal.x * bend,
            y: start.y + dy * 0.34 + normal.y * bend,
        };
        const control2 = {
            x: end.x - dx * 0.34 + normal.x * bend,
            y: end.y - dy * 0.34 + normal.y * bend,
        };
        return {
            path: `M ${start.x} ${start.y} C ${control1.x} ${control1.y}, ${control2.x} ${control2.y}, ${end.x} ${end.y}`,
            label: {
                x: (start.x + end.x) / 2 + normal.x * bend * 0.75,
                y: (start.y + end.y) / 2 + normal.y * bend * 0.75,
            },
        };
    };

    const updateConnectionNode = (connection) => {
        const node = connectionNodes.get(connection.id);
        const geometry = connectionGeometry(connection);
        if (!node || !geometry) return;
        node.querySelector('[data-visible-path]').setAttribute('d', geometry.path);
        node.querySelector('[data-hit-path]').setAttribute('d', geometry.path);
        const label = node.querySelector('[data-svg-connection-label]');
        label.setAttribute('x', geometry.label.x);
        label.setAttribute('y', geometry.label.y);
    };

    const updateConnectionsForItem = (itemId) => {
        const ids = connectionsByItemId.get(itemId);
        if (!ids) return;
        ids.forEach((id) => {
            const connection = connectionDataById.get(id);
            if (connection) updateConnectionNode(connection);
        });
    };

    const renderConnections = () => {
        connectionWorldGroup.replaceChildren();
        connectionNodes.clear();
        connectionDataById.clear();
        connectionsByItemId.clear();
        canvasConnections.forEach((connection) => {
            addConnectionToDocumentIndex(connection);
            connectionDataById.set(connection.id, connection);
            const style = relationshipStyles[connection.relationship_type] || 'related';
            const node = svgElement('g', {
                class: `canvas-connection relationship-${style}${activeConnection?.id === connection.id ? ' is-selected' : ''}`,
                'data-connection-id': connection.id,
                role: 'button',
                tabindex: '0',
                'aria-label': `${connection.relationship_type_display}: ${connection.source.document_title}, page ${connection.source.page_number} to ${connection.target.document_title}, page ${connection.target.page_number}`,
            });
            const visiblePath = svgElement('path', {'data-visible-path': '', class: 'canvas-connection-line'});
            const hitPath = svgElement('path', {'data-hit-path': '', class: 'canvas-connection-hit'});
            if (connection.is_directional) {
                visiblePath.setAttribute('marker-end', 'url(#canvas-connection-arrow)');
            }
            const label = svgElement('text', {
                'data-svg-connection-label': '',
                class: 'canvas-connection-label',
                'text-anchor': 'middle',
            });
            label.textContent = connection.relationship_type_display;
            node.append(visiblePath, hitPath, label);
            node.addEventListener('click', () => showConnectionInspector(connection));
            node.addEventListener('keydown', (event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    showConnectionInspector(connection);
                }
            });
            connectionWorldGroup.append(node);
            connectionNodes.set(connection.id, node);
            updateConnectionNode(connection);
        });
        updateConnectionTransform();
    };

    const cameraState = () => {
        const size = measure();
        return {
            x: stage.x() - size.width / 2,
            y: stage.y() - size.height / 2,
            zoom: stage.scaleX(),
        };
    };

    const buildSavePayload = () => ({
        camera: cameraState(),
        items: [...groups.entries()].map(([id, group]) => ({
            id: Number(id),
            x: group.x(),
            y: group.y(),
            z_index: Math.max(0, Math.round(group.getZIndex())),
        })),
    });

    const saveState = async () => {
        if (saveInProgress) {
            saveAgain = true;
            return;
        }
        saveInProgress = true;
        setSaveStatus('saving', 'Saving arrangement…');
        try {
            const response = await fetch(root.dataset.stateUrl, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken(),
                },
                body: JSON.stringify(buildSavePayload()),
            });
            let result;
            try {
                result = await response.json();
            } catch {
                throw new Error('The server returned an unreadable response.');
            }
            if (!response.ok || result.saved !== true) {
                throw new Error(result.error || 'The workspace could not be saved.');
            }
            setSaveStatus('saved', 'Arrangement saved');
        } catch (error) {
            setSaveStatus('error', `Not saved · ${error.message}`);
        } finally {
            saveInProgress = false;
            if (saveAgain) {
                saveAgain = false;
                saveState();
            }
        }
    };

    const scheduleSave = () => {
        window.clearTimeout(saveTimer);
        setSaveStatus('saving', 'Changes pending…');
        retrySave.hidden = true;
        saveTimer = window.setTimeout(saveState, 500);
    };

    const drawPreview = (group, item, width) => {
        const previewY = 54;
        const previewWidth = width - 28;
        const previewHeight = 142;
        const paper = themeValue('--field-surface');
        const line = themeValue('--workspace-line');
        const accent = themeValue('--workspace-accent');

        group.add(new Konva.Rect({
            x: 14, y: previewY, width: previewWidth, height: previewHeight,
            fill: paper, stroke: line, strokeWidth: 1, cornerRadius: 1,
        }));

        const thumbnail = thumbnails.get(item.id);
        if (thumbnail) {
            const image = new Konva.Image({
                x: 18, y: previewY + 4, image: thumbnail,
                width: previewWidth - 8, height: previewHeight - 8,
                listening: false,
            });
            group.add(image);
            return;
        }

        group.add(new Konva.Text({
            x: 27, y: previewY + 16, text: 'FOLIO / STUDY MATERIAL',
            fontFamily: 'DM Mono, Consolas, monospace', fontSize: 7,
            fill: accent, letterSpacing: 1, listening: false,
        }));
        const widths = [0.82, 0.68, 0.9, 0.58, 0.76, 0.87];
        widths.forEach((ratio, index) => {
            group.add(new Konva.Rect({
                x: 27, y: previewY + 38 + index * 12,
                width: (previewWidth - 28) * ratio, height: index === 0 ? 3 : 2,
                fill: line, opacity: index === 0 ? 0.95 : 0.72, listening: false,
            }));
        });
        group.add(new Konva.Text({
            x: 27, y: previewY + 119,
            text: item.page_count ? `${String(item.page_count).padStart(2, '0')} PAGES` : 'PDF DOCUMENT',
            fontFamily: 'DM Mono, Consolas, monospace', fontSize: 7,
            fill: themeValue('--workspace-muted'), listening: false,
        }));
    };

    const selectItems = (ids) => {
        selectedIds.clear();
        ids.forEach((id) => selectedIds.add(id));
        activeConnection = null;
        connectionNodes.forEach((node) => node.classList.remove('is-selected'));
        groups.forEach((group, id) => {
            const outline = group.findOne('.selection-outline');
            outline.visible(selectedIds.has(Number(id)));
        });
        selectionRail.hidden = selectedIds.size === 0;
        root.querySelector('[data-selection-count]').textContent = String(selectedIds.size);
        if (selectedIds.size === 1) {
            activeDocument = canvasItems.find((item) => item.id === [...selectedIds][0]) || null;
            showInspector(activeDocument);
        } else {
            activeDocument = null;
            inspector.hidden = true;
        }
        layer.batchDraw();
    };

    const showInspector = (item) => {
        if (!item) {
            inspector.hidden = true;
            return;
        }
        activeConnection = null;
        root.querySelector('[data-inspector-document-content]').hidden = false;
        root.querySelector('[data-inspector-connection-details]').hidden = true;
        inspector.hidden = false;
        root.querySelector('[data-inspector-index]').textContent = String(item.id).padStart(3, '0');
        root.querySelector('[data-inspector-title]').textContent = item.title;
        root.querySelector('[data-inspector-filename]').textContent = item.filename;
        root.querySelector('[data-inspector-pages]').textContent = item.page_count ?? '—';
        root.querySelector('[data-inspector-size]').textContent = formatFileSize(item.file_size);
        root.querySelector('[data-inspector-date]').textContent = new Date(item.created_at).toLocaleDateString();
        root.querySelector('[data-manage-document]').href = item.manage_url;

        const connections = connectionForItem(item.id);
        const connectionList = root.querySelector('[data-inspector-connected-list]');
        connectionList.replaceChildren();
        root.querySelector('[data-inspector-connection-count]').textContent = String(connections.length);
        root.querySelector('[data-inspector-connected-empty]').hidden = connections.length > 0;
        connections.forEach((connection) => {
            const isSourceDocument = connection.source_item_id === item.id;
            const reference = isSourceDocument ? connection.target : connection.source;
            const listItem = document.createElement('li');
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = `${connection.relationship_type_display} · ${reference.document_title} · p. ${reference.page_number}`;
            button.addEventListener('click', () => openReference(reference));
            listItem.append(button);
            if (reference.selected_text) {
                const excerpt = document.createElement('span');
                excerpt.textContent = reference.selected_text;
                listItem.append(excerpt);
            }
            connectionList.append(listItem);
        });
    };

    const showConnectionInspector = (connection) => {
        activeConnection = connection;
        connectionNodes.forEach((node, id) => {
            node.classList.toggle('is-selected', id === connection.id);
        });
        activeDocument = null;
        selectedIds.clear();
        groups.forEach((group) => group.findOne('.selection-outline').visible(false));
        selectionRail.hidden = true;
        root.querySelector('[data-inspector-document-content]').hidden = true;
        const details = root.querySelector('[data-inspector-connection-details]');
        details.hidden = false;
        inspector.hidden = false;
        root.querySelector('[data-connection-type]').textContent = connection.relationship_type_display;
        root.querySelector('[data-connection-label]').textContent = connection.label || 'Untitled connection';
        root.querySelector('[data-connection-explanation]').textContent = connection.explanation || 'No explanation provided.';

        [['source', connection.source], ['target', connection.target]].forEach(([side, reference]) => {
            root.querySelector(`[data-connection-${side}-title]`).textContent = reference.document_title;
            const staleSuffix = reference.is_stale ? ' · PDF replaced, check reference' : '';
            root.querySelector(`[data-connection-${side}-meta]`).textContent =
                `${reference.kind === 'page' ? 'Page reference' : 'Passage reference'} · page ${reference.page_number}${staleSuffix}`;
            const excerpt = root.querySelector(`[data-connection-${side}-excerpt]`);
            excerpt.textContent = reference.selected_text || '';
            excerpt.hidden = !reference.selected_text;
        });

        const createdAt = new Date(connection.created_at);
        const createdDate = Number.isNaN(createdAt.getTime()) ? '' : createdAt.toLocaleString();
        root.querySelector('[data-connection-created]').textContent =
            `Created ${createdDate}${connection.created_by ? ` by ${connection.created_by}` : ''}`;
    };

    const formatFileSize = (bytes) => {
        if (!bytes) return '0 bytes';
        const units = ['bytes', 'KB', 'MB', 'GB'];
        const index = Math.min(units.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)));
        return `${(bytes / (1024 ** index)).toFixed(index ? 1 : 0)} ${units[index]}`;
    };

    const openReader = (item, hash = '') => {
        if (!item) return;
        window.clearTimeout(saveTimer);
        saveState();
        activeDocument = item;
        root.querySelector('[data-overlay-document-title]').textContent = item.title.toUpperCase();
        readerFrame.src = `${item.reader_url}?embed=1&workspace=1${hash}`;
        readerOverlay.hidden = false;
        root.querySelector('[data-close-reader]').focus();
    };

    const openReference = (reference) => {
        root.querySelector('[data-overlay-document-title]').textContent = reference.document_title.toUpperCase();
        readerFrame.src = reference.url;
        readerOverlay.hidden = false;
        root.querySelector('[data-close-reader]').focus();
    };

    const syncConnection = (connection) => {
        const sourceItem = canvasItems.find((item) => item.document_id === connection.source.document_id);
        const targetItem = canvasItems.find((item) => item.document_id === connection.target.document_id);
        if (!sourceItem || !targetItem) return;
        const updated = {
            ...connection,
            source_item_id: sourceItem.id,
            target_item_id: targetItem.id,
        };
        const index = canvasConnections.findIndex((item) => item.id === updated.id);
        if (index >= 0) canvasConnections[index] = updated;
        else canvasConnections.push(updated);
        renderConnections();
        if (activeConnection?.id === updated.id) showConnectionInspector(updated);
        if (activeDocument) showInspector(activeDocument);
    };

    const deleteConnection = async (connection) => {
        if (!window.confirm('Delete this connection? Its references and documents will remain.')) return;
        try {
            const response = await fetch(connection.detail_url, {
                method: 'DELETE',
                credentials: 'same-origin',
                headers: {'X-CSRFToken': csrfToken()},
            });
            let result;
            try {
                result = await response.json();
            } catch {
                throw new Error('The server returned an unreadable response.');
            }
            if (!response.ok || result.deleted !== true) {
                throw new Error(result.error || 'Could not delete this connection.');
            }
            canvasConnections = canvasConnections.filter((item) => item.id !== connection.id);
            activeConnection = null;
            renderConnections();
            if (activeDocument) showInspector(activeDocument);
            else inspector.hidden = true;
            setSaveStatus('saved', 'Connection deleted');
        } catch (error) {
            setSaveStatus('error', error.message);
        }
    };

    const closeReader = () => {
        readerOverlay.hidden = true;
        readerFrame.src = 'about:blank';
        host.focus({preventScroll: true});
    };

    const confirmDelete = async (items) => {
        if (!items.length) return;
        const description = items.length === 1
            ? `Delete “${items[0].title}”?`
            : `Delete these ${items.length} documents?`;
        if (!window.confirm(`${description} This cannot be undone.`)) return;

        setSaveStatus('saving', 'Deleting documents…');
        try {
            const responses = await Promise.all(items.map((item) => fetch(item.delete_url, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {'X-CSRFToken': csrfToken()},
            })));
            if (responses.some((response) => !response.ok)) {
                throw new Error('Some documents could not be deleted. Refresh and try again.');
            }
            window.location.reload();
        } catch (error) {
            setSaveStatus('error', error.message);
        }
    };

    const setScaleAt = (nextScale, point) => {
        const size = measure();
        const oldScale = stage.scaleX();
        const scale = Math.max(0.15, Math.min(2.4, nextScale));
        const anchor = point || {x: size.width / 2, y: size.height / 2};
        const worldPoint = {
            x: (anchor.x - stage.x()) / oldScale,
            y: (anchor.y - stage.y()) / oldScale,
        };
        stage.scale({x: scale, y: scale});
        stage.position({
            x: anchor.x - worldPoint.x * scale,
            y: anchor.y - worldPoint.y * scale,
        });
        layer.batchDraw();
        updateZoomLabel();
        scheduleSave();
        scheduleThumbnailRefresh();
    };

    const fitOverview = () => {
        if (!canvasItems.length) {
            resetCamera();
            return;
        }
        const size = measure();
        const bounds = canvasItems.reduce((area, item) => {
            area.left = Math.min(area.left, item.position_x);
            area.top = Math.min(area.top, item.position_y);
            area.right = Math.max(area.right, item.position_x + item.width);
            area.bottom = Math.max(area.bottom, item.position_y + item.height);
            return area;
        }, {left: Infinity, top: Infinity, right: -Infinity, bottom: -Infinity});
        const worldWidth = bounds.right - bounds.left;
        const worldHeight = bounds.bottom - bounds.top;
        const scale = Math.max(.15, Math.min(
            1.25,
            (size.width - 180) / worldWidth,
            (size.height - 180) / worldHeight,
        ));
        stage.scale({x: scale, y: scale});
        stage.position({
            x: size.width / 2 - (bounds.left + worldWidth / 2) * scale,
            y: size.height / 2 - (bounds.top + worldHeight / 2) * scale,
        });
        layer.batchDraw();
        updateZoomLabel();
        scheduleSave();
        scheduleThumbnailRefresh();
    };

    const resetCamera = () => {
        const size = measure();
        stage.scale({x: 1, y: 1});
        stage.position({x: size.width / 2, y: size.height / 2});
        layer.batchDraw();
        updateZoomLabel();
        scheduleSave();
        scheduleThumbnailRefresh();
    };

    const scheduleThumbnailRefresh = () => {
        window.clearTimeout(thumbnailRefreshTimer);
        thumbnailRefreshTimer = window.setTimeout(renderVisibleThumbnails, 180);
    };

    const renderThumbnail = async (item, group) => {
        group.setAttr('thumbnailStarted', true);
        try {
            if (!pdfjs) {
                pdfjs = await import('https://cdnjs.cloudflare.com/ajax/libs/pdf.js/4.10.38/pdf.min.mjs');
                pdfjs.GlobalWorkerOptions.workerSrc = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/4.10.38/pdf.worker.min.mjs';
            }
            const pdfDocument = await pdfjs.getDocument({url: item.file_url, withCredentials: true}).promise;
            const page = await pdfDocument.getPage(1);
            const base = page.getViewport({scale: 1});
            const scale = Math.min(218 / base.width, 132 / base.height);
            const viewport = page.getViewport({scale});
            const preview = document.createElement('canvas');
            preview.width = Math.ceil(viewport.width);
            preview.height = Math.ceil(viewport.height);
            const context = preview.getContext('2d');
            await page.render({canvasContext: context, viewport}).promise;
            thumbnails.set(item.id, preview);
            const currentGroup = groups.get(item.id);
            if (currentGroup) {
                const position = currentGroup.position();
                const zIndex = currentGroup.getZIndex();
                currentGroup.destroy();
                const replacement = createDocumentObject(item);
                replacement.position(position);
                replacement.setAttr('thumbnailStarted', true);
                groups.set(item.id, replacement);
                layer.add(replacement);
                replacement.setZIndex(Math.min(zIndex, layer.getChildren().length - 1));
                layer.batchDraw();
                updateConnectionsForItem(item.id);
            }
            await pdfDocument.destroy();
        } catch {
            group.setAttr('thumbnailFailed', true);
        }
    };

    const renderVisibleThumbnails = () => {
        if (!stage) return;
        const size = measure();
        const scale = stage.scaleX();
        const left = -stage.x() / scale - 420;
        const top = -stage.y() / scale - 420;
        const right = (size.width - stage.x()) / scale + 420;
        const bottom = (size.height - stage.y()) / scale + 420;
        canvasItems.forEach((item) => {
            const group = groups.get(item.id);
            if (!group || group.getAttr('thumbnailStarted') || thumbnails.has(item.id)) return;
            if (
                item.position_x + item.width < left
                || item.position_x > right
                || item.position_y + item.height < top
                || item.position_y > bottom
            ) return;
            renderThumbnail(item, group);
        });
    };

    const createDocumentObject = (item) => {
        const width = item.width;
        const height = item.height;
        const accent = themeValue('--workspace-accent');
        const line = themeValue('--workspace-line');
        const panel = themeValue('--workspace-panel-solid');
        const ink = themeValue('--workspace-ink');
        const muted = themeValue('--workspace-muted');
        const group = new Konva.Group({
            x: item.position_x,
            y: item.position_y,
            width,
            height,
            draggable: true,
            id: `document-${item.id}`,
            name: 'document-object',
        });

        group.add(new Konva.Rect({
            width, height, fill: panel, stroke: line, strokeWidth: 1,
            shadowColor: '#000000', shadowBlur: 24, shadowOpacity: .13, shadowOffset: {x: 0, y: 12},
            listening: true,
        }));
        group.add(new Konva.Rect({
            x: 0, y: 0, width, height: 3, fill: accent, listening: false,
        }));
        group.add(new Konva.Text({
            x: 14, y: 16, text: 'FOLIO / PDF', fill: accent,
            fontFamily: 'DM Mono, Consolas, monospace', fontSize: 8, letterSpacing: 1,
            listening: false,
        }));
        group.add(new Konva.Text({
            x: width - 78, y: 16, width: 64,
            text: `${String(item.id).padStart(3, '0')} / MATERIAL`,
            align: 'right', fill: muted,
            fontFamily: 'DM Mono, Consolas, monospace', fontSize: 7, letterSpacing: .5,
            listening: false,
        }));

        drawPreview(group, item, width);

        group.add(new Konva.Text({
            x: 15, y: 210, width: width - 30, height: 49,
            text: item.title, fill: ink,
            fontFamily: 'DM Serif Display, Georgia, serif', fontSize: 19,
            lineHeight: 1.12, ellipsis: true, wrap: 'word',
            listening: false,
        }));
        group.add(new Konva.Text({
            x: 15, y: 263, width: width - 30,
            text: `${item.page_count ?? '—'} PAGES  ·  ${formatFileSize(item.file_size).toUpperCase()}`,
            fill: muted, fontFamily: 'DM Mono, Consolas, monospace',
            fontSize: 7, letterSpacing: .4, listening: false,
        }));
        group.add(new Konva.Line({
            points: [15, height - 44, width - 15, height - 44],
            stroke: line, strokeWidth: 1, listening: false,
        }));
        group.add(new Konva.Text({
            x: 15, y: height - 32, text: 'OPEN READER',
            fill: accent, fontFamily: 'DM Mono, Consolas, monospace',
            fontSize: 8, letterSpacing: .8, name: 'open-hit', listening: true,
        }));
        group.add(new Konva.Text({
            x: width - 35, y: height - 36, text: '↗',
            fill: accent, fontFamily: 'Arial, sans-serif', fontSize: 14,
            name: 'open-hit', listening: true,
        }));
        group.add(new Konva.Rect({
            x: 0, y: 0, width, height,
            fill: 'rgba(0,0,0,0)', name: 'selection-outline',
            stroke: accent, strokeWidth: 2, visible: selectedIds.has(item.id),
            listening: false,
        }));

        group.on('click tap', (event) => {
            const source = event.target;
            if (source.name() === 'open-hit') {
                event.cancelBubble = true;
                openReader(item);
                return;
            }
            const original = event.evt || {};
            const multi = original.ctrlKey || original.metaKey || original.shiftKey;
            if (multi && selectedIds.has(item.id)) {
                const next = new Set(selectedIds);
                next.delete(item.id);
                selectItems(next);
            } else if (multi) {
                selectItems(new Set([...selectedIds, item.id]));
            } else if (!selectedIds.has(item.id)) {
                selectItems(new Set([item.id]));
            }
        });

        group.on('dblclick dbltap', (event) => {
            event.cancelBubble = true;
            openReader(item);
        });
        group.on('contextmenu', (event) => {
            event.evt.preventDefault();
            selectItems(new Set([item.id]));
        });

        let dragStart = null;
        let siblingPositions = new Map();
        group.on('dragstart', () => {
            if (!selectedIds.has(item.id)) selectItems(new Set([item.id]));
            dragStart = {x: group.x(), y: group.y()};
            siblingPositions = new Map(
                [...selectedIds]
                    .filter((id) => id !== item.id)
                    .map((id) => {
                        const sibling = groups.get(id);
                        return [id, {x: sibling.x(), y: sibling.y()}];
                    }),
            );
            canvas.classList.add('is-panning');
        });
        group.on('dragmove', () => {
            if (!dragStart) return;
            const dx = group.x() - dragStart.x;
            const dy = group.y() - dragStart.y;
            siblingPositions.forEach((position, id) => {
                const sibling = groups.get(id);
                if (sibling) {
                    sibling.position({x: position.x + dx, y: position.y + dy});
                    updateConnectionsForItem(id);
                }
            });
            updateConnectionsForItem(item.id);
            layer.batchDraw();
            scheduleThumbnailRefresh();
        });
        group.on('dragend', () => {
            dragStart = null;
            siblingPositions.clear();
            canvas.classList.remove('is-panning');
            scheduleSave();
            scheduleThumbnailRefresh();
        });
        group.on('mouseenter', () => { host.style.cursor = 'pointer'; });
        group.on('mouseleave', () => { host.style.cursor = 'grab'; });

        return group;
    };

    const renderObjects = () => {
        const positions = new Map(
            [...groups.entries()].map(([id, group]) => [
                id,
                {x: group.x(), y: group.y(), zIndex: group.getZIndex()},
            ]),
        );
        layer.destroyChildren();
        groups.clear();
        canvasItems.forEach((item) => {
            const group = createDocumentObject(item);
            const position = positions.get(item.id);
            groups.set(item.id, group);
            layer.add(group);
            group.position(position || {x: item.position_x, y: item.position_y});
            group.setZIndex(Math.max(0, position ? position.zIndex : item.z_index));
        });
        layer.batchDraw();
    };

    const clearSelection = () => selectItems(new Set());

    const onKeyDown = (event) => {
        if (readerOverlay && !readerOverlay.hidden) {
            if (event.key === 'Escape') closeReader();
            return;
        }
        const target = event.target;
        if (target instanceof HTMLElement && (
            target.isContentEditable
            || ['INPUT', 'TEXTAREA', 'SELECT', 'BUTTON', 'A'].includes(target.tagName)
        )) return;
        if (event.key === 'Escape') clearSelection();
        else if ((event.key === 'Delete' || event.key === 'Backspace') && selectedIds.size) {
            event.preventDefault();
            confirmDelete(canvasItems.filter((item) => selectedIds.has(item.id)));
        } else if (event.key === '+' || event.key === '=') {
            setScaleAt(stage.scaleX() * 1.15);
        } else if (event.key === '-') {
            setScaleAt(stage.scaleX() / 1.15);
        } else if (event.key === '0') {
            fitOverview();
        } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'a') {
            event.preventDefault();
            selectItems(new Set(canvasItems.map((item) => item.id)));
        }
    };

    const pointDistance = (first, second) => Math.hypot(
        first.clientX - second.clientX,
        first.clientY - second.clientY,
    );

    const pointCenter = (first, second) => {
        const bounds = host.getBoundingClientRect();
        return {
            x: (first.clientX + second.clientX) / 2 - bounds.left,
            y: (first.clientY + second.clientY) / 2 - bounds.top,
        };
    };

    const onTouchMove = (event) => {
        if (event.touches.length !== 2) return;
        event.preventDefault();
        stage.stopDrag();
        const distance = pointDistance(event.touches[0], event.touches[1]);
        const center = pointCenter(event.touches[0], event.touches[1]);
        if (lastPinchDistance > 0) {
            setScaleAt(stage.scaleX() * distance / lastPinchDistance, center);
        }
        lastPinchDistance = distance;
    };

    const init = async () => {
        await loadScript('https://cdn.jsdelivr.net/npm/konva@9.3.18/konva.min.js');
        Konva = window.Konva;
        if (!Konva) throw new Error('Konva did not initialize.');
        const size = measure();
        stage = new Konva.Stage({
            container: host,
            width: size.width,
            height: size.height,
            draggable: true,
        });
        layer = new Konva.Layer();
        stage.add(layer);
        stage.scale({x: initialCamera.zoom || 1, y: initialCamera.zoom || 1});
        stage.position({
            x: size.width / 2 + initialCamera.x,
            y: size.height / 2 + initialCamera.y,
        });
        renderObjects();
        renderConnections();
        updateZoomLabel();
        emptyState.hidden = canvasItems.length > 0;

        stage.on('dragstart', (event) => {
            if (event.target === stage) canvas.classList.add('is-panning');
        });
        stage.on('dragend', (event) => {
            canvas.classList.remove('is-panning');
            if (event.target === stage) {
                scheduleSave();
                scheduleThumbnailRefresh();
            }
        });
        stage.on('dragmove', () => {
            updateGrid();
            updateConnectionTransform();
            scheduleThumbnailRefresh();
        });
        stage.on('click tap', (event) => {
            if (event.target === stage) {
                const original = event.evt || {};
                if (!original.ctrlKey && !original.metaKey) clearSelection();
            }
        });
        stage.on('wheel', (event) => {
            event.evt.preventDefault();
            const pointer = stage.getPointerPosition();
            setScaleAt(stage.scaleX() * (event.evt.deltaY > 0 ? .92 : 1.08), pointer);
        });

        host.addEventListener('touchmove', onTouchMove, {passive: false});
        host.addEventListener('touchend', () => { lastPinchDistance = 0; });
        host.addEventListener('wheel', (event) => event.preventDefault(), {passive: false});
        root.querySelector('[data-zoom-in]').addEventListener('click', () => setScaleAt(stage.scaleX() * 1.2));
        root.querySelector('[data-zoom-out]').addEventListener('click', () => setScaleAt(stage.scaleX() / 1.2));
        root.querySelector('[data-fit-overview]').addEventListener('click', fitOverview);
        root.querySelector('[data-reset-camera]').addEventListener('click', resetCamera);
        root.querySelector('[data-clear-selection]').addEventListener('click', clearSelection);
        root.querySelector('[data-delete-selection]').addEventListener('click', () => {
            confirmDelete(canvasItems.filter((item) => selectedIds.has(item.id)));
        });
        root.querySelector('[data-delete-document]').addEventListener('click', () => {
            if (activeDocument) confirmDelete([activeDocument]);
        });
        root.querySelector('[data-open-reader]').addEventListener('click', () => openReader(activeDocument));
        root.querySelector('[data-connect-references]').addEventListener('click', () => {
            openReader(activeDocument, '#connections');
        });
        root.querySelector('[data-open-source-reference]').addEventListener('click', () => {
            if (activeConnection) openReference(activeConnection.source);
        });
        root.querySelector('[data-open-target-reference]').addEventListener('click', () => {
            if (activeConnection) openReference(activeConnection.target);
        });
        root.querySelector('[data-edit-canvas-connection]').addEventListener('click', () => {
            if (!activeConnection) return;
            const item = canvasItems.find((canvasItem) => canvasItem.id === activeConnection.source_item_id);
            openReader(item, '#connections');
        });
        root.querySelector('[data-delete-canvas-connection]').addEventListener('click', () => {
            if (activeConnection) deleteConnection(activeConnection);
        });
        root.querySelector('[data-inspector-close]').addEventListener('click', clearSelection);
        root.querySelector('[data-close-reader]').addEventListener('click', closeReader);
        retrySave.addEventListener('click', saveState);
        root.querySelector('[data-workspace-menu-toggle]').addEventListener('click', (event) => {
            const menu = root.querySelector('[data-workspace-navigation]');
            const expanded = event.currentTarget.getAttribute('aria-expanded') === 'true';
            event.currentTarget.setAttribute('aria-expanded', String(!expanded));
            event.currentTarget.setAttribute('aria-label', expanded ? 'Open workspace menu' : 'Close workspace menu');
            menu.classList.toggle('is-open', !expanded);
        });
        readerFrame.addEventListener('load', () => {
            if (readerFrame.contentWindow && !readerOverlay.hidden) {
                readerFrame.contentWindow.postMessage(
                    {type: 'folio:theme', theme: document.body.dataset.theme || 'dark'},
                    window.location.origin,
                );
            }
        });
        window.addEventListener('message', (event) => {
            if (event.origin !== window.location.origin || event.source !== readerFrame.contentWindow) return;
            if (event.data?.type === 'folio:reader-close') closeReader();
            if (event.data?.type === 'folio:connection-change') {
                if (event.data.action === 'upsert' && event.data.connection) {
                    syncConnection(event.data.connection);
                } else if (event.data.action === 'delete' && Number.isInteger(event.data.connectionId)) {
                    canvasConnections = canvasConnections.filter(
                        (connection) => connection.id !== event.data.connectionId,
                    );
                    if (activeConnection?.id === event.data.connectionId) {
                        activeConnection = null;
                        inspector.hidden = true;
                    }
                    renderConnections();
                    if (activeDocument) showInspector(activeDocument);
                }
            }
        });
        window.addEventListener('folio:themechange', () => {
            renderObjects();
            if (!readerOverlay.hidden && readerFrame.contentWindow) {
                readerFrame.contentWindow.postMessage(
                    {type: 'folio:theme', theme: document.body.dataset.theme || 'dark'},
                    window.location.origin,
                );
            }
        });
        window.addEventListener('keydown', onKeyDown);

        const resizeObserver = new ResizeObserver(() => {
            const nextSize = measure();
            const camera = cameraState();
            stage.size(nextSize);
            stage.position({
                x: nextSize.width / 2 + camera.x,
                y: nextSize.height / 2 + camera.y,
            });
            layer.batchDraw();
            updateZoomLabel();
        });
        resizeObserver.observe(canvas);
        host.focus();
        scheduleThumbnailRefresh();
    };

    init().catch((error) => {
        setSaveStatus('error', `Workspace unavailable · ${error.message}`);
        retrySave.hidden = true;
        host.setAttribute('aria-label', `${host.getAttribute('aria-label')} ${error.message}`);
    });
}
