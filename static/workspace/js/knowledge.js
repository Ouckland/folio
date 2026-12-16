const root = document.querySelector('[data-knowledge-explorer]');

if (root) {
    const svg = root.querySelector('[data-knowledge-map]');
    const edgeLayer = root.querySelector('[data-map-edges]');
    const documentLayer = root.querySelector('[data-map-documents]');
    const emptyState = root.querySelector('[data-knowledge-map-empty]');
    const resetFocusButton = root.querySelector('[data-reset-focus]');
    const documents = JSON.parse(document.getElementById('knowledge-documents-data').textContent);
    const connections = JSON.parse(document.getElementById('knowledge-connections-data').textContent);
    const referenceResults = JSON.parse(document.getElementById('knowledge-reference-results-data').textContent);
    const documentById = new Map(documents.map((item) => [item.id, item]));
    const connectionById = new Map(connections.map((item) => [item.id, item]));
    const referenceById = new Map();
    let focusedDocumentId = null;
    let focusedReferenceId = null;
    let selectedConnectionId = null;

    connections.forEach((connection) => {
        referenceById.set(connection.source.id, connection.source);
        referenceById.set(connection.target.id, connection.target);
    });
    referenceResults.forEach((reference) => referenceById.set(reference.id, reference));

    const namespace = 'http://www.w3.org/2000/svg';
    const createSvgElement = (name, attributes = {}) => {
        const element = document.createElementNS(namespace, name);
        Object.entries(attributes).forEach(([key, value]) => element.setAttribute(key, value));
        return element;
    };

    const setPanel = (name) => {
        root.querySelector('[data-explorer-default]').hidden = name !== 'default';
        root.querySelector('[data-explorer-document]').hidden = name !== 'document';
        root.querySelector('[data-explorer-connection]').hidden = name !== 'connection';
        root.querySelector('[data-explorer-reference]').hidden = name !== 'reference';
        resetFocusButton.hidden = name === 'default';
    };

    const textOfReference = (reference) => {
        if (reference.kind === 'image') {
            return reference.display_title === reference.location_label
                ? reference.display_title
                : `${reference.display_title} · ${reference.location_label}`;
        }
        const unit = reference.content_unit_label || 'page';
        const unitTitle = unit[0].toUpperCase() + unit.slice(1);
        const defaultTitle = reference.kind === 'page'
            ? `${unitTitle} · ${unit} ${reference.page_number}`
            : `${unitTitle} passage · ${unit} ${reference.page_number}`;
        return reference.display_title === defaultTitle
            ? reference.display_title
            : `${reference.display_title} · ${unit} ${reference.page_number}`;
    };

    const showConnection = (connection) => {
        selectedConnectionId = connection.id;
        focusedDocumentId = null;
        focusedReferenceId = null;
        setPanel('connection');
        root.querySelector('[data-detail-relationship]').textContent =
            `${connection.relationship_type_display}${connection.is_directional ? ' · directional' : ' · symmetric'}`;
        root.querySelector('[data-detail-connection-title]').textContent =
            connection.label || 'Untitled connection';
        root.querySelector('[data-detail-explanation]').textContent =
            connection.explanation || 'No explanation provided.';

        [['source', connection.source], ['target', connection.target]].forEach(([side, reference]) => {
            root.querySelector(`[data-detail-${side}-document]`).textContent = reference.document_title;
            root.querySelector(`[data-detail-${side}-reference]`).textContent = textOfReference(reference)
                + (reference.is_stale ? ' · Source replaced, check reference' : '');
            const excerpt = root.querySelector(`[data-detail-${side}-excerpt]`);
            excerpt.textContent = reference.selected_text || '';
            excerpt.hidden = !reference.selected_text;
            root.querySelector(`[data-open-${side}-reference]`).href = reference.url;
        });

        const date = new Date(connection.updated_at);
        root.querySelector('[data-detail-connection-created]').textContent =
            `Updated ${Number.isNaN(date.getTime()) ? '' : date.toLocaleString()}`
            + (connection.created_by ? ` · created by ${connection.created_by}` : '');
        updateMapVisibility();
    };

    const renderConnectionList = (list, relatedConnections, referenceId = null) => {
        list.replaceChildren();
        if (!relatedConnections.length) {
            const empty = document.createElement('li');
            empty.className = 'knowledge-list-empty';
            empty.textContent = 'No connections are available for this selection.';
            list.append(empty);
            return;
        }
        relatedConnections.forEach((connection) => {
            const reference = connection.source.id === referenceId
                ? connection.target
                : connection.source;
            const item = document.createElement('li');
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = `${connection.relationship_type_display} · ${reference.document_title} · ${textOfReference(reference)}`;
            button.addEventListener('click', () => showConnection(connection));
            item.append(button);
            list.append(item);
        });
    };

    const showDocument = (documentId) => {
        const item = documentById.get(documentId);
        if (!item) return;
        focusedDocumentId = documentId;
        focusedReferenceId = null;
        selectedConnectionId = null;
        setPanel('document');
        root.querySelector('[data-detail-document-title]').textContent = item.title;
        root.querySelector('[data-detail-document-count]').textContent = String(item.connection_count);
        root.querySelector('[data-detail-document-references]').textContent =
            `${item.reference_count} saved reference${item.reference_count === 1 ? '' : 's'} · ${item.connection_count} direct connection${item.connection_count === 1 ? '' : 's'}`;
        root.querySelector('[data-open-document]').href = item.reader_url;
        renderConnectionList(
            root.querySelector('[data-document-connections]'),
            connections.filter((connection) => (
                connection.source.document_id === documentId
                || connection.target.document_id === documentId
            )),
        );
        updateMapVisibility();
    };

    const showReference = (referenceId) => {
        const reference = referenceById.get(referenceId);
        if (!reference) return;
        focusedReferenceId = referenceId;
        focusedDocumentId = null;
        selectedConnectionId = null;
        setPanel('reference');
        root.querySelector('[data-detail-reference-title]').textContent = reference.display_title;
        root.querySelector('[data-detail-reference-meta]').textContent =
            `${reference.document_title} · ${textOfReference(reference)}`
            + (reference.is_stale ? ' · Source replaced, check reference' : '');
        const excerpt = root.querySelector('[data-detail-reference-excerpt]');
        excerpt.textContent = reference.selected_text || '';
        excerpt.hidden = !reference.selected_text;
        root.querySelector('[data-open-reference]').href = reference.url;
        renderConnectionList(
            root.querySelector('[data-reference-connections]'),
            connections.filter((connection) => (
                connection.source.id === referenceId || connection.target.id === referenceId
            )),
            referenceId,
        );
        updateMapVisibility();
    };

    const documentPositions = (items) => {
        const columns = Math.min(4, Math.max(1, Math.ceil(Math.sqrt(items.length))));
        const rows = Math.ceil(items.length / columns);
        const width = Math.max(900, 130 + columns * 205);
        const height = Math.max(560, 100 + rows * 150);
        const positions = new Map();
        items.forEach((item, index) => {
            positions.set(item.id, {
                x: 100 + (index % columns) * 205,
                y: 82 + Math.floor(index / columns) * 150,
            });
        });
        svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
        svg.setAttribute('width', width);
        svg.setAttribute('height', height);
        return positions;
    };

    const edgePath = (connection, positions, pairOffsets) => {
        const source = positions.get(connection.source.document_id);
        const target = positions.get(connection.target.document_id);
        if (!source || !target) return null;
        const nodeWidth = 160;
        const nodeHeight = 76;
        if (connection.source.document_id === connection.target.document_id) {
            const x = source.x + nodeWidth / 2;
            const y = source.y;
            return {
                path: `M ${x} ${y - 24} C ${x + 88} ${y - 82}, ${x + 88} ${y + 82}, ${x} ${y + 24}`,
                label: {x: x + 66, y},
            };
        }
        const dx = target.x - source.x;
        const dy = target.y - source.y;
        const length = Math.max(1, Math.hypot(dx, dy));
        const ux = dx / length;
        const uy = dy / length;
        const sourceRadius = Math.min(
            nodeWidth / 2 / Math.max(Math.abs(ux), 0.0001),
            nodeHeight / 2 / Math.max(Math.abs(uy), 0.0001),
        );
        const targetRadius = Math.min(
            nodeWidth / 2 / Math.max(Math.abs(ux), 0.0001),
            nodeHeight / 2 / Math.max(Math.abs(uy), 0.0001),
        );
        const start = {x: source.x + ux * sourceRadius, y: source.y + uy * sourceRadius};
        const end = {x: target.x - ux * targetRadius, y: target.y - uy * targetRadius};
        const pairKey = [connection.source.document_id, connection.target.document_id]
            .sort((a, b) => a - b)
            .join(':');
        const offset = pairOffsets.get(pairKey) || 0;
        pairOffsets.set(pairKey, offset + 1);
        const bend = (offset % 2 ? -1 : 1) * (26 + Math.floor(offset / 2) * 18);
        const normal = {x: -uy, y: ux};
        const control1 = {
            x: start.x + dx * .34 + normal.x * bend,
            y: start.y + dy * .34 + normal.y * bend,
        };
        const control2 = {
            x: end.x - dx * .34 + normal.x * bend,
            y: end.y - dy * .34 + normal.y * bend,
        };
        return {
            path: `M ${start.x} ${start.y} C ${control1.x} ${control1.y}, ${control2.x} ${control2.y}, ${end.x} ${end.y}`,
            label: {
                x: (start.x + end.x) / 2 + normal.x * bend * .72,
                y: (start.y + end.y) / 2 + normal.y * bend * .72,
            },
        };
    };

    const updateMapVisibility = () => {
        const focusedDocumentIds = new Set();
        connections.forEach((connection) => {
            const matchesDocument = focusedDocumentId === null
                || connection.source.document_id === focusedDocumentId
                || connection.target.document_id === focusedDocumentId;
            const matchesReference = focusedReferenceId === null
                || connection.source.id === focusedReferenceId
                || connection.target.id === focusedReferenceId;
            if (matchesDocument && matchesReference) {
                focusedDocumentIds.add(connection.source.document_id);
                focusedDocumentIds.add(connection.target.document_id);
            }
        });
        if (focusedDocumentId !== null) focusedDocumentIds.add(focusedDocumentId);
        if (focusedReferenceId !== null) {
            const reference = referenceById.get(focusedReferenceId);
            if (reference) focusedDocumentIds.add(reference.document_id);
        }
        root.querySelectorAll('[data-map-document-id]').forEach((node) => {
            const visible = focusedDocumentId === null || focusedDocumentIds.has(Number(node.dataset.mapDocumentId));
            node.style.display = visible ? '' : 'none';
            node.classList.toggle('is-focused', Number(node.dataset.mapDocumentId) === focusedDocumentId);
        });
        root.querySelectorAll('[data-map-connection-id]').forEach((node) => {
            const connection = connectionById.get(Number(node.dataset.mapConnectionId));
            const matchesDocument = focusedDocumentId === null
                || connection.source.document_id === focusedDocumentId
                || connection.target.document_id === focusedDocumentId;
            const matchesReference = focusedReferenceId === null
                || connection.source.id === focusedReferenceId
                || connection.target.id === focusedReferenceId;
            node.style.display = matchesDocument && matchesReference ? '' : 'none';
            node.classList.toggle('is-selected', Number(node.dataset.mapConnectionId) === selectedConnectionId);
        });
    };

    const renderMap = () => {
        edgeLayer.replaceChildren();
        documentLayer.replaceChildren();
        const connectedDocumentIds = new Set();
        connections.forEach((connection) => {
            connectedDocumentIds.add(connection.source.document_id);
            connectedDocumentIds.add(connection.target.document_id);
        });
        const mapDocuments = connections.length
            ? documents.filter((item) => connectedDocumentIds.has(item.id))
            : documents;
        const positions = documentPositions(mapDocuments);
        const pairOffsets = new Map();

        connections.forEach((connection) => {
            const geometry = edgePath(connection, positions, pairOffsets);
            if (!geometry) return;
            const edge = createSvgElement('g', {
                class: 'knowledge-map-edge',
                'data-map-connection-id': connection.id,
                role: 'button',
                tabindex: '0',
                'aria-label': `${connection.relationship_type_display}: ${connection.source.document_title}, ${connection.source.display_title} to ${connection.target.document_title}, ${connection.target.display_title}`,
            });
            const line = createSvgElement('path', {
                class: `knowledge-map-line relationship-${connection.relationship_type}`,
                'data-map-visible-line': '',
                d: geometry.path,
            });
            if (connection.is_directional) {
                line.setAttribute('marker-end', 'url(#knowledge-map-arrow)');
            }
            const hit = createSvgElement('path', {
                class: 'knowledge-map-hit',
                d: geometry.path,
            });
            const label = createSvgElement('text', {
                class: 'knowledge-map-edge-label',
                x: geometry.label.x,
                y: geometry.label.y,
                'text-anchor': 'middle',
            });
            label.textContent = connection.relationship_type_display;
            edge.append(line, hit, label);
            edge.addEventListener('click', () => showConnection(connection));
            edge.addEventListener('keydown', (event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    showConnection(connection);
                }
            });
            edgeLayer.append(edge);
        });

        mapDocuments.forEach((item) => {
            const point = positions.get(item.id);
            const node = createSvgElement('g', {
                class: 'knowledge-map-document',
                'data-map-document-id': item.id,
                role: 'button',
                tabindex: '0',
                'aria-label': `${item.title}: ${item.reference_count} references and ${item.connection_count} connections. Focus document.`,
            });
            const card = createSvgElement('rect', {
                x: point.x - 80,
                y: point.y - 38,
                width: 160,
                height: 76,
                rx: 2,
                class: 'knowledge-map-document-card',
            });
            const title = createSvgElement('text', {
                x: point.x,
                y: point.y - 4,
                class: 'knowledge-map-document-title',
                'text-anchor': 'middle',
            });
            title.textContent = item.title.length > 23 ? `${item.title.slice(0, 20)}…` : item.title;
            const metadata = createSvgElement('text', {
                x: point.x,
                y: point.y + 18,
                class: 'knowledge-map-document-meta',
                'text-anchor': 'middle',
            });
            metadata.textContent = `${item.reference_count} REFERENCES · ${item.connection_count} LINKS`;
            node.append(card, title, metadata);
            node.addEventListener('click', () => showDocument(item.id));
            node.addEventListener('keydown', (event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    showDocument(item.id);
                }
            });
            documentLayer.append(node);
        });
        emptyState.hidden = connections.length > 0;
        updateMapVisibility();
    };

    root.addEventListener('click', (event) => {
        const focusDocumentButton = event.target.closest('[data-focus-document]');
        if (focusDocumentButton) {
            showDocument(Number(focusDocumentButton.dataset.focusDocument));
            return;
        }
        const connectionButton = event.target.closest('[data-select-connection]');
        if (connectionButton) {
            const connection = connectionById.get(Number(connectionButton.dataset.selectConnection));
            if (connection) showConnection(connection);
            return;
        }
        const referenceButton = event.target.closest('[data-select-reference]');
        if (referenceButton) showReference(Number(referenceButton.dataset.selectReference));
    });

    resetFocusButton.addEventListener('click', () => {
        focusedDocumentId = null;
        focusedReferenceId = null;
        selectedConnectionId = null;
        setPanel('default');
        updateMapVisibility();
    });

    renderMap();
}
