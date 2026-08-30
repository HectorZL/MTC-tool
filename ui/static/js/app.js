document.addEventListener("DOMContentLoaded", () => {
    // Referencias al DOM - Buscador y Tags
    const searchInput = document.getElementById("search-input");
    const btnSearch = document.getElementById("btn-search");
    const tagBtns = document.querySelectorAll(".tag-btn");
    const originCountInput = document.getElementById("origin-count-input");

    // Panel Izquierdo (Info y Portada)
    const comicTitle = document.getElementById("comic-title");
    const comicAuthor = document.getElementById("comic-author");
    const comicCategory = document.getElementById("comic-category");
    const comicDate = document.getElementById("comic-date");
    const comicStatus = document.getElementById("comic-status");
    const crgLink = document.getElementById("crg-link");
    const coverImage = document.getElementById("comic-cover");
    const coverPlaceholder = document.getElementById("cover-placeholder");

    // Panel Derecho (CRG & Comparador)
    const compOriginNum = document.getElementById("comp-origin-num");
    const compCrgNum = document.getElementById("comp-crg-num");
    const compDiffChip = document.getElementById("comp-diff-chip");
    const updateStatusTitle = document.getElementById("update-status-title");
    const updateStatusDesc = document.getElementById("update-status-desc");
    const newLinksCounter = document.getElementById("new-links-counter");
    const newLinksContainer = document.getElementById("new-links-container");
    
    // Controles de Selección y Filtro
    const tabShowAll = document.getElementById("tab-show-all");
    const tabShowNew = document.getElementById("tab-show-new");
    const countAllBadge = document.getElementById("count-all-badge");
    const countNewBadge = document.getElementById("count-new-badge");
    const chkSelectAll = document.getElementById("chk-select-all");
    const btnDownloadSelected = document.getElementById("btn-download-selected");
    const btnDownloadSelectedText = document.getElementById("btn-download-selected-text");
    const btnDownloadAll = document.getElementById("btn-download-all");
    const autoDownloadToggle = document.getElementById("auto-download-toggle");

    // Botones de Cabecera y Modal de Transferencias eMule
    const btnOpenEmuleModal = document.getElementById("btn-open-emule-modal");
    const btnCloseDownloadsModal = document.getElementById("btn-close-downloads-modal");
    const btnModalOpenFolder = document.getElementById("btn-modal-open-folder");
    const btnOpenFolder = document.getElementById("btn-open-folder");
    const downloadsModal = document.getElementById("downloads-modal");
    const downloadsBadge = document.getElementById("downloads-badge");

    // Tabs del Modal
    const modalTabActive = document.getElementById("modal-tab-active");
    const modalTabCompleted = document.getElementById("modal-tab-completed");
    const modalActiveCountBadge = document.getElementById("modal-active-count-badge");
    const modalCompletedCountBadge = document.getElementById("modal-completed-count-badge");
    const downloadsActiveContainer = document.getElementById("downloads-active-container");
    const downloadsCompletedContainer = document.getElementById("downloads-completed-container");

    // Estado global de la vista
    let currentComicData = null;
    let currentComparison = null;
    let currentAllLinks = [];
    let currentNewLinks = [];
    let currentFilter = "all"; // "all" o "new"
    let selectedRawLinks = new Set();
    let modalCurrentTab = "active"; // "active" o "completed"

    // Iniciar monitoreo en segundo plano
    fetchDownloadsStatus();
    setInterval(fetchDownloadsStatus, 2500);

    // Eventos de Búsqueda
    if (btnSearch) {
        btnSearch.addEventListener("click", () => {
            const query = searchInput ? searchInput.value.trim() : "";
            if (query) performSearch(query, parseInt(originCountInput ? originCountInput.value : "12") || 12);
        });
    }

    if (searchInput) {
        searchInput.addEventListener("keydown", (e) => {
            if (e.key === "Enter") {
                const query = searchInput.value.trim();
                if (query) performSearch(query, parseInt(originCountInput ? originCountInput.value : "12") || 12);
            }
        });
    }

    tagBtns.forEach(btn => {
        btn.addEventListener("click", () => {
            tagBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            const query = btn.getAttribute("data-query");
            if (searchInput) searchInput.value = query;
            performSearch(query, parseInt(originCountInput ? originCountInput.value : "12") || 12);
        });
    });

    if (originCountInput) {
        originCountInput.addEventListener("change", () => {
            if (currentComicData && currentComicData.post) {
                updateComparisonLocally(parseInt(originCountInput.value) || 0);
            }
        });
    }

    // Filtros de Lista (Todos vs Solo Nuevos)
    if (tabShowAll) {
        tabShowAll.addEventListener("click", () => {
            currentFilter = "all";
            tabShowAll.classList.add("active");
            if (tabShowNew) tabShowNew.classList.remove("active");
            renderLinksList();
        });
    }

    if (tabShowNew) {
        tabShowNew.addEventListener("click", () => {
            currentFilter = "new";
            tabShowNew.classList.add("active");
            if (tabShowAll) tabShowAll.classList.remove("active");
            renderLinksList();
        });
    }

    // Toggle Seleccionar Todos
    if (chkSelectAll) {
        chkSelectAll.addEventListener("change", () => {
            const activeList = getActiveList();
            if (chkSelectAll.checked) {
                activeList.forEach(link => selectedRawLinks.add(link.raw_link));
            } else {
                activeList.forEach(link => selectedRawLinks.delete(link.raw_link));
            }
            renderLinksList();
            updateSelectedSummary();
        });
    }

    // Botones de Descarga Múltiple
    if (btnDownloadSelected) {
        btnDownloadSelected.addEventListener("click", () => {
            const linksToDownload = Array.from(selectedRawLinks);
            if (linksToDownload.length > 0) {
                downloadLinks(linksToDownload, `Seleccionados (${linksToDownload.length})`);
            } else {
                showToast("No has seleccionado ningún tomo. Marca las casillas que deseas descargar.", "error");
            }
        });
    }

    if (btnDownloadAll) {
        btnDownloadAll.addEventListener("click", () => {
            const allRaw = currentAllLinks.map(l => l.raw_link);
            if (allRaw.length > 0) {
                downloadLinks(allRaw, `Todos (${allRaw.length})`);
            }
        });
    }

    // Eventos del Modal de Transferencias eMule
    if (btnOpenEmuleModal) {
        btnOpenEmuleModal.addEventListener("click", () => {
            openDownloadsModal();
        });
    }

    if (btnCloseDownloadsModal) {
        btnCloseDownloadsModal.addEventListener("click", () => {
            if (downloadsModal) downloadsModal.style.display = "none";
        });
    }

    if (downloadsModal) {
        downloadsModal.addEventListener("click", (e) => {
            if (e.target === downloadsModal) downloadsModal.style.display = "none";
        });
    }

    // Pestañas del Modal
    if (modalTabActive) {
        modalTabActive.addEventListener("click", () => {
            modalCurrentTab = "active";
            modalTabActive.classList.add("active");
            if (modalTabCompleted) modalTabCompleted.classList.remove("active");
            if (downloadsActiveContainer) downloadsActiveContainer.style.display = "flex";
            if (downloadsCompletedContainer) downloadsCompletedContainer.style.display = "none";
        });
    }

    if (modalTabCompleted) {
        modalTabCompleted.addEventListener("click", () => {
            modalCurrentTab = "completed";
            modalTabCompleted.classList.add("active");
            if (modalTabActive) modalTabActive.classList.remove("active");
            if (downloadsActiveContainer) downloadsActiveContainer.style.display = "none";
            if (downloadsCompletedContainer) downloadsCompletedContainer.style.display = "flex";
        });
    }

    if (btnOpenFolder) btnOpenFolder.addEventListener("click", openDownloadsFolder);
    if (btnModalOpenFolder) btnModalOpenFolder.addEventListener("click", openDownloadsFolder);

    async function openDownloadsFolder() {
        showToast("Abriendo carpeta de descargas...", "info");
        try {
            const resp = await fetch("/api/emule/open-folder", { method: "POST" });
            const data = await resp.json();
            if (data.success) {
                showToast(`Carpeta: ${data.folder}`, "success");
            }
        } catch (e) {
            console.error("Error abriendo carpeta:", e);
        }
    }

    async function openDownloadedFile(filename) {
        showToast(`Abriendo cómic: ${filename}...`, "info");
        try {
            const resp = await fetch("/api/emule/open-file", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ filename: filename })
            });
            const data = await resp.json();
            if (data.success) {
                showToast(`¡Abierto con éxito!`, "success");
            } else {
                showToast("No se pudo abrir el archivo.", "error");
            }
        } catch (e) {
            console.error("Error abriendo archivo:", e);
        }
    }

    function openDownloadsModal() {
        if (downloadsModal) {
            downloadsModal.style.display = "flex";
            fetchDownloadsStatus();
        }
    }

    // Función Principal: Ejecutar Búsqueda y Obtener Detalles
    async function performSearch(query, originCount = 12) {
        if (!query) return;
        setLoading(true);
        showToast(`Buscando en CRG: "${query}"...`, "info");

        try {
            const searchResp = await fetch("/api/search", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ query: query, limit: 5 })
            });
            const searchData = await searchResp.json();

            if (!searchData.success || !searchData.results || searchData.results.length === 0) {
                showToast(`No se encontraron resultados para "${query}".`, "error");
                setLoading(false);
                return;
            }

            const bestMatch = searchData.results[0];
            showToast(`Encontrado: "${bestMatch.title}" (${bestMatch.match_score}%). Obteniendo tomos...`, "info");

            const detailsResp = await fetch("/api/details", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    topic_url: bestMatch.topic_url,
                    comic_title: bestMatch.title,
                    origin_count: originCount,
                    origin_source: "Discord",
                    fetch_discord: true
                })
            });
            const detailsData = await detailsResp.json();

            if (detailsData.success) {
                currentComicData = detailsData;
                currentComparison = detailsData.comparison;
                
                // Actualizar input de origen si se detectaron tomos en Discord
                if (detailsData.comparison && detailsData.comparison.origin_count !== undefined && originCountInput) {
                    originCountInput.value = detailsData.comparison.origin_count;
                }

                renderComicDetails(detailsData.post, detailsData.comparison);
                showToast(`¡Cargados ${detailsData.comparison.crg_count} tomos de "${bestMatch.title}"!`, "success");
            } else {
                showToast("Error extrayendo los enlaces del tema.", "error");
            }
        } catch (error) {
            console.error("Error en la búsqueda:", error);
            showToast(`Error de conexión: ${error.message}`, "error");
        } finally {
            setLoading(false);
        }
    }

    // Extraer número de tomo real del nombre de archivo
    function extractIssueBadge(filename, fallbackIdx) {
        if (!filename) return `#${String(fallbackIdx).padStart(2, '0')}`;
        const match = filename.match(/(?:#|\bno\.?|\btomo\s*|\bcap[ií]tulo\s*|\bvol\.?\s*|\b0*)(\d{1,3})\b/i);
        if (match) {
            return `#${String(match[1]).padStart(2, '0')}`;
        }
        return `#${String(fallbackIdx).padStart(2, '0')}`;
    }

    // Renderizar Detalles y Comparador
    function renderComicDetails(post, comp) {
        if (!post || !comp) return;

        // 1. Panel Izquierdo
        if (comicTitle) comicTitle.textContent = post.title || "Cómic sin título";
        if (comicAuthor) comicAuthor.textContent = post.author ? `Posteado por: ${post.author}` : "CRG Release";
        if (comicCategory) comicCategory.textContent = post.category ? `Subforo: ${post.category}` : "Cómics USA";
        if (comicDate) comicDate.textContent = post.date || "Reciente";
        
        if (comicStatus) {
            comicStatus.textContent = comp.diff_count > 0 ? "Actualización Disponible" : "Al Día";
            comicStatus.className = `status-chip ${comp.diff_count > 0 ? "status-chip-update" : "status-chip-synced"}`;
        }

        if (crgLink) {
            crgLink.href = post.url || "#";
            crgLink.style.display = post.url ? "inline-flex" : "none";
        }

        // Portada
        if (post.cover_url && coverImage) {
            coverImage.src = post.cover_url;
            coverImage.style.display = "block";
            if (coverPlaceholder) coverPlaceholder.style.display = "none";
            coverImage.onerror = () => {
                coverImage.style.display = "none";
                if (coverPlaceholder) coverPlaceholder.style.display = "flex";
            };
        } else {
            if (coverImage) coverImage.style.display = "none";
            if (coverPlaceholder) coverPlaceholder.style.display = "flex";
        }

        // 2. Panel Derecho - Números del Comparador
        if (compOriginNum) compOriginNum.textContent = comp.origin_count;
        if (compCrgNum) compCrgNum.textContent = comp.crg_count;
        
        if (compDiffChip) {
            if (comp.diff_count > 0) {
                compDiffChip.textContent = `+${comp.diff_count} NUEVOS`;
                compDiffChip.className = "diff-chip diff-chip-new";
            } else {
                compDiffChip.textContent = "AL DÍA";
                compDiffChip.className = "diff-chip diff-chip-synced";
            }
        }

        if (updateStatusTitle) {
            updateStatusTitle.textContent = comp.diff_count > 0 
                ? `¡Hay ${comp.diff_count} tomos nuevos disponibles!` 
                : "La colección local está completamente al día";
        }

        if (updateStatusDesc) {
            updateStatusDesc.textContent = comp.diff_count > 0 
                ? `CRG cuenta con ${comp.crg_count} tomos frente a los ${comp.origin_count} registrados en tu biblioteca.`
                : `Se verificaron los ${comp.crg_count} tomos existentes en el post de CRG.`;
        }

        // Preparar Listas
        currentAllLinks = comp.all_crg_links || [];
        currentNewLinks = comp.new_links || [];

        // Por defecto seleccionar todos los tomos disponibles
        selectedRawLinks.clear();
        currentAllLinks.forEach(link => selectedRawLinks.add(link.raw_link));

        // Actualizar contadores de tabs
        if (countAllBadge) countAllBadge.textContent = currentAllLinks.length;
        if (countNewBadge) countNewBadge.textContent = currentNewLinks.length;

        // Renderizar lista interactiva
        renderLinksList();
        updateSelectedSummary();
    }

    function getActiveList() {
        return currentFilter === "new" ? currentNewLinks : currentAllLinks;
    }

    // Renderizar la Lista de Enlaces con Checkboxes y Botón 1 a 1
    function renderLinksList() {
        if (!newLinksContainer) return;
        newLinksContainer.innerHTML = "";

        const activeList = getActiveList();

        if (activeList.length === 0) {
            newLinksContainer.innerHTML = `
                <div class="empty-list-state">
                    <i class="fa-solid fa-circle-check text-emerald" style="font-size: 2rem; margin-bottom: 8px;"></i>
                    <p style="color: var(--text-dim); font-size: 13px;">No hay tomos para mostrar en esta vista.</p>
                </div>
            `;
            return;
        }

        activeList.forEach((item, index) => {
            const isSelected = selectedRawLinks.has(item.raw_link);
            const isNew = currentNewLinks.some(n => n.raw_link === item.raw_link);
            const issueBadgeText = extractIssueBadge(item.filename, index + 1);

            const card = document.createElement("div");
            card.className = `link-card ${isSelected ? "selected" : ""}`;
            
            card.innerHTML = `
                <div class="link-card-left">
                    <label class="custom-checkbox link-checkbox-label">
                        <input type="checkbox" class="chk-item" data-raw="${item.raw_link}" ${isSelected ? "checked" : ""}>
                        <span class="checkmark"></span>
                    </label>
                    <span class="issue-badge">${issueBadgeText}</span>
                    <div class="link-card-info">
                        <span class="link-name" title="${item.filename}">${item.filename}</span>
                        <div class="link-meta">
                            <span class="link-size"><i class="fa-solid fa-hard-drive"></i> ${item.size_formatted || 'Desconocido'}</span>
                            ${isNew ? '<span class="badge-new-pill"><i class="fa-solid fa-sparkles"></i> NUEVO</span>' : '<span class="badge-registered-pill">REGISTRADO</span>'}
                        </div>
                    </div>
                </div>
                <div class="link-card-right">
                    <button class="btn-download-single" data-raw="${item.raw_link}" title="Descargar únicamente este tomo">
                        <i class="fa-solid fa-bolt"></i>
                        <span>Descargar</span>
                    </button>
                </div>
            `;

            const chk = card.querySelector(".chk-item");
            if (chk) {
                chk.addEventListener("change", (e) => {
                    e.stopPropagation();
                    if (chk.checked) {
                        selectedRawLinks.add(item.raw_link);
                        card.classList.add("selected");
                    } else {
                        selectedRawLinks.delete(item.raw_link);
                        card.classList.remove("selected");
                    }
                    updateSelectedSummary();
                });
            }

            card.addEventListener("click", (e) => {
                if (e.target.closest("button") || e.target.closest("input") || e.target.closest(".custom-checkbox")) return;
                if (chk) {
                    chk.checked = !chk.checked;
                    chk.dispatchEvent(new Event("change"));
                }
            });

            const btnSingle = card.querySelector(".btn-download-single");
            if (btnSingle) {
                btnSingle.addEventListener("click", (e) => {
                    e.stopPropagation();
                    downloadLinks([item.raw_link], item.filename);
                });
            }

            newLinksContainer.appendChild(card);
        });

        if (chkSelectAll) {
            const allActiveSelected = activeList.length > 0 && activeList.every(item => selectedRawLinks.has(item.raw_link));
            chkSelectAll.checked = allActiveSelected;
        }
    }

    function updateSelectedSummary() {
        const count = selectedRawLinks.size;
        if (btnDownloadSelectedText) {
            btnDownloadSelectedText.textContent = `Descargar Seleccionados (${count})`;
        }
        if (newLinksCounter) {
            newLinksCounter.textContent = `${count} tomos seleccionados`;
        }
        if (btnDownloadSelected) {
            btnDownloadSelected.disabled = count === 0;
            btnDownloadSelected.style.opacity = count === 0 ? "0.5" : "1";
        }
    }

    function updateComparisonLocally(newOriginCount) {
        if (!currentComicData || !currentComicData.post) return;
        const post = currentComicData.post;
        const allLinks = currentAllLinks;
        const crgCount = allLinks.length;
        const diffCount = Math.max(0, crgCount - newOriginCount);

        const newOnes = diffCount > 0 ? allLinks.slice(allLinks.length - diffCount) : [];
        const existing = allLinks.slice(0, allLinks.length - newOnes.length);

        const updatedComp = {
            comic_title: post.title,
            origin_count: newOriginCount,
            crg_count: crgCount,
            diff_count: diffCount,
            is_up_to_date: diffCount === 0,
            badge_text: diffCount > 0 ? `${newOriginCount} ➔ ${crgCount} (+${diffCount} nuevos)` : `${crgCount}/${crgCount}`,
            badge_type: diffCount > 0 ? "update_available" : "success",
            new_links: newOnes,
            existing_links: existing,
            all_crg_links: allLinks
        };

        renderComicDetails(post, updatedComp);
    }

    // Enviar enlaces a eMule mediante API silenciosa
    async function downloadLinks(links, label = "") {
        if (!links || links.length === 0) return;

        showToast(`Inyectando ${links.length} tomo(s) en eMule silenciosamente...`, "info");

        try {
            const comicTitle = currentComicData && currentComicData.post ? currentComicData.post.title : "comic";
            const resp = await fetch("/api/download", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    links: links,
                    method: "silent",
                    comic_title: comicTitle
                })
            });
            const data = await resp.json();

            if (data.success) {
                showToast(`✅ ¡${links.length} tomo(s) agregados a la cola de eMule!`, "success", 4000);
                openDownloadsModal();
                fetchDownloadsStatus();
            }
        } catch (err) {
            console.error("Error en descarga backend:", err);
            showToast(`Error enviando a eMule: ${err.message}`, "error");
        }
    }

    // Consultar estado en tiempo real de transferencias
    async function fetchDownloadsStatus() {
        try {
            const resp = await fetch("/api/downloads/status");
            const data = await resp.json();
            if (!data.success) return;

            const activeList = data.active || [];
            const completedList = data.completed || [];
            const totalActive = activeList.length;
            const totalCompleted = completedList.length;

            // Actualizar Badge en Cabecera
            if (downloadsBadge) {
                if (totalActive > 0 || totalCompleted > 0) {
                    downloadsBadge.style.display = "inline-block";
                    downloadsBadge.textContent = totalActive > 0 ? `${totalActive}` : `${totalCompleted}`;
                } else {
                    downloadsBadge.style.display = "none";
                }
            }

            // Actualizar Badges de las pestañas del modal
            if (modalActiveCountBadge) modalActiveCountBadge.textContent = totalActive;
            if (modalCompletedCountBadge) modalCompletedCountBadge.textContent = totalCompleted;

            // Si el modal está visible, re-renderizar vistas
            if (downloadsModal && downloadsModal.style.display !== "none") {
                renderActiveDownloads(activeList);
                renderCompletedDownloads(completedList);
            }
        } catch (e) {
            // Silencioso en caso de error transitorio
        }
    }

    // Renderizar Transferencias Activas
    function renderActiveDownloads(items) {
        if (!downloadsActiveContainer) return;

        if (items.length === 0) {
            downloadsActiveContainer.innerHTML = `
                <div class="downloads-empty-state">
                    <i class="fa-solid fa-bolt" style="font-size: 2.2rem; color: #475569; margin-bottom: 10px;"></i>
                    <p style="color: #94a3b8; font-weight: 500;">No hay descargas en curso en este momento.</p>
                    <p style="color: #64748b; font-size: 0.85rem;">Busca un cómic y dale a "Descargar" para iniciar transferencias.</p>
                </div>
            `;
            return;
        }

        downloadsActiveContainer.innerHTML = "";

        items.forEach((item) => {
            let statusClass = "status-waiting";
            let statusIcon = "fa-clock";
            let statusText = item.status || "En cola";

            if (item.status === "Descargando" || item.progress > 0) {
                statusClass = "status-downloading";
                statusIcon = "fa-arrow-down";
                statusText = `DESCARGANDO (${item.progress}%)`;
            } else if (item.status === "Buscando fuentes") {
                statusClass = "status-waiting";
                statusIcon = "fa-users-viewfinder";
                statusText = "BUSCANDO FUENTES";
            }

            const card = document.createElement("div");
            card.className = "download-item-card";
            card.innerHTML = `
                <div class="download-item-header">
                    <div class="download-item-title" title="${item.filename}">
                        <i class="fa-solid fa-file-zipper"></i>
                        <span>${item.filename}</span>
                    </div>
                    <span class="download-status-badge ${statusClass}">
                        <i class="fa-solid ${statusIcon}"></i> ${statusText}
                    </span>
                </div>
                <div class="download-progress-container">
                    <div class="download-progress-track">
                        <div class="download-progress-fill" style="width: ${Math.min(100, Math.max(0, item.progress))}%;"></div>
                    </div>
                    <div class="download-item-stats">
                        <span><i class="fa-solid fa-hard-drive"></i> ${item.downloaded_mb} / ${item.total_mb}</span>
                        <span><i class="fa-solid fa-gauge-high"></i> ${item.speed || '-'}</span>
                        <span><i class="fa-solid fa-hourglass-half"></i> ${item.remaining || '-'}</span>
                        <span><i class="fa-solid fa-users"></i> ${item.sources || '-'}</span>
                    </div>
                </div>
            `;
            downloadsActiveContainer.appendChild(card);
        });
    }

    // Renderizar Descargas Completadas
    function renderCompletedDownloads(items) {
        if (!downloadsCompletedContainer) return;

        if (items.length === 0) {
            downloadsCompletedContainer.innerHTML = `
                <div class="downloads-empty-state">
                    <i class="fa-solid fa-circle-check" style="font-size: 2.2rem; color: #475569; margin-bottom: 10px;"></i>
                    <p style="color: #94a3b8; font-weight: 500;">No tienes cómics descargados en la carpeta aún.</p>
                </div>
            `;
            return;
        }

        downloadsCompletedContainer.innerHTML = "";

        items.forEach((item) => {
            const card = document.createElement("div");
            card.className = "completed-comic-card";
            card.innerHTML = `
                <div class="completed-comic-info">
                    <div class="completed-comic-icon">
                        <i class="fa-solid fa-book-bookmark"></i>
                    </div>
                    <div>
                        <div class="completed-comic-name" title="${item.filename}">${item.filename}</div>
                        <div class="completed-comic-meta">
                            <span><i class="fa-solid fa-hard-drive"></i> ${item.total_mb}</span>
                            <span><i class="fa-solid fa-calendar-check"></i> ${item.added_on || 'Descargado'}</span>
                            <span style="color: #34d399; font-weight: 600;"><i class="fa-solid fa-circle-check"></i> 100% Listo</span>
                        </div>
                    </div>
                </div>
                <div>
                    <button class="btn-read-comic" data-filename="${item.filename}" title="Abrir y leer cómic">
                        <i class="fa-solid fa-book-open"></i>
                        <span>Leer Cómic</span>
                    </button>
                </div>
            `;

            const btnRead = card.querySelector(".btn-read-comic");
            if (btnRead) {
                btnRead.addEventListener("click", () => {
                    openDownloadedFile(item.filename);
                });
            }

            downloadsCompletedContainer.appendChild(card);
        });
    }

    // UI Loading state
    function setLoading(isLoading) {
        if (!btnSearch) return;
        if (isLoading) {
            btnSearch.disabled = true;
            btnSearch.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> <span>Buscando...</span>`;
        } else {
            btnSearch.disabled = false;
            btnSearch.innerHTML = `<i class="fa-solid fa-bolt-lightning"></i> <span>Buscar en CRG</span>`;
        }
    }

    // Sistema de Notificaciones Toast
    function showToast(message, type = "info", duration = 4000) {
        const container = document.getElementById("toast-container");
        if (!container) return;
        const toast = document.createElement("div");
        toast.className = `toast ${type}`;

        let icon = "fa-circle-info";
        if (type === "success") icon = "fa-circle-check";
        if (type === "error") icon = "fa-triangle-exclamation";

        toast.innerHTML = `
            <i class="fa-solid ${icon}"></i>
            <span>${message}</span>
        `;

        container.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = "0";
            toast.style.transform = "translateX(100%)";
            toast.style.transition = "all 0.3s ease";
            setTimeout(() => toast.remove(), 300);
        }, duration);
    }

    // ==========================================
    // Banco de Búsqueda & Diccionario de Cómics
    // ==========================================
    const btnOpenBankModal = document.getElementById("btn-open-bank-modal");
    const btnCloseBankModal = document.getElementById("btn-close-bank-modal");
    const searchBankModal = document.getElementById("search-bank-modal");
    const searchAliasChip = document.getElementById("search-alias-chip");
    const searchAliasText = document.getElementById("search-alias-text");

    const bankTabDict = document.getElementById("bank-tab-dict");
    const bankTabWeb = document.getElementById("bank-tab-web");
    const bankTabTester = document.getElementById("bank-tab-tester");
    const bankViewDict = document.getElementById("bank-view-dict");
    const bankViewWeb = document.getElementById("bank-view-web");
    const bankViewTester = document.getElementById("bank-view-tester");

    const bankFilterInput = document.getElementById("bank-filter-input");
    const bankFilterType = document.getElementById("bank-filter-type");
    const bankEntitiesList = document.getElementById("bank-entities-list");

    const bankWebQueryInput = document.getElementById("bank-web-query-input");
    const btnBankWebSearch = document.getElementById("btn-bank-web-search");
    const bankWebResult = document.getElementById("bank-web-result");

    const bankTestInput = document.getElementById("bank-test-input");
    const bankTestResult = document.getElementById("bank-test-result");

    // Detección en vivo de Alias en la barra de búsqueda principal
    let aliasDebounceTimer = null;
    if (searchInput) {
        searchInput.addEventListener("input", () => {
            clearTimeout(aliasDebounceTimer);
            const val = searchInput.value.trim();
            if (val.length < 3) {
                if (searchAliasChip) searchAliasChip.style.display = "none";
                return;
            }
            aliasDebounceTimer = setTimeout(async () => {
                try {
                    const res = await fetch("/api/search_bank/expand", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ query: val })
                    });
                    const data = await res.json();
                    if (data.success && data.result && data.result.detected_entities && data.result.detected_entities.length > 0) {
                        const top = data.result.detected_entities[0];
                        const aliases = top.aliases.slice(0, 3).join(", ");
                        if (searchAliasText) searchAliasText.innerHTML = `Alias detectado: <strong>${top.canonical_name}</strong> (${aliases})`;
                        if (searchAliasChip) searchAliasChip.style.display = "flex";
                    } else {
                        if (searchAliasChip) searchAliasChip.style.display = "none";
                    }
                } catch (e) {
                    if (searchAliasChip) searchAliasChip.style.display = "none";
                }
            }, 300);
        });
    }

    // Modal Banco de Búsqueda
    if (btnOpenBankModal && searchBankModal) {
        btnOpenBankModal.addEventListener("click", () => {
            searchBankModal.style.display = "flex";
            loadBankEntities();
        });
    }

    if (btnCloseBankModal && searchBankModal) {
        btnCloseBankModal.addEventListener("click", () => {
            searchBankModal.style.display = "none";
        });
    }

    // Tabs del Modal
    function switchBankTab(tabName) {
        [bankTabDict, bankTabWeb, bankTabTester].forEach(t => t && t.classList.remove("active"));
        if (bankViewDict) bankViewDict.style.display = "none";
        if (bankViewWeb) bankViewWeb.style.display = "none";
        if (bankViewTester) bankViewTester.style.display = "none";

        if (tabName === "dict") {
            if (bankTabDict) bankTabDict.classList.add("active");
            if (bankViewDict) bankViewDict.style.display = "block";
            loadBankEntities();
        } else if (tabName === "web") {
            if (bankTabWeb) bankTabWeb.classList.add("active");
            if (bankViewWeb) bankViewWeb.style.display = "block";
        } else if (tabName === "tester") {
            if (bankTabTester) bankTabTester.classList.add("active");
            if (bankViewTester) bankViewTester.style.display = "block";
        }
    }

    if (bankTabDict) bankTabDict.addEventListener("click", () => switchBankTab("dict"));
    if (bankTabWeb) bankTabWeb.addEventListener("click", () => switchBankTab("web"));
    if (bankTabTester) bankTabTester.addEventListener("click", () => switchBankTab("tester"));

    // Carga de entidades del diccionario
    async function loadBankEntities() {
        if (!bankEntitiesList) return;
        const query = bankFilterInput ? bankFilterInput.value.trim() : "";
        const type = bankFilterType ? bankFilterType.value : "";
        
        let url = `/api/search_bank/entities?limit=100`;
        if (query) url += `&query=${encodeURIComponent(query)}`;
        if (type) url += `&entity_type=${encodeURIComponent(type)}`;

        try {
            const res = await fetch(url);
            const data = await res.json();
            if (!data.success || !data.entities || data.entities.length === 0) {
                bankEntitiesList.innerHTML = `<div style="color: var(--text-dim); text-align: center; padding: 20px;">No se encontraron entidades.</div>`;
                return;
            }

            bankEntitiesList.innerHTML = data.entities.map(e => `
                <div style="background: rgba(30, 41, 59, 0.7); border: 1px solid var(--border-color); border-radius: 6px; padding: 10px; display: flex; flex-direction: column; gap: 4px;">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <span style="font-weight: 700; color: #38bdf8; font-size: 14px;">${e.canonical_name}</span>
                        <span style="font-size: 11px; background: rgba(99, 102, 241, 0.2); color: #a5b4fc; padding: 2px 8px; border-radius: 4px; font-weight: 600;">${e.publisher || 'Marvel'} • ${e.entity_type}</span>
                    </div>
                    <div style="font-size: 12px; color: #cbd5e1;">
                        <strong style="color: #94a3b8;">Alias:</strong> ${e.aliases.join(", ")}
                    </div>
                    ${e.description ? `<div style="font-size: 11px; color: #64748b;">${e.description}</div>` : ''}
                </div>
            `).join("");
        } catch (e) {
            bankEntitiesList.innerHTML = `<div style="color: #f87171; padding: 10px;">Error cargando diccionario: ${e.message}</div>`;
        }
    }

    if (bankFilterInput) bankFilterInput.addEventListener("input", loadBankEntities);
    if (bankFilterType) bankFilterType.addEventListener("change", loadBankEntities);

    // Búsqueda Web de Alias
    if (btnBankWebSearch && bankWebQueryInput) {
        btnBankWebSearch.addEventListener("click", async () => {
            const q = bankWebQueryInput.value.trim();
            if (!q) return;
            btnBankWebSearch.disabled = true;
            btnBankWebSearch.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Buscando...`;
            bankWebResult.innerText = "Consultando Wikipedia ES/EN y bases abiertas...";

            try {
                const res = await fetch("/api/search_bank/web_lookup", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ query: q })
                });
                const data = await res.json();
                if (data.success && data.result && data.result.found) {
                    const r = data.result;
                    bankWebResult.innerText = `✅ ¡Entidad Detectada en la Web!\n\n` +
                        `• Canónico Principal: ${r.canonical_name}\n` +
                        `• Editorial: ${r.publisher}\n` +
                        `• Alias Descubiertos:\n  - ${r.aliases.join("\n  - ")}\n\n` +
                        `📖 Resumen:\n${r.summary || 'N/A'}\n\n` +
                        `🔗 Enlace: ${r.source_url || 'N/A'}\n\n` +
                        `💡 Registrado automáticamente en el Banco de Búsqueda local.`;
                } else {
                    bankWebResult.innerText = `❌ No se encontraron alias web para '${q}'.`;
                }
            } catch (e) {
                bankWebResult.innerText = `⚠️ Error en la búsqueda web: ${e.message}`;
            } finally {
                btnBankWebSearch.disabled = false;
                btnBankWebSearch.innerHTML = `<i class="fa-solid fa-magnifying-glass"></i> Buscar Online`;
            }
        });
    }

    // Probador de Expansiones
    if (bankTestInput && bankTestResult) {
        bankTestInput.addEventListener("input", async () => {
            const q = bankTestInput.value.trim();
            if (!q) {
                bankTestResult.innerText = "Escribe una consulta para probar las expansiones automáticas.";
                return;
            }
            try {
                const res = await fetch("/api/search_bank/expand", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ query: q })
                });
                const data = await res.json();
                if (data.success && data.result) {
                    const r = data.result;
                    bankTestResult.innerText = `Consulta: "${r.original_query}"\n` +
                        `Mejor Canónico: "${r.best_canonical_query}"\n\n` +
                        `Variantes para Motores (CRG / Discord):\n` +
                        r.expanded_queries.map((v, i) => `  [${i+1}] ${v}`).join("\n");
                }
            } catch (e) {
                bankTestResult.innerText = `Error: ${e.message}`;
            }
        });
    }
});
