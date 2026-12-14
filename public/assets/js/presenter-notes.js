/* ==========================================================================
   Presenter Notes Drawer (Cloud-Synced with Neon PostgreSQL)
   ========================================================================== */
(function () {
  'use strict';

  const btnNotes = document.getElementById('btn-notes');
  const drawer = document.getElementById('notes-drawer');
  const lbl = document.getElementById('notes-slide-lbl');
  const statusEl = document.getElementById('notes-status');
  const textarea = document.getElementById('notes-textarea');
  if (!btnNotes || !drawer || !textarea) return;

  const notesMap = Object.assign({}, window.SAVED_PRESENTER_NOTES || {});
  let saveTimer = null;

  function activeSlideIdx() {
    const active = document.querySelector('#stage .slide.is-active');
    if (!active) return 0;
    const n = parseInt(active.getAttribute('data-slide') || '0', 10);
    return Number.isFinite(n) ? n : 0;
  }

  function refreshNoteUI() {
    const idx = activeSlideIdx();
    if (lbl) lbl.textContent = 'Presenter Notes · Slide ' + String(idx + 1).padStart(2, '0');
    textarea.value = notesMap[idx] || '';
  }

  function saveNote(idx, text) {
    notesMap[idx] = text;
    if (statusEl) statusEl.textContent = 'Saving...';
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      fetch('/api/notes', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ slideIndex: idx, noteText: text })
      })
        .then(r => {
          if (statusEl) statusEl.textContent = r.ok ? 'Saved to Neon' : 'Save Error';
        })
        .catch(() => {
          if (statusEl) statusEl.textContent = 'Offline';
        });
    }, 450);
  }

  btnNotes.addEventListener('click', () => {
    const open = drawer.classList.toggle('is-open');
    btnNotes.classList.toggle('is-active', open);
    if (open) {
      refreshNoteUI();
      textarea.focus();
    }
  });

  textarea.addEventListener('input', () => {
    saveNote(activeSlideIdx(), textarea.value);
  });

  // Stop slide navigation keys when typing in notes
  textarea.addEventListener('keydown', e => {
    e.stopPropagation();
  });

  window.addEventListener('keydown', e => {
    const tag = (document.activeElement && document.activeElement.tagName) || '';
    if (tag === 'INPUT' || tag === 'TEXTAREA' || (document.activeElement && document.activeElement.isContentEditable)) return;
    if (e.key === 'n' || e.key === 'N') {
      e.preventDefault();
      btnNotes.click();
    }
  });

  // Watch slide changes via MutationObserver on #stage slides
  const stage = document.getElementById('stage');
  if (stage) {
    const obs = new MutationObserver(() => {
      if (drawer.classList.contains('is-open')) refreshNoteUI();
    });
    obs.observe(stage, { attributes: true, subtree: true, attributeFilter: ['class'] });
  }

  refreshNoteUI();
})();
