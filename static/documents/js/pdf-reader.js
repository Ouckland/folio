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
            showError(`Could not search this PDF: ${error.message}`);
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
        await renderPage();
    }).catch((error) => {
        showError(`Unable to open this PDF. ${error.message}`);
    });
}
