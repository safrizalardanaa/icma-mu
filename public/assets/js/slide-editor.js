/* ==========================================================================
   Offline WYSIWYG Live Slide Editor (Text, LaTeX, Font Size, Box Size & Move)
   Works 100% Offline via localStorage Auto-Save + Permanent HTML File Export
   ========================================================================== */
(function () {
  'use strict';

  const stageEl = document.getElementById('stage');
  const slideCountNow = stageEl ? stageEl.querySelectorAll('.slide').length : 0;
  const fileKey = (location.pathname.split('/').pop() || 'deck').replace(/[^a-z0-9_-]/gi, '_');
  const STORAGE_KEY = 'icma_ppt_edits_v2_' + fileKey + '_' + slideCountNow;
  const LEGACY_STORAGE_KEY = 'icma_ppt_edits_v1';

  /* 1. Capture Pristine HTML Source BEFORE Any KaTeX or Dynamic DOM Mutation */
  if (!window.__PRISTINE_HTML__) {
    window.__PRISTINE_HTML__ = '<!DOCTYPE html>\n' + document.documentElement.outerHTML;
  }

  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  const TEXT_SEL = [
    '.s-tag', '.s-h1', '.s-badge', '.s-num',
    '.cover-pill span', '.cover-title', '.inst', '.dept',
    '.conf-kicker', '.conf-name', '.author-role', '.author-name',
    '.ag-num', '.ag-range', '.ag-title', '.ag-desc', '.ag-jump',
    '.card h3', '.card p', '.eq-box', '.legend-bar span',
    '.stat b', '.stat span', '.arch-step', '.arch-node h4', '.arch-node p',
    '.pill', '.concl-banner h2', '.concl-banner p',
    '.res-table th', '.res-table td'
  ].join(',');

  const BOX_SEL = [
    '.card', '.ic-card', '.eq-box', '.stat', '.arch-node',
    '.author-card', '.agenda-card', '.legend-bar', '.concl-banner',
    '.logo-box', '.conf-badge', '.col', '.col-w'
  ].join(',');

  const KATEX_OPTS = {
    delimiters: [
      { left: '$$', right: '$$', display: true },
      { left: '$', right: '$', display: false }
    ],
    throwOnError: false
  };

  /* 2. Load State (Merge Embedded SAVED_SLIDE_EDITS + Local Draft) */
  function buildOldToNewMap() {
    if (!stageEl) return null;
    const slides = Array.from(stageEl.querySelectorAll('.slide'));
    const map = [];
    slides.forEach((sl, newIdx) => {
      if (!sl.classList.contains('sec-divider')) map.push(newIdx);
    });
    return map.length === 27 ? map : null;
  }

  function findLegacy27Raw() {
    try {
      const direct = localStorage.getItem('icma_ppt_edits_v2_Presentasi-ICMA-MU_html_27');
      if (direct) return direct;
      for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i);
        if (k && /^icma_ppt_edits_v2_.*_27$/.test(k)) {
          const val = localStorage.getItem(k);
          if (val) return val;
        }
      }
      return localStorage.getItem(LEGACY_STORAGE_KEY);
    } catch (_) {
      return null;
    }
  }

  function remap27ToCurrent(loc, oldToNew) {
    const out = { texts: {}, boxes: {}, images: [] };
    if (loc.texts && typeof loc.texts === 'object') {
      Object.keys(loc.texts).forEach(k => {
        const m = /^s(\d+)-t(\d+)$/.exec(k);
        if (m) {
          const ni = oldToNew[parseInt(m[1], 10)];
          if (ni != null) out.texts['s' + ni + '-t' + m[2]] = loc.texts[k];
        }
      });
    }
    if (loc.boxes && typeof loc.boxes === 'object') {
      Object.keys(loc.boxes).forEach(k => {
        const m = /^s(\d+)-b(\d+)$/.exec(k);
        if (m) {
          const ni = oldToNew[parseInt(m[1], 10)];
          if (ni != null) out.boxes['s' + ni + '-b' + m[2]] = loc.boxes[k];
        }
      });
    }
    if (Array.isArray(loc.images)) {
      loc.images.forEach(item => {
        const ni = oldToNew[item.slideIdx];
        if (ni != null) {
          out.images.push(Object.assign({}, item, { slideIdx: ni }));
        }
      });
    }
    return out;
  }

  function loadInitialState() {
    const base = { texts: {}, boxes: {}, images: [] };
    const emb = window.SAVED_SLIDE_EDITS;
    if (emb && typeof emb === 'object') {
      if (emb.texts) Object.assign(base.texts, emb.texts);
      if (emb.boxes) Object.assign(base.boxes, emb.boxes);
      if (Array.isArray(emb.images)) base.images = emb.images.map(o => Object.assign({}, o));
    }
    try {
      let raw = localStorage.getItem(STORAGE_KEY);
      let loc = null;
      if (!raw && slideCountNow === 27) {
        raw = localStorage.getItem(LEGACY_STORAGE_KEY);
      }
      if (raw) {
        loc = JSON.parse(raw);
      } else if (slideCountNow > 27) {
        const oldRaw = findLegacy27Raw();
        const oldToNew = oldRaw ? buildOldToNewMap() : null;
        if (oldRaw && oldToNew) {
          loc = remap27ToCurrent(JSON.parse(oldRaw), oldToNew);
        }
      }
      if (loc && typeof loc === 'object') {
        if (loc.texts) Object.assign(base.texts, loc.texts);
        if (loc.boxes) Object.assign(base.boxes, loc.boxes);
        if (Array.isArray(loc.images)) base.images = loc.images.map(o => Object.assign({}, o));
      }
    } catch (_) {}
    return base;
  }

  const state = loadInitialState();
  const undoStack = [];
  let storageQuotaWarned = false;

  let cloudSyncTimer = null;
  function syncToCloud() {
    if (!/^https?:$/.test(location.protocol)) return;
    if (cloudSyncTimer) clearTimeout(cloudSyncTimer);
    cloudSyncTimer = setTimeout(() => {
      fetch('/api/edits', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(state)
      }).catch(() => {});
    }, 500);
  }

  function persistLocal() {
    syncToCloud();
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
      storageQuotaWarned = false;
      return true;
    } catch (_) {
      storageQuotaWarned = true;
      return false;
    }
  }

  function pushUndo() {
    undoStack.push(JSON.stringify(state));
    if (undoStack.length > 40) undoStack.shift();
  }

  /* 3. Index Deterministic Element IDs & Apply Saved Edits BEFORE KaTeX Runs */
  const stage = document.getElementById('stage');
  if (stage) {
    const slideEls = $$('.slide', stage);
    slideEls.forEach((sl, sIdx) => {
      let tCount = 0;
      $$(TEXT_SEL, sl).forEach(el => {
        if (el.closest('#s21-tbody')) return;
        const id = 's' + sIdx + '-t' + (tCount++);
        el.dataset.edId = id;
        el.dataset.origHtml = el.innerHTML;
        el.dataset.origStyle = el.getAttribute('style') || '';
        el.dataset.rawHtml = el.innerHTML;

        const savedT = state.texts[id];
        if (savedT) {
          if (typeof savedT.html === 'string') {
            el.innerHTML = savedT.html;
            el.dataset.rawHtml = savedT.html;
          }
          if (typeof savedT.style === 'string') {
            el.setAttribute('style', savedT.style);
          }
        }
      });

      let bCount = 0;
      $$(BOX_SEL, sl).forEach(bx => {
        const id = 's' + sIdx + '-b' + (bCount++);
        bx.dataset.boxId = id;
        bx.dataset.origStyle = bx.getAttribute('style') || '';

        const savedB = state.boxes[id];
        if (savedB) {
          if (typeof savedB.style === 'string') {
            bx.setAttribute('style', savedB.style);
          }
          if (savedB.tx != null) bx.dataset.tx = String(savedB.tx);
          if (savedB.ty != null) bx.dataset.ty = String(savedB.ty);
          if (savedB.deleted) {
            bx.style.display = 'none';
            bx.dataset.seDeleted = '1';
          }
        }
      });
    });
  }

  function syncCustomImages() {
    if (!stage) return;
    $$('.se-img-box', stage).forEach(el => el.remove());
    const slideEls = $$('.slide', stage);
    if (!Array.isArray(state.images)) return;
    state.images.forEach(item => {
      const sl = slideEls[item.slideIdx];
      if (!sl) return;
      const box = document.createElement('div');
      box.className = 'se-img-box';
      box.dataset.imgId = item.id;
      box.style.left = (item.left != null ? item.left : 440) + 'px';
      box.style.top = (item.top != null ? item.top : 180) + 'px';
      box.style.width = (item.width != null ? item.width : 420) + 'px';
      box.style.height = (item.height != null ? item.height : 280) + 'px';
      box.style.padding = (item.padding != null ? item.padding : 6) + 'px';
      const tx = parseFloat(item.tx || '0') || 0;
      const ty = parseFloat(item.ty || '0') || 0;
      if (tx || ty) {
        box.dataset.tx = String(tx);
        box.dataset.ty = String(ty);
        box.style.transform = 'translate(' + tx + 'px, ' + ty + 'px)';
      }
      const img = document.createElement('img');
      img.src = item.src;
      img.alt = item.name || 'Slide Image';
      box.appendChild(img);
      sl.appendChild(box);
    });
  }
  syncCustomImages();

  /* 4. Public Helper So Presentation Navigation Knows Whether Editor Locks Keys */
  let editMode = false;
  let selectedText = null;
  let selectedBox = null;
  let activeRawEl = null;

  window.isSlideEditorTyping = function () {
    const ae = document.activeElement;
    if (!ae) return false;
    if (ae.isContentEditable) return true;
    const tag = ae.tagName;
    if ((tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') && ae.closest('#se-toolbar')) {
      return true;
    }
    return false;
  };

  window.isSlideEditMode = function () {
    return editMode;
  };

  /* 5. Build Editor UI Once DOM & Main Scripts Are Ready */
  function initEditorUI() {
    if (!stage) return;

    // Toast notification
    const toast = document.createElement('div');
    toast.id = 'se-toast';
    document.body.appendChild(toast);
    let toastTimer = null;
    function showToast(msg) {
      toast.textContent = msg;
      toast.classList.add('is-show');
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => toast.classList.remove('is-show'), 2600);
    }

    // Selection & Resize Handles Overlay INSIDE #stage (1:1 slide coordinates!)
    const overlay = document.createElement('div');
    overlay.id = 'se-overlay';
    const badge = document.createElement('div');
    badge.id = 'se-box-badge';
    const hMove = document.createElement('div');
    hMove.className = 'se-handle se-h-move';
    hMove.title = 'Drag to nudge box position';
    const hDel = document.createElement('button');
    hDel.type = 'button';
    hDel.className = 'se-handle se-h-del';
    hDel.textContent = '\u00d7';
    hDel.title = 'Delete Selected Card / Box / Image (Del)';
    const hE = document.createElement('div');
    hE.className = 'se-handle se-h-e';
    hE.title = 'Drag to resize width';
    const hS = document.createElement('div');
    hS.className = 'se-handle se-h-s';
    hS.title = 'Drag to resize height';
    const hSE = document.createElement('div');
    hSE.className = 'se-handle se-h-se';
    hSE.title = 'Drag to resize width & height';
    overlay.appendChild(badge);
    overlay.appendChild(hMove);
    overlay.appendChild(hDel);
    overlay.appendChild(hE);
    overlay.appendChild(hS);
    overlay.appendChild(hSE);
    stage.appendChild(overlay);

    // Top Floating Studio Toolbar
    const tb = document.createElement('div');
    tb.id = 'se-toolbar';
    tb.setAttribute('role', 'toolbar');
    tb.setAttribute('aria-label', 'Slide Studio Editor');

    function mkBtn(label, title, cls, onClick) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'se-btn' + (cls ? ' ' + cls : '');
      b.title = title || label;
      b.textContent = label;
      b.addEventListener('mousedown', e => {
        // Keep text focus when clicking formatting buttons
        e.preventDefault();
      });
      b.addEventListener('click', onClick);
      return b;
    }

    function mkNumInput(id, widthPx, minV, maxV, stepV, title) {
      const inp = document.createElement('input');
      inp.type = 'number';
      inp.id = id;
      inp.className = 'se-input';
      inp.style.width = widthPx + 'px';
      inp.min = String(minV);
      inp.max = String(maxV);
      inp.step = String(stepV);
      inp.title = title;
      return inp;
    }

    function mkSep() {
      const s = document.createElement('div');
      s.className = 'se-sep';
      return s;
    }

    // Group 1: Mode Status & Target Info
    const statusTag = document.createElement('span');
    statusTag.className = 'se-status';
    statusTag.textContent = 'EDIT MODE';
    tb.appendChild(statusTag);

    // Group 2: Font Size & Text Formatting
    const fsLbl = document.createElement('span');
    fsLbl.className = 'se-lbl';
    fsLbl.textContent = 'Font';
    const btnFsDown = mkBtn('A\u2212', 'Decrease Font Size (-1px)', '', () => stepFontSize(-1));
    const inpFs = mkNumInput('se-fs', 52, 8, 96, 0.5, 'Type Font Size (px)');
    const btnFsUp = mkBtn('A+', 'Increase Font Size (+1px)', '', () => stepFontSize(1));
    const btnBold = mkBtn('B', 'Toggle Bold / Extra-Bold', 'se-bold', toggleBold);
    const btnAlL = mkBtn('L', 'Align Left', '', () => setAlign('left'));
    const btnAlC = mkBtn('C', 'Align Center', '', () => setAlign('center'));
    const btnAlR = mkBtn('R', 'Align Right', '', () => setAlign('right'));

    tb.appendChild(fsLbl);
    tb.appendChild(btnFsDown);
    tb.appendChild(inpFs);
    tb.appendChild(btnFsUp);
    tb.appendChild(btnBold);
    tb.appendChild(btnAlL);
    tb.appendChild(btnAlC);
    tb.appendChild(btnAlR);

    // Color swatches
    const swatchWrap = document.createElement('div');
    swatchWrap.className = 'se-swatches';
    [
      ['#0B2545', 'Ink'],
      ['#002855', 'IEEE Navy'],
      ['#00629B', 'IEEE Blue'],
      ['#00B4D8', 'Cyan'],
      ['#B45309', 'Amber Dark'],
      ['#FFB703', 'Gold'],
      ['#BE123C', 'Coral Red'],
      ['#475569', 'Muted'],
      ['#FFFFFF', 'White']
    ].forEach(pair => {
      const sw = document.createElement('button');
      sw.type = 'button';
      sw.className = 'se-color';
      sw.style.background = pair[0];
      sw.title = 'Text Color: ' + pair[1];
      sw.addEventListener('mousedown', e => e.preventDefault());
      sw.addEventListener('click', () => setTextColor(pair[0]));
      swatchWrap.appendChild(sw);
    });
    tb.appendChild(swatchWrap);
    tb.appendChild(mkSep());

    // Group 3: Box Dimensions (W, H, Padding, Parent Box, Auto)
    const bxLbl = document.createElement('span');
    bxLbl.className = 'se-lbl';
    bxLbl.textContent = 'Box W\u00d7H';
    const inpBw = mkNumInput('se-bw', 58, 40, 1340, 2, 'Box Width (px)');
    const inpBh = mkNumInput('se-bh', 58, 24, 720, 2, 'Box Height (px)');
    const padLbl = document.createElement('span');
    padLbl.className = 'se-lbl';
    padLbl.textContent = 'Pad';
    const inpBpad = mkNumInput('se-bpad', 46, 0, 80, 1, 'Box Inner Padding (px)');
    const btnParent = mkBtn('Parent', 'Select Parent Container / Column', '', selectParentBox);
    const btnAutoBox = mkBtn('Auto', 'Reset Selected Box Size to Auto', '', resetSelectedBox);
    const btnDelBox = mkBtn('Del Box', 'Delete Selected Card / Box / Image (Del)', 'se-danger', deleteSelectedBox);
    const btnAddImg = mkBtn('+ Image', 'Insert Local Image File from Computer', 'se-primary', () => openImagePicker(null));

    const fileInp = document.createElement('input');
    fileInp.type = 'file';
    fileInp.id = 'se-file-img';
    fileInp.accept = 'image/*';
    fileInp.style.display = 'none';
    tb.appendChild(fileInp);

    tb.appendChild(bxLbl);
    tb.appendChild(inpBw);
    tb.appendChild(inpBh);
    tb.appendChild(padLbl);
    tb.appendChild(inpBpad);
    tb.appendChild(btnParent);
    tb.appendChild(btnAutoBox);
    tb.appendChild(btnDelBox);
    tb.appendChild(mkSep());
    tb.appendChild(btnAddImg);
    tb.appendChild(mkSep());

    // Group 4: Undo, Reset Slide, Save Permanent HTML, Exit
    const btnUndo = mkBtn('Undo', 'Undo Last Change (Ctrl+Z)', '', performUndo);
    const btnResetSlide = mkBtn('Reset Slide', 'Restore Current Slide Defaults', 'se-warn', openResetPopover);
    const btnSaveHtml = mkBtn('Save HTML', 'Save All Edits Permanently into Presentasi-ICMA-MU.html', 'se-primary', savePermanentHtml);
    const btnExit = mkBtn('Done (E)', 'Exit Edit Mode', 'se-done', () => setEditMode(false));

    tb.appendChild(btnUndo);
    tb.appendChild(btnResetSlide);
    tb.appendChild(btnSaveHtml);
    tb.appendChild(btnExit);

    // Inline Reset Confirmation Popover (No browser confirm()!)
    const confirmBox = document.createElement('div');
    confirmBox.id = 'se-confirm';
    const cfText = document.createElement('span');
    cfText.textContent = 'Reset edits on this slide?';
    const cfSlideBtn = mkBtn('This Slide', 'Reset only active slide', 'se-warn', () => {
      resetCurrentSlide();
      confirmBox.classList.remove('is-open');
    });
    const cfAllBtn = mkBtn('All Slides', 'Reset entire presentation', 'se-danger', () => {
      resetAllSlides();
      confirmBox.classList.remove('is-open');
    });
    const cfCancel = mkBtn('Cancel', 'Cancel', '', () => confirmBox.classList.remove('is-open'));
    confirmBox.appendChild(cfText);
    confirmBox.appendChild(cfSlideBtn);
    confirmBox.appendChild(cfAllBtn);
    confirmBox.appendChild(cfCancel);
    tb.appendChild(confirmBox);

    document.body.appendChild(tb);

    function openResetPopover() {
      confirmBox.classList.toggle('is-open');
    }

    /* ---- Helper: Stage Scale Factor ---- */
    function getStageScale() {
      const rect = stage.getBoundingClientRect();
      return rect.width / 1360;
    }

    /* ---- Helper: Re-render KaTeX on a Single Element ---- */
    function renderMathOn(el) {
      if (!el) return;
      const raw = el.dataset.rawHtml || '';
      if (raw.indexOf('$') !== -1 && typeof window.renderMathInElement === 'function') {
        el.innerHTML = raw;
        window.renderMathInElement(el, KATEX_OPTS);
      }
    }

    function enterRawEdit(el) {
      if (!el || activeRawEl === el) return;
      if (activeRawEl) commitRawEdit(activeRawEl);
      const raw = el.dataset.rawHtml;
      if (raw != null && (el.querySelector('.katex') || raw.indexOf('$') !== -1)) {
        el.innerHTML = raw;
        el.dataset.isRawOpen = '1';
      }
      el.contentEditable = 'true';
      activeRawEl = el;
    }

    function commitRawEdit(el) {
      if (!el) return;
      const newHtml = el.innerHTML;
      const prevHtml = el.dataset.rawHtml;
      if (newHtml !== prevHtml) {
        pushUndo();
        el.dataset.rawHtml = newHtml;
        recordTextState(el);
      }
      el.contentEditable = 'false';
      delete el.dataset.isRawOpen;
      if (activeRawEl === el) activeRawEl = null;
      renderMathOn(el);
      syncOverlay();
    }

    function recordTextState(el) {
      const id = el.dataset.edId;
      if (!id) return;
      state.texts[id] = {
        html: el.dataset.rawHtml != null ? el.dataset.rawHtml : el.innerHTML,
        style: el.getAttribute('style') || ''
      };
      persistLocal();
    }

    function recordBoxState(bx) {
      if (bx.dataset.imgId) {
        const item = Array.isArray(state.images) ? state.images.find(o => o.id === bx.dataset.imgId) : null;
        if (item) {
          if (bx.style.width) item.width = Math.round(parseFloat(bx.style.width));
          if (bx.style.height) item.height = Math.round(parseFloat(bx.style.height));
          if (bx.style.padding !== '') item.padding = Math.round(parseFloat(bx.style.padding) || 0);
          item.tx = parseFloat(bx.dataset.tx || '0') || 0;
          item.ty = parseFloat(bx.dataset.ty || '0') || 0;
          persistLocal();
        }
        return;
      }
      const id = bx.dataset.boxId;
      if (!id) return;
      state.boxes[id] = {
        style: bx.getAttribute('style') || '',
        tx: parseFloat(bx.dataset.tx || '0') || 0,
        ty: parseFloat(bx.dataset.ty || '0') || 0,
        deleted: bx.dataset.seDeleted === '1'
      };
      persistLocal();
    }

    /* ---- Overlay Positioning & Readout Sync ---- */
    function syncOverlay() {
      if (!editMode || !selectedBox || !selectedBox.isConnected) {
        overlay.style.display = 'none';
        return;
      }
      const activeSlide = $('.slide.is-active', stage);
      if (!activeSlide || !activeSlide.contains(selectedBox)) {
        overlay.style.display = 'none';
        return;
      }
      const sRect = stage.getBoundingClientRect();
      const bRect = selectedBox.getBoundingClientRect();
      const sc = getStageScale() || 1;

      const left = (bRect.left - sRect.left) / sc;
      const top = (bRect.top - sRect.top) / sc;
      const w = bRect.width / sc;
      const h = bRect.height / sc;

      overlay.style.display = 'block';
      overlay.style.left = left + 'px';
      overlay.style.top = top + 'px';
      overlay.style.width = Math.max(16, w) + 'px';
      overlay.style.height = Math.max(16, h) + 'px';

      const clsName = (selectedBox.className || '').split(' ')[0] || selectedBox.tagName.toLowerCase();
      badge.textContent = clsName + ' (' + Math.round(w) + '\u00d7' + Math.round(h) + ')';

      if (document.activeElement !== inpBw) inpBw.value = String(Math.round(w));
      if (document.activeElement !== inpBh) inpBh.value = String(Math.round(h));
      if (document.activeElement !== inpBpad) {
        const cs = window.getComputedStyle(selectedBox);
        inpBpad.value = String(Math.round(parseFloat(cs.paddingTop) || 0));
      }
    }

    function syncTextToolbar() {
      const target = selectedText || selectedBox;
      if (!target) return;
      const cs = window.getComputedStyle(target);
      if (document.activeElement !== inpFs) {
        inpFs.value = String(Math.round((parseFloat(cs.fontSize) || 16) * 2) / 2);
      }
    }

    /* ---- Formatting Actions ---- */
    function applyFontSize(pxVal) {
      const target = selectedText || selectedBox;
      if (!target) { showToast('Click any text or card first'); return; }
      const v = clamp(pxVal, 8, 110);
      pushUndo();
      target.style.fontSize = v + 'px';
      inpFs.value = String(v);
      if (target.dataset.edId) recordTextState(target);
      if (target.dataset.boxId) recordBoxState(target);
      syncOverlay();
    }

    function stepFontSize(delta) {
      const target = selectedText || selectedBox;
      if (!target) { showToast('Click any text or card first'); return; }
      const cur = parseFloat(window.getComputedStyle(target).fontSize) || 16;
      applyFontSize(Math.round((cur + delta) * 2) / 2);
    }

    function toggleBold() {
      const target = selectedText || selectedBox;
      if (!target) return;
      pushUndo();
      const fw = parseInt(window.getComputedStyle(target).fontWeight, 10) || 600;
      target.style.fontWeight = fw >= 750 ? '600' : '800';
      if (target.dataset.edId) recordTextState(target);
      if (target.dataset.boxId) recordBoxState(target);
    }

    function setAlign(al) {
      const target = selectedText || selectedBox;
      if (!target) return;
      pushUndo();
      target.style.textAlign = al;
      if (target.dataset.edId) recordTextState(target);
      if (target.dataset.boxId) recordBoxState(target);
    }

    function setTextColor(hex) {
      const target = selectedText || selectedBox;
      if (!target) return;
      pushUndo();
      target.style.color = hex;
      if (target.dataset.edId) recordTextState(target);
      if (target.dataset.boxId) recordBoxState(target);
    }

    inpFs.addEventListener('change', () => {
      const v = parseFloat(inpFs.value);
      if (!Number.isNaN(v)) applyFontSize(v);
    });
    inpFs.addEventListener('keydown', e => {
      if (e.key === 'Enter') {
        const v = parseFloat(inpFs.value);
        if (!Number.isNaN(v)) applyFontSize(v);
        inpFs.blur();
      }
    });

    /* ---- Box Width / Height / Padding Actions ---- */
    function applyBoxWidth(wPx, skipUndo) {
      if (!selectedBox) return;
      if (!skipUndo) pushUndo();
      const w = clamp(Math.round(wPx), 50, 1340);
      const parent = selectedBox.parentElement;
      const pDisp = parent ? window.getComputedStyle(parent).display : '';
      const pDir = parent ? window.getComputedStyle(parent).flexDirection : '';
      if (pDisp === 'flex' && pDir === 'row') {
        selectedBox.style.flex = '0 0 ' + w + 'px';
      }
      selectedBox.style.width = w + 'px';
      selectedBox.style.maxWidth = 'none';
      recordBoxState(selectedBox);
      if (window.refreshResultCharts) window.refreshResultCharts();
      syncOverlay();
    }

    function applyBoxHeight(hPx, skipUndo) {
      if (!selectedBox) return;
      if (!skipUndo) pushUndo();
      const h = clamp(Math.round(hPx), 24, 720);
      const parent = selectedBox.parentElement;
      const pDisp = parent ? window.getComputedStyle(parent).display : '';
      const pDir = parent ? window.getComputedStyle(parent).flexDirection : '';
      if (pDisp === 'flex' && pDir === 'column') {
        selectedBox.style.flex = '0 0 ' + h + 'px';
      }
      selectedBox.style.height = h + 'px';
      selectedBox.style.minHeight = h + 'px';
      recordBoxState(selectedBox);
      if (window.refreshResultCharts) window.refreshResultCharts();
      syncOverlay();
    }

    function applyBoxPadding(pPx) {
      if (!selectedBox) return;
      pushUndo();
      const p = clamp(Math.round(pPx), 0, 80);
      selectedBox.style.padding = p + 'px';
      recordBoxState(selectedBox);
      if (window.refreshResultCharts) window.refreshResultCharts();
      syncOverlay();
    }

    [inpBw, inpBh, inpBpad].forEach(inp => {
      inp.addEventListener('keydown', e => {
        if (e.key === 'Enter') inp.blur();
      });
    });
    inpBw.addEventListener('change', () => {
      const v = parseFloat(inpBw.value);
      if (!Number.isNaN(v)) applyBoxWidth(v, false);
    });
    inpBh.addEventListener('change', () => {
      const v = parseFloat(inpBh.value);
      if (!Number.isNaN(v)) applyBoxHeight(v, false);
    });
    inpBpad.addEventListener('change', () => {
      const v = parseFloat(inpBpad.value);
      if (!Number.isNaN(v)) applyBoxPadding(v);
    });

    function selectParentBox() {
      if (!selectedBox || !selectedBox.parentElement) return;
      const par = selectedBox.parentElement.closest('[data-box-id]');
      if (par) {
        selectedBox = par;
        syncOverlay();
        syncTextToolbar();
        showToast('Selected parent: ' + ((par.className || '').split(' ')[0] || par.tagName));
      } else {
        showToast('Already at top-level container');
      }
    }

    function resetSelectedBox() {
      if (!selectedBox) return;
      if (selectedBox.dataset.imgId) {
        const item = Array.isArray(state.images) ? state.images.find(o => o.id === selectedBox.dataset.imgId) : null;
        if (!item) return;
        pushUndo();
        item.tx = 0; item.ty = 0;
        item.padding = 6;
        item.width = item.origW || 420;
        item.height = item.origH || 280;
        selectedBox.style.transform = '';
        selectedBox.style.padding = '6px';
        selectedBox.style.width = item.width + 'px';
        selectedBox.style.height = item.height + 'px';
        delete selectedBox.dataset.tx;
        delete selectedBox.dataset.ty;
        persistLocal();
        syncOverlay();
        showToast('Image box restored to default size');
        return;
      }
      pushUndo();
      selectedBox.setAttribute('style', selectedBox.dataset.origStyle || '');
      delete selectedBox.dataset.tx;
      delete selectedBox.dataset.ty;
      delete selectedBox.dataset.seDeleted;
      delete state.boxes[selectedBox.dataset.boxId];
      persistLocal();
      if (window.refreshResultCharts) window.refreshResultCharts();
      syncOverlay();
      showToast('Box size restored to auto');
    }

    function deleteSelectedBox() {
      if (!selectedBox) {
        showToast('Click any card, box, or image first');
        return;
      }
      if (activeRawEl) commitRawEdit(activeRawEl);

      if (selectedBox.dataset.imgId) {
        const imgId = selectedBox.dataset.imgId;
        pushUndo();
        if (Array.isArray(state.images)) {
          state.images = state.images.filter(o => o.id !== imgId);
        }
        selectedBox.remove();
        selectedBox = null;
        selectedText = null;
        persistLocal();
        syncOverlay();
        showToast('Image removed (Ctrl+Z to undo)');
        return;
      }

      if (!selectedBox.dataset.boxId) return;
      pushUndo();
      selectedBox.dataset.seDeleted = '1';
      selectedBox.style.display = 'none';
      recordBoxState(selectedBox);
      selectedBox = null;
      selectedText = null;
      syncOverlay();
      if (window.refreshResultCharts) window.refreshResultCharts();
      showToast('Card / Box deleted (Ctrl+Z to undo)');
    }

    let pendingImgReplaceId = null;
    function openImagePicker(replaceId) {
      pendingImgReplaceId = replaceId || null;
      fileInp.value = '';
      fileInp.click();
    }

    function processLocalImageFile(file) {
      if (!file || !file.type || file.type.indexOf('image/') !== 0) {
        showToast('Please select a valid image file');
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        const rawUrl = String(reader.result || '');
        const probe = new Image();
        probe.onload = () => {
          const nw = probe.naturalWidth || 420;
          const nh = probe.naturalHeight || 280;
          let finalUrl = rawUrl;
          const isStaticBitmap = file.type !== 'image/svg+xml' && file.type !== 'image/gif';
          if (isStaticBitmap && (Math.max(nw, nh) > 1400 || rawUrl.length > 380000)) {
            const sc = Math.min(1, 1400 / Math.max(nw, nh));
            const cw = Math.max(1, Math.round(nw * sc));
            const ch = Math.max(1, Math.round(nh * sc));
            const c = document.createElement('canvas');
            c.width = cw;
            c.height = ch;
            const ctx = c.getContext('2d');
            if (ctx) {
              ctx.drawImage(probe, 0, 0, cw, ch);
              try {
                finalUrl = c.toDataURL('image/webp', 0.88);
              } catch (_) {
                finalUrl = c.toDataURL('image/png');
              }
            }
          }

          const fitSc = Math.min(460 / nw, 340 / nh, 1);
          const boxW = Math.max(140, Math.round(nw * fitSc) + 12);
          const boxH = Math.max(100, Math.round(nh * fitSc) + 12);

          if (pendingImgReplaceId && Array.isArray(state.images)) {
            const existing = state.images.find(o => o.id === pendingImgReplaceId);
            if (existing) {
              pushUndo();
              existing.src = finalUrl;
              existing.name = file.name;
              const ok = persistLocal();
              syncCustomImages();
              const domBox = stage.querySelector('[data-img-id="' + existing.id + '"]');
              if (domBox) { selectedBox = domBox; selectedText = null; }
              syncOverlay();
              showToast(ok ? 'Image replaced' : 'Image replaced (click Save HTML to keep permanently)');
              pendingImgReplaceId = null;
              return;
            }
          }

          const activeSlide = $('.slide.is-active', stage);
          const slideIdx = activeSlide ? $$('.slide', stage).indexOf(activeSlide) : 0;
          if (slideIdx < 0) return;

          const newId = 'img-' + Date.now() + '-' + Math.random().toString(36).slice(2, 6);
          const item = {
            id: newId,
            slideIdx: slideIdx,
            src: finalUrl,
            name: file.name,
            left: Math.round((1360 - boxW) / 2),
            top: Math.round((765 - boxH) / 2 + 24),
            width: boxW,
            height: boxH,
            origW: boxW,
            origH: boxH,
            padding: 6,
            tx: 0,
            ty: 0
          };
          pushUndo();
          if (!Array.isArray(state.images)) state.images = [];
          state.images.push(item);
          const ok = persistLocal();
          syncCustomImages();
          const newDom = stage.querySelector('[data-img-id="' + newId + '"]');
          if (newDom) {
            selectedBox = newDom;
            selectedText = null;
            syncOverlay();
          }
          showToast(ok
            ? 'Image inserted \u2014 drag handles to move/resize, double-click to swap'
            : 'Image inserted (too large for draft cache \u2014 click Save HTML to keep)');
          pendingImgReplaceId = null;
        };
        probe.onerror = () => showToast('Failed to decode selected image');
        probe.src = rawUrl;
      };
      reader.readAsDataURL(file);
    }

    fileInp.addEventListener('change', () => {
      const f = fileInp.files && fileInp.files[0];
      if (f) processLocalImageFile(f);
    });

    /* ---- Drag Handles for Interactive Width / Height / Move ---- */
    let dragInfo = null;
    function startHandleDrag(mode, ev) {
      if (!selectedBox) return;
      ev.preventDefault();
      ev.stopPropagation();
      pushUndo();
      const sc = getStageScale() || 1;
      const rect = selectedBox.getBoundingClientRect();
      dragInfo = {
        mode: mode,
        startX: ev.clientX,
        startY: ev.clientY,
        startW: rect.width / sc,
        startH: rect.height / sc,
        startTx: parseFloat(selectedBox.dataset.tx || '0') || 0,
        startTy: parseFloat(selectedBox.dataset.ty || '0') || 0,
        scale: sc
      };
    }

    hE.addEventListener('mousedown', e => startHandleDrag('e', e));
    hS.addEventListener('mousedown', e => startHandleDrag('s', e));
    hSE.addEventListener('mousedown', e => startHandleDrag('se', e));
    hMove.addEventListener('mousedown', e => startHandleDrag('move', e));
    hDel.addEventListener('mousedown', e => {
      e.preventDefault();
      e.stopPropagation();
    });
    hDel.addEventListener('click', e => {
      e.stopPropagation();
      deleteSelectedBox();
    });

    window.addEventListener('mousemove', e => {
      if (!dragInfo || !selectedBox) return;
      const dx = (e.clientX - dragInfo.startX) / dragInfo.scale;
      const dy = (e.clientY - dragInfo.startY) / dragInfo.scale;
      if (dragInfo.mode === 'e' || dragInfo.mode === 'se') {
        applyBoxWidth(dragInfo.startW + dx, true);
      }
      if (dragInfo.mode === 's' || dragInfo.mode === 'se') {
        applyBoxHeight(dragInfo.startH + dy, true);
      }
      if (dragInfo.mode === 'move') {
        const nx = Math.round(dragInfo.startTx + dx);
        const ny = Math.round(dragInfo.startTy + dy);
        selectedBox.dataset.tx = String(nx);
        selectedBox.dataset.ty = String(ny);
        selectedBox.style.transform = 'translate(' + nx + 'px, ' + ny + 'px)';
        recordBoxState(selectedBox);
        syncOverlay();
      }
    });

    window.addEventListener('mouseup', () => {
      if (dragInfo) dragInfo = null;
    });

    /* ---- Click & Typing Handlers Inside Stage When Edit Mode Is Active ---- */
    stage.addEventListener('click', e => {
      if (!editMode) return;
      if (e.target.closest('#se-overlay') || e.target.closest('#section-rail')) return;

      // Prevent slide jump buttons (like Agenda cards or Start button) from navigating while editing
      if (e.target.closest('[data-goto]') || e.target.closest('#btn-start') || e.target.closest('[data-s21-sort]')) {
        e.stopImmediatePropagation();
        e.preventDefault();
      }

      const txtEl = e.target.closest('[data-ed-id]');
      const boxEl = e.target.closest('[data-box-id], [data-img-id]');

      if (activeRawEl && activeRawEl !== txtEl) {
        commitRawEdit(activeRawEl);
      }

      selectedText = txtEl || null;
      selectedBox = boxEl || (txtEl ? txtEl.closest('[data-box-id], [data-img-id]') : null);

      if (txtEl) {
        enterRawEdit(txtEl);
        txtEl.focus();
      }
      syncTextToolbar();
      syncOverlay();
    }, true);

    stage.addEventListener('dblclick', e => {
      if (!editMode) return;
      const imgBox = e.target.closest('[data-img-id]');
      if (imgBox) {
        e.stopPropagation();
        openImagePicker(imgBox.dataset.imgId);
      }
    }, true);

    stage.addEventListener('input', e => {
      if (!editMode) return;
      const txtEl = e.target.closest('[data-ed-id]');
      if (txtEl) {
        txtEl.dataset.rawHtml = txtEl.innerHTML;
        recordTextState(txtEl);
        syncOverlay();
      }
    });

    stage.addEventListener('focusout', e => {
      const txtEl = e.target && e.target.closest ? e.target.closest('[data-ed-id]') : null;
      if (txtEl && txtEl === activeRawEl) {
        setTimeout(() => {
          if (document.activeElement !== txtEl) commitRawEdit(txtEl);
        }, 80);
      }
    });

    /* ---- Undo & Reset ---- */
    function applyFullStateSnapshot(snapObj) {
      state.texts = snapObj.texts || {};
      state.boxes = snapObj.boxes || {};
      state.images = Array.isArray(snapObj.images) ? snapObj.images.map(o => Object.assign({}, o)) : [];
      persistLocal();

      $$('[data-ed-id]', stage).forEach(el => {
        const id = el.dataset.edId;
        const t = state.texts[id];
        const html = t && typeof t.html === 'string' ? t.html : el.dataset.origHtml;
        const st = t && typeof t.style === 'string' ? t.style : (el.dataset.origStyle || '');
        el.innerHTML = html;
        el.dataset.rawHtml = html;
        el.setAttribute('style', st);
        renderMathOn(el);
      });

      $$('[data-box-id]', stage).forEach(bx => {
        const id = bx.dataset.boxId;
        const b = state.boxes[id];
        bx.setAttribute('style', b && typeof b.style === 'string' ? b.style : (bx.dataset.origStyle || ''));
        if (b && b.tx != null) bx.dataset.tx = String(b.tx); else delete bx.dataset.tx;
        if (b && b.ty != null) bx.dataset.ty = String(b.ty); else delete bx.dataset.ty;
        if (b && b.deleted) {
          bx.style.display = 'none';
          bx.dataset.seDeleted = '1';
        } else {
          delete bx.dataset.seDeleted;
        }
      });

      syncCustomImages();
      if (window.refreshResultCharts) window.refreshResultCharts();
      syncOverlay();
      syncTextToolbar();
    }

    function performUndo() {
      if (activeRawEl) commitRawEdit(activeRawEl);
      if (!undoStack.length) { showToast('Nothing to undo'); return; }
      const prev = JSON.parse(undoStack.pop());
      applyFullStateSnapshot(prev);
      showToast('Undid last change');
    }

    function resetCurrentSlide() {
      if (activeRawEl) commitRawEdit(activeRawEl);
      const activeSlide = $('.slide.is-active', stage);
      if (!activeSlide) return;
      const activeIdx = $$('.slide', stage).indexOf(activeSlide);
      pushUndo();
      $$('[data-ed-id]', activeSlide).forEach(el => {
        delete state.texts[el.dataset.edId];
        el.innerHTML = el.dataset.origHtml;
        el.dataset.rawHtml = el.dataset.origHtml;
        el.setAttribute('style', el.dataset.origStyle || '');
        renderMathOn(el);
      });
      $$('[data-box-id]', activeSlide).forEach(bx => {
        delete state.boxes[bx.dataset.boxId];
        bx.setAttribute('style', bx.dataset.origStyle || '');
        delete bx.dataset.tx;
        delete bx.dataset.ty;
        delete bx.dataset.seDeleted;
      });
      if (Array.isArray(state.images) && activeIdx >= 0) {
        state.images = state.images.filter(o => o.slideIdx !== activeIdx);
      }
      syncCustomImages();
      persistLocal();
      if (window.refreshResultCharts) window.refreshResultCharts();
      syncOverlay();
      showToast('Current slide restored to default');
    }

    function resetAllSlides() {
      if (activeRawEl) commitRawEdit(activeRawEl);
      pushUndo();
      applyFullStateSnapshot({ texts: {}, boxes: {}, images: [] });
      showToast('All slides restored to original');
    }

    /* ---- Save Permanently into Presentasi-ICMA-MU.html ---- */
    async function savePermanentHtml() {
      if (activeRawEl) commitRawEdit(activeRawEl);
      const jsonStr = JSON.stringify(state).replace(/<\/script/gi, '<\\/script');
      const tagRegex = /<script id="saved-slide-edits">[\s\S]*?<\/script>/;
      const replacement = '<script id="saved-slide-edits">window.SAVED_SLIDE_EDITS = ' + jsonStr + ';<\/script>';
      let outHtml = window.__PRISTINE_HTML__;
      if (tagRegex.test(outHtml)) {
        outHtml = outHtml.replace(tagRegex, () => replacement);
      } else {
        outHtml = outHtml.replace('</body>', () => '  ' + replacement + '\n</body>');
      }

      const curFileName = decodeURIComponent((location.pathname.split('/').pop() || 'Presentasi-ICMA-MU.html'));
      if (typeof window.showSaveFilePicker === 'function') {
        try {
          const handle = await window.showSaveFilePicker({
            suggestedName: curFileName,
            types: [{ description: 'HTML Presentation', accept: { 'text/html': ['.html'] } }]
          });
          const writable = await handle.createWritable();
          await writable.write(outHtml);
          await writable.close();
          window.__PRISTINE_HTML__ = outHtml;
          showToast('Saved permanently to HTML file!');
          return;
        } catch (err) {
          if (err && err.name === 'AbortError') return;
        }
      }

      // Universal download fallback
      const blob = new Blob([outHtml], { type: 'text/html;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = curFileName;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 1500);
      showToast('Downloaded updated Presentasi-ICMA-MU.html');
    }

    /* ---- Toggle Edit Mode ---- */
    const hudBtnEdit = document.getElementById('btn-edit');
    function setEditMode(on) {
      if (!on && activeRawEl) commitRawEdit(activeRawEl);
      editMode = on;
      document.body.classList.toggle('edit-mode', editMode);
      tb.classList.toggle('is-open', editMode);
      confirmBox.classList.remove('is-open');
      if (hudBtnEdit) hudBtnEdit.classList.toggle('is-on', editMode);
      if (window.fitPresentationStage) window.fitPresentationStage();
      if (!editMode) {
        selectedText = null;
        selectedBox = null;
        overlay.style.display = 'none';
      } else {
        setTimeout(syncOverlay, 30);
        showToast('Edit Mode ON \u2014 Click any text to type, or drag blue handles to resize boxes');
      }
    }

    if (hudBtnEdit) {
      hudBtnEdit.addEventListener('click', () => setEditMode(!editMode));
    }

    window.addEventListener('keydown', e => {
      if ((e.ctrlKey || e.metaKey) && (e.key === 'z' || e.key === 'Z') && editMode && !window.isSlideEditorTyping()) {
        e.preventDefault();
        performUndo();
        return;
      }
      if (window.isSlideEditorTyping()) {
        if (e.key === 'Escape' && document.activeElement) {
          document.activeElement.blur();
        }
        return;
      }
      if (e.key === 'Delete' && editMode && selectedBox && !window.isSlideEditorTyping()) {
        e.preventDefault();
        deleteSelectedBox();
      } else if (e.key === 'e' || e.key === 'E') {
        e.preventDefault();
        setEditMode(!editMode);
      } else if (e.key === 'Escape' && editMode) {
        setEditMode(false);
      }
    });

    // Keep selection overlay synced on slide switch & window resize
    window.addEventListener('resize', () => setTimeout(syncOverlay, 30));
    const slideObs = new MutationObserver(() => {
      if (activeRawEl) commitRawEdit(activeRawEl);
      selectedText = null;
      selectedBox = null;
      syncOverlay();
    });
    $$('.slide', stage).forEach(sl => slideObs.observe(sl, { attributes: true, attributeFilter: ['class'] }));
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => setTimeout(initEditorUI, 40));
  } else {
    setTimeout(initEditorUI, 40);
  }
})();
