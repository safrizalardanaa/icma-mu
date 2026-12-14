
    (function () {
      const $ = (s, r) => (r || document).querySelector(s);
      const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
      const lerp = (a, b, u) => a + (b - a) * u;
      const hash = n => {
        const s = Math.sin(n * 127.1 + 311.7) * 43758.5453;
        return s - Math.floor(s);
      };

      const PAL = {
        navy: '#002855',
        blue: '#00629B',
        cyan: '#00B4D8',
        alir: '#48CAE4',
        aks: '#FFB703',
        merah: '#EF476F',
        teks: '#0B2545'
      };

      /* ---- 1. Offline KaTeX Math Rendering ---- */
      if (typeof renderMathInElement === 'function') {
        renderMathInElement(document.getElementById('stage'), {
          delimiters: [
            { left: '$$', right: '$$', display: true },
            { left: '$', right: '$', display: false }
          ],
          throwOnError: false
        });
      }

      /* ---- 2. Responsive 16:9 Stage Scaling (78px HUD Safe Clearance) ---- */
      const stage = $('#stage');
      function fitStage() {
        const vw = window.innerWidth;
        const vh = window.innerHeight;
        const padX = vw < 700 ? 12 : 36;
        const extraTop = document.body.classList.contains('edit-mode') ? 44 : 0;
        const scale = Math.min((vw - padX) / 1360, (vh - 78 - extraTop) / 765);
        stage.style.transform = 'scale(' + Math.max(0.2, scale) + ')';
      }
      window.fitPresentationStage = fitStage;
      window.addEventListener('resize', fitStage);
      fitStage();

      /* ---- 3. Slide Navigation State ---- */
      const slides = $$('.slide');
      const total = slides.length;
      let current = 0;

      const counterEl = $('#slide-counter');
      const progressEl = $('#progress-fill');
      const btnPrev = $('#btn-prev');
      const btnNext = $('#btn-next');

      function pad2(n) { return n < 10 ? '0' + n : String(n); }

      function goTo(index) {
        const target = Math.max(0, Math.min(total - 1, index));
        current = target;
        slides.forEach((el, idx) => {
          el.classList.toggle('is-active', idx === current);
          el.classList.toggle('is-prev', idx < current);
        });
        counterEl.textContent = pad2(current + 1) + ' / ' + pad2(total);
        progressEl.style.width = (((current + 1) / total) * 100) + '%';
        btnPrev.disabled = current === 0;
        btnNext.disabled = current === total - 1;
        stage.classList.toggle('is-cover', current === 0);
        syncSectionRail();
        if (window.refreshResultCharts) setTimeout(window.refreshResultCharts, 25);
      }

      function nextSlide() { if (current < total - 1) goTo(current + 1); }
      function prevSlide() { if (current > 0) goTo(current - 1); }

      $('#btn-start').addEventListener('click', () => goTo(1));
      btnPrev.addEventListener('click', prevSlide);
      btnNext.addEventListener('click', nextSlide);
      $('#btn-outline').addEventListener('click', () => goTo(1));

      $$('[data-goto]').forEach(btn => {
        btn.addEventListener('click', () => {
          const idx = parseInt(btn.dataset.goto, 10);
          if (!Number.isNaN(idx)) goTo(idx);
        });
      });

      /* ---- 3b. Integrated Left Section Rail (Active Glow + Sub-Slide Pills) ---- */
      const sectionRail = $('#section-rail');
      const SECTIONS = [
        { label: 'Cover', start: 0, end: 0, icon: '/assets/icons/globe-economy.png' },
        { label: 'Outline', start: 1, end: 1, icon: '/assets/icons/sliders-sens.png' },
        { label: 'Background', start: 2, end: 5, icon: '/assets/icons/chart-up.png' },
        { label: 'BSL Model', start: 6, end: 10, icon: '/assets/icons/brain-fusion.png' },
        { label: 'MO-BPBO', start: 11, end: 16, icon: '/assets/icons/eagle-prey.png' },
        { label: 'Methodology', start: 17, end: 20, icon: '/assets/icons/database-filter.png' },
        { label: 'Results', start: 21, end: 30, icon: '/assets/icons/trophy-pareto.png' },
        { label: 'Conclusions', start: 31, end: 32, icon: '/assets/icons/lightbulb-future.png' }
      ];

      function buildSectionRail() {
        sectionRail.textContent = '';
        const kicker = document.createElement('div');
        kicker.className = 'rail-kicker';
        kicker.textContent = 'Sections';
        sectionRail.appendChild(kicker);

        SECTIONS.forEach((sec, sIdx) => {
          const group = document.createElement('div');
          group.className = 'rail-group';
          group.dataset.sidx = String(sIdx);

          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'rail-btn';
          btn.title = 'Jump to ' + sec.label + ' (Slide ' + pad2(sec.start + 1) + ')';

          const ico = document.createElement('img');
          ico.className = 'rail-ico';
          ico.src = sec.icon;
          ico.alt = '';

          const txt = document.createElement('div');
          txt.className = 'rail-txt';

          const lbl = document.createElement('span');
          lbl.className = 'rail-lbl';
          lbl.textContent = sec.label;

          const rng = document.createElement('span');
          rng.className = 'rail-rng';
          rng.textContent = sec.start === sec.end
            ? 'Slide ' + pad2(sec.start + 1)
            : pad2(sec.start + 1) + '\u2013' + pad2(sec.end + 1);

          txt.appendChild(lbl);
          txt.appendChild(rng);
          btn.appendChild(ico);
          btn.appendChild(txt);
          btn.addEventListener('click', () => goTo(sec.start));
          group.appendChild(btn);

          if (sec.end > sec.start) {
            const dots = document.createElement('div');
            dots.className = 'rail-dots';
            for (let i = sec.start; i <= sec.end; i++) {
              const dot = document.createElement('button');
              dot.type = 'button';
              dot.className = 'rail-dot';
              dot.dataset.slideIdx = String(i);
              dot.textContent = pad2(i + 1);
              dot.title = 'Slide ' + pad2(i + 1) + ': ' + (slides[i] ? (slides[i].dataset.title || '') : '');
              dot.addEventListener('click', () => goTo(i));
              dots.appendChild(dot);
            }
            group.appendChild(dots);
          }

          sectionRail.appendChild(group);
        });
      }

      function syncSectionRail() {
        $$('.rail-group', sectionRail).forEach((group, sIdx) => {
          const sec = SECTIONS[sIdx];
          const isSecActive = current >= sec.start && current <= sec.end;
          const btn = $('.rail-btn', group);
          if (btn) btn.classList.toggle('is-active', isSecActive);
          group.classList.toggle('is-open', isSecActive && sec.end > sec.start);
          $$('.rail-dot', group).forEach(dot => {
            dot.classList.toggle('is-current', parseInt(dot.dataset.slideIdx, 10) === current);
          });
        });
      }

      buildSectionRail();

      /* ---- 4. Expanded Chart Modal State Helper ---- */
      const icExpModal = $('#ic-expand-modal');

      /* ---- 5. Presentation Timer (T) ---- */
      let timerRunning = false;
      let elapsedMs = 0;
      let lastTick = 0;
      const timerWrap = $('#timer-wrap');
      const timerReadout = $('#timer-readout');
      const icoPlay = $('#ico-timer-play');
      const icoPause = $('#ico-timer-pause');

      function renderTimer() {
        const totalSec = Math.floor(elapsedMs / 1000);
        timerReadout.textContent = pad2(Math.floor(totalSec / 60)) + ':' + pad2(totalSec % 60);
      }
      function toggleTimerPlay() {
        timerRunning = !timerRunning;
        if (timerRunning) lastTick = performance.now();
        icoPlay.style.display = timerRunning ? 'none' : 'block';
        icoPause.style.display = timerRunning ? 'block' : 'none';
      }
      function resetTimer() {
        timerRunning = false;
        elapsedMs = 0;
        icoPlay.style.display = 'block';
        icoPause.style.display = 'none';
        renderTimer();
      }
      function toggleTimerVisibility() { timerWrap.classList.toggle('is-hidden'); }
      $('#btn-timer-toggle').addEventListener('click', toggleTimerPlay);
      $('#btn-timer-reset').addEventListener('click', resetTimer);

      /* ---- 6. Animation Pause / Play (P) ---- */
      let animPlaying = true;
      let animElapsed = 0;
      let prevLoopNow = performance.now();
      const btnAnim = $('#btn-anim');
      const lblAnim = $('#lbl-anim');
      const icoAnimPause = $('#ico-anim-pause');
      const icoAnimPlay = $('#ico-anim-play');

      function toggleAnim() {
        animPlaying = !animPlaying;
        btnAnim.classList.toggle('is-on', !animPlaying);
        lblAnim.textContent = animPlaying ? 'Pause' : 'Play';
        icoAnimPause.style.display = animPlaying ? 'block' : 'none';
        icoAnimPlay.style.display = animPlaying ? 'none' : 'block';
      }
      btnAnim.addEventListener('click', toggleAnim);

      /* ---- 7. Virtual Laser Pointer (L) ---- */
      let laserOn = false;
      const btnLaser = $('#btn-laser');
      const laserDot = $('#laser-dot');
      const laserCanvas = $('#laser-trail');
      const laserCtx = laserCanvas.getContext('2d');
      const trailPoints = [];

      function resizeLaserCanvas() {
        laserCanvas.width = window.innerWidth;
        laserCanvas.height = window.innerHeight;
      }
      window.addEventListener('resize', resizeLaserCanvas);
      resizeLaserCanvas();

      function setLaser(state) {
        laserOn = state;
        document.body.classList.toggle('laser-active', laserOn);
        btnLaser.classList.toggle('is-laser-on', laserOn);
        laserDot.style.display = laserOn ? 'block' : 'none';
        laserCanvas.style.display = laserOn ? 'block' : 'none';
        if (!laserOn) {
          trailPoints.length = 0;
          laserCtx.clearRect(0, 0, laserCanvas.width, laserCanvas.height);
        }
      }
      btnLaser.addEventListener('click', () => setLaser(!laserOn));
      window.addEventListener('mousemove', e => {
        wakeHud();
        if (!laserOn) return;
        laserDot.style.transform = 'translate3d(' + e.clientX + 'px, ' + e.clientY + 'px, 0)';
        trailPoints.push({ x: e.clientX, y: e.clientY, at: performance.now() });
        if (trailPoints.length > 26) trailPoints.shift();
      });

      function drawLaserTrail(now) {
        if (!laserOn) return;
        laserCtx.clearRect(0, 0, laserCanvas.width, laserCanvas.height);
        while (trailPoints.length && now - trailPoints[0].at > 260) trailPoints.shift();
        if (trailPoints.length < 2) return;
        for (let i = 1; i < trailPoints.length; i++) {
          const p0 = trailPoints[i - 1], p1 = trailPoints[i];
          const age = 1 - (now - p1.at) / 260;
          laserCtx.strokeStyle = 'rgba(255, 30, 66, ' + (Math.max(0, age) * 0.55).toFixed(2) + ')';
          laserCtx.lineWidth = Math.max(1.5, age * 6);
          laserCtx.lineCap = 'round';
          laserCtx.beginPath(); laserCtx.moveTo(p0.x, p0.y); laserCtx.lineTo(p1.x, p1.y); laserCtx.stroke();
        }
      }

      /* ---- 8. Fullscreen (F) & HUD Auto-Dim ---- */
      function toggleFullscreen() {
        if (!document.fullscreenElement) document.documentElement.requestFullscreen().catch(() => { });
        else document.exitFullscreen().catch(() => { });
      }
      $('#btn-fs').addEventListener('click', toggleFullscreen);
      document.addEventListener('fullscreenchange', fitStage);

      const hud = $('#hud');
      let idleTimer = null;
      function wakeHud() {
        hud.classList.remove('is-idle');
        clearTimeout(idleTimer);
        idleTimer = setTimeout(() => hud.classList.add('is-idle'), 3200);
      }
      wakeHud();

      /* ---- 9. Keyboard & Touch Controls ---- */
      window.addEventListener('keydown', e => {
        if (window.isSlideEditorTyping && window.isSlideEditorTyping()) return;
        wakeHud();
        const k = e.key;
        if (k === 'Escape') {
          if (laserOn) setLaser(false);
          return;
        }
        if (window.isSlideEditMode && window.isSlideEditMode() && (k === ' ' || k === 'e' || k === 'E')) return;
        if (icExpModal && icExpModal.classList.contains('is-open')) return;

        if (k === 'ArrowRight' || k === ' ' || k === 'PageDown') { e.preventDefault(); nextSlide(); }
        else if (k === 'ArrowLeft' || k === 'PageUp') { e.preventDefault(); prevSlide(); }
        else if (k === 'Home') { e.preventDefault(); goTo(0); }
        else if (k === 'End') { e.preventDefault(); goTo(total - 1); }
        else if (k === 'p' || k === 'P') { e.preventDefault(); toggleAnim(); }
        else if (k === 'l' || k === 'L') { e.preventDefault(); setLaser(!laserOn); }
        else if (k === 't' || k === 'T') { e.preventDefault(); toggleTimerVisibility(); }
        else if (k === 'f' || k === 'F') { e.preventDefault(); toggleFullscreen(); }
      });

      let touchStartX = null;
      window.addEventListener('touchstart', e => {
        if (e.touches.length === 1) touchStartX = e.touches[0].clientX;
      }, { passive: true });
      window.addEventListener('touchend', e => {
        if (touchStartX === null || e.changedTouches.length !== 1) return;
        const dx = e.changedTouches[0].clientX - touchStartX;
        touchStartX = null;
        if (Math.abs(dx) > 55) {
          if (dx < 0) nextSlide(); else prevSlide();
        }
      }, { passive: true });

      function setCanvasKatexOverlay(canvas, slot, className, htmlWithDelims) {
        if (!canvas || !canvas.parentElement) return;
        const parent = canvas.parentElement;
        if (getComputedStyle(parent).position === 'static') {
          parent.style.position = 'relative';
        }
        let ov = parent.querySelector('.cv-katex-ov[data-slot="' + slot + '"]');
        if (!ov) {
          ov = document.createElement('div');
          ov.dataset.slot = slot;
          parent.appendChild(ov);
        }
        ov.className = 'cv-katex-ov ' + className;
        if (ov.dataset.lastHtml === htmlWithDelims) return;
        ov.dataset.lastHtml = htmlWithDelims;
        ov.innerHTML = htmlWithDelims;
        if (typeof renderMathInElement === 'function') {
          renderMathInElement(ov, {
            delimiters: [
              { left: '$$', right: '$$', display: true },
              { left: '$', right: '$', display: false }
            ],
            throwOnError: false
          });
        }
      }

      /* ---- 10. Canvas Math Typography Helper (No Raw _ or ^) ---- */
      function fillMathText(ctx, tokens, x, y, opts) {
        const o = opts || {};
        const weight = o.weight || 800;
        const size = o.size || 17;
        const align = o.align || 'left';
        const color = o.color || PAL.navy;
        const baseFont = weight + ' ' + size + "px 'Plus Jakarta Sans', sans-serif";
        const subFont = weight + ' ' + Math.round(size * 0.72) + "px 'Plus Jakarta Sans', sans-serif";

        ctx.save();
        ctx.fillStyle = color;
        ctx.textBaseline = 'alphabetic';
        ctx.textAlign = 'left';

        let totalW = 0;
        tokens.forEach(tok => {
          ctx.font = tok[1] === 'n' ? baseFont : subFont;
          totalW += ctx.measureText(tok[0]).width;
        });

        let curX = align === 'center' ? x - totalW / 2 : align === 'right' ? x - totalW : x;
        tokens.forEach(tok => {
          const txt = tok[0], mode = tok[1];
          ctx.font = mode === 'n' ? baseFont : subFont;
          const dy = mode === '_' ? Math.round(size * 0.24) : mode === '^' ? -Math.round(size * 0.36) : 0;
          ctx.fillText(txt, curX, y + dy);
          curX += ctx.measureText(txt).width;
        });
        ctx.restore();
      }

      function arrow(x, x1, y1, x2, y2, col, lw) {
        const lineW = lw || 3;
        x.strokeStyle = col; x.fillStyle = col; x.lineWidth = lineW;
        x.beginPath(); x.moveTo(x1, y1); x.lineTo(x2, y2); x.stroke();
        const a = Math.atan2(y2 - y1, x2 - x1);
        x.beginPath();
        x.moveTo(x2, y2);
        x.lineTo(x2 - 10 * Math.cos(a - 0.4), y2 - 10 * Math.sin(a - 0.4));
        x.lineTo(x2 - 10 * Math.cos(a + 0.4), y2 - 10 * Math.sin(a + 0.4));
        x.closePath();
        x.fill();
      }

      /* ---- 11. Canvas 2D Animators Mapped to Exact Slide Index ---- */
      const ANIMATORS = {
        /* Slide 03 (idx 2): Proportional Portfolio Weights (Fixed 300px clamp bug) */
        3: function (t) {
          const c = $('#cv1'), x = c.getContext('2d'), w = c.width, h = c.height;
          x.clearRect(0, 0, w, h);
          const raw = [1 + 0.55 * Math.sin(t * 1.1), 1 + 0.55 * Math.cos(t * 1.4), 1 + 0.55 * Math.sin(t * 1.7 + 1), 1 + 0.55 * Math.cos(t * 1.0 + 2)];
          const sm = raw.reduce((a, b) => a + b, 0), ws = raw.map(v => v / sm), mus = [0.14, 0.09, 0.18, 0.11];
          let er = 0, vr = 0;
          ws.forEach((wi, i) => { er += wi * mus[i]; vr += wi * wi * (0.03 + 0.015 * i); });
          fillMathText(x, [['Live Portfolio Allocation Weights (\u03a3 w', 'n'], ['i', '_'], [' = 1.00)', 'n']], 28, 36, { size: 18, color: PAL.navy });
          ws.forEach((wi, i) => {
            const by = 62 + i * 56, barMax = 300;
            x.fillStyle = '#E2E8F0'; x.beginPath(); x.roundRect(120, by, barMax, 34, 8); x.fill();
            x.fillStyle = i % 2 ? PAL.blue : PAL.cyan; x.beginPath(); x.roundRect(120, by, Math.max(6, wi * barMax), 34, 8); x.fill();
            x.fillStyle = PAL.teks; x.font = "700 16px 'Plus Jakarta Sans', sans-serif"; x.textAlign = 'left'; x.textBaseline = 'alphabetic';
            x.fillText('Asset ' + (i + 1), 28, by + 23);
            fillMathText(x, [['w', 'n'], [String(i + 1), '_'], [' = ' + (wi * 100).toFixed(1) + '%   \u03bc', 'n'], [String(i + 1), '_'], [' = ' + (mus[i] * 100).toFixed(0) + '%', 'n']], 438, by + 23, { size: 15.5, weight: 700, color: PAL.teks });
          });
          x.fillStyle = PAL.navy; x.beginPath(); x.roundRect(28, 298, 664, 52, 12); x.fill();
          fillMathText(x, [['E[r', 'n'], ['P', '_'], ['] = ' + (er * 100).toFixed(1) + '%', 'n']], 60, 331, { size: 19, color: PAL.alir });
          fillMathText(x, [['Var(r', 'n'], ['P', '_'], [') = ' + (vr * 100).toFixed(2) + '%', 'n']], 390, 331, { size: 19, color: PAL.aks });
        },

        /* Slide 04 (idx 3): Normalized Mean-Variance Sensitivity (Sum = 100%) */
        4: function (t) {
          const c = $('#cv2'), x = c.getContext('2d'), w = c.width, h = c.height;
          x.clearRect(0, 0, w, h);
          const eps = Math.sin(t * 1.8);
          fillMathText(x, [['Small Input Error \u0394\u03bc  \u2192  Extreme Weight Swing \u0394w', 'n']], w / 2, 42, { size: 18, align: 'center', color: PAL.navy });
          fillMathText(x, [['Expected Return (\u03bc \u00b1 \u0394\u03bc)', 'n']], 150, 86, { size: 15, weight: 700, align: 'center', color: PAL.teks });
          for (let i = 0; i < 3; i++) {
            const v = 96 + (i === 0 ? eps * 8 : i === 1 ? -eps * 7 : eps * 4), bx = 55 + i * 72;
            x.fillStyle = PAL.blue; x.beginPath(); x.roundRect(bx, 240 - v, 42, v, 6); x.fill();
          }
          arrow(x, 275, 180, 335, 180, PAL.merah, 5);
          x.fillStyle = PAL.merah; x.font = "800 15px 'Plus Jakarta Sans', sans-serif"; x.textAlign = 'center'; x.fillText('MV Solver', 305, 160);
          fillMathText(x, [['Normalized Weights (\u03a3 w', 'n'], ['i', '_'], [' = 100%)', 'n']], 465, 86, { size: 15, weight: 700, align: 'center', color: PAL.teks });
          const rawW = [Math.exp(1.2 * eps), Math.exp(-1.1 * eps), Math.exp(0.2 * eps)];
          const sumW = rawW[0] + rawW[1] + rawW[2];
          const ws = rawW.map(v => v / sumW);
          ws.forEach((wi, i) => {
            const bx = 370 + i * 68, bh = wi * 185;
            x.fillStyle = wi > 0.55 ? PAL.merah : PAL.cyan;
            x.beginPath(); x.roundRect(bx, 255 - bh, 42, Math.max(14, bh), 6); x.fill();
            x.fillStyle = PAL.teks; x.font = "700 13px 'Plus Jakarta Sans', sans-serif";
            x.fillText((wi * 100).toFixed(0) + '%', bx + 21, 276);
          });
          x.fillStyle = '#FEF2F2'; x.beginPath(); x.roundRect(40, 330, 520, 170, 14); x.fill();
          x.strokeStyle = PAL.merah; x.lineWidth = 2.5; x.stroke();
          fillMathText(x, [['Ill-Conditioned \u03a3', 'n'], ['\u22121', '^'], [' Amplifies Noise', 'n']], w / 2, 378, { size: 18, align: 'center', color: '#BE123C' });
          fillMathText(x, [['\u0394\u03bc = ' + (eps * 0.5).toFixed(2) + '%   \u21d2   Max Single Weight = ' + (Math.max(...ws) * 100).toFixed(0) + '%', 'n']], w / 2, 422, { size: 16, weight: 700, align: 'center', color: '#475569' });
          fillMathText(x, [['Weights swing drastically even though \u03a3 w', 'n'], ['i', '_'], [' = 1 holds.', 'n']], w / 2, 460, { size: 15, weight: 600, align: 'center', color: '#475569' });
        },

        /* Slide 06 (idx 5): Brent Root-Finding */
        7: function (t) {
          const c = $('#cv3'), x = c.getContext('2d'), w = c.width, h = c.height;
          x.clearRect(0, 0, w, h);
          x.strokeStyle = PAL.navy; x.lineWidth = 4;
          x.beginPath(); x.moveTo(65, 65); x.lineTo(65, 440); x.lineTo(445, 440); x.stroke();
          fillMathText(x, [['Call Price C', 'n'], ['i', '_'], ['BS', '^'], ['(\u03c3', 'n'], ['i', '_'], [')', 'n']], 76, 82, { size: 17, color: PAL.navy });
          fillMathText(x, [['Volatility \u03c3', 'n'], ['i', '_'], [' \u2192', 'n']], 440, 476, { size: 16, align: 'right', color: PAL.navy });
          const f = u => 415 - Math.pow(u, 1.25) * 290;
          x.strokeStyle = PAL.cyan; x.lineWidth = 6; x.beginPath();
          for (let i = 0; i <= 40; i++) {
            const u = i / 40, px = 75 + u * 345, py = f(u);
            if (i === 0) x.moveTo(px, py); else x.lineTo(px, py);
          }
          x.stroke();
          const uT = 0.62, yT = f(uT);
          x.setLineDash([8, 8]); x.strokeStyle = PAL.merah; x.lineWidth = 3;
          x.beginPath(); x.moveTo(65, yT); x.lineTo(430, yT); x.stroke(); x.setLineDash([]);
          fillMathText(x, [['C', 'n'], ['i', '_'], ['obs', '^']], 74, yT - 12, { size: 16, color: PAL.merah });
          const cyc = (t * 0.42) % 1, uK = uT + Math.cos(cyc * 14) * 0.32 * Math.exp(-cyc * 3.2);
          const px = 75 + uK * 345, py = f(uK);
          x.setLineDash([5, 5]); x.strokeStyle = PAL.aks; x.lineWidth = 2.5;
          x.beginPath(); x.moveTo(px, py); x.lineTo(px, 440); x.stroke(); x.setLineDash([]);
          x.fillStyle = PAL.aks; x.beginPath(); x.arc(px, py, 11, 0, Math.PI * 2); x.fill();
          x.strokeStyle = PAL.navy; x.lineWidth = 3; x.stroke();
          fillMathText(x, [['Brent \u2192 \u03c3', 'n'], ['i,IV', '_']], px, 464, { size: 16, align: 'center', color: PAL.navy });
        },

        /* Slide 07 (idx 6): Matrix Sweep */
        8: function (t) {
          const c = $('#cv4'), x = c.getContext('2d'), w = c.width, h = c.height;
          x.clearRect(0, 0, w, h);
          const act = ((t * 1.4) | 0) % 16, ar = (act / 4) | 0, ac = act % 4;
          fillMathText(x, [['Element-wise: (\u03a3', 'n'], ['IV', '_'], [')', 'n'], ['ij', '_'], [' = \u03c3', 'n'], ['i,IV', '_'], [' \u00b7 \u03c1', 'n'], ['ij', '_'], [' \u00b7 \u03c3', 'n'], ['j,IV', '_']], w / 2, 46, { size: 18, align: 'center', color: PAL.teks });
          for (let r = 0; r < 4; r++) {
            for (let cl = 0; cl < 4; cl++) {
              const diag = r === cl, hi = r === ar && cl === ac, bx = 85 + cl * 94, by = 82 + r * 94;
              x.fillStyle = hi ? PAL.navy : diag ? PAL.cyan : PAL.aks;
              x.beginPath(); x.roundRect(bx, by, 82, 82, 12); x.fill();
              if (hi) { x.strokeStyle = '#FFFFFF'; x.lineWidth = 4; x.stroke(); }
              const txtCol = (hi || diag) ? '#FFFFFF' : PAL.teks;
              if (diag) {
                fillMathText(x, [['\u03c3', 'n'], [String(r + 1) + ',IV', '_'], ['2', '^']], bx + 41, by + 46, { size: 16, align: 'center', color: txtCol });
              } else {
                fillMathText(x, [['\u03c3', 'n'], [String(r + 1), '_'], ['\u03c1', 'n'], [String(r + 1) + String(cl + 1), '_'], ['\u03c3', 'n'], [String(cl + 1), '_']], bx + 41, by + 46, { size: 15.5, align: 'center', color: txtCol });
              }
            }
          }
          x.fillStyle = PAL.navy; x.beginPath(); x.roundRect(45, 472, 450, 46, 10); x.fill();
          fillMathText(x, [['Cell (' + (ar + 1) + ',' + (ac + 1) + '):  \u03c3', 'n'], [String(ar + 1) + ',IV', '_'], [' \u00d7 \u03c1', 'n'], [String(ar + 1) + String(ac + 1), '_'], [' \u00d7 \u03c3', 'n'], [String(ac + 1) + ',IV', '_']], w / 2, 501, { size: 16, weight: 700, align: 'center', color: PAL.alir });
        },

        /* Slide 08 (idx 7): Prior & Views */
        9: function (t) {
          const c = $('#cv5'), x = c.getContext('2d'), w = c.width, h = c.height;
          x.clearRect(0, 0, w, h);
          const gauss = (mu, sg, col, fill) => {
            x.strokeStyle = col; x.fillStyle = fill; x.lineWidth = 4; x.beginPath(); x.moveTo(40, 420);
            for (let i = 0; i <= 80; i++) {
              const u = -3 + i * 6 / 80, px = 40 + i * (w - 80) / 80, y = Math.exp(-0.5 * Math.pow((u - mu) / sg, 2));
              x.lineTo(px, 420 - y * 250);
            }
            x.lineTo(w - 40, 420); x.closePath(); x.fill(); x.stroke();
          };
          x.strokeStyle = PAL.navy; x.lineWidth = 3; x.beginPath(); x.moveTo(40, 420); x.lineTo(w - 40, 420); x.stroke();
          gauss(-0.6, 0.85, PAL.cyan, 'rgba(0,180,216,0.18)');
          gauss(0.9 + 0.14 * Math.sin(t * 1.6), 0.65, PAL.aks, 'rgba(255,183,3,0.22)');
          fillMathText(x, [['Prior  N(\u03c0', 'n'], ['IV', '_'], [', \u03c4\u03a3', 'n'], ['IV', '_'], [')', 'n']], 155, 118, { size: 18, align: 'center', color: PAL.blue });
          fillMathText(x, [['Views  N(Q, \u03a9)', 'n']], 360, 140, { size: 18, align: 'center', color: '#B45309' });
        },

        /* Slide 09 (idx 8): Posterior */
        10: function (t) {
          const c = $('#cv6'), x = c.getContext('2d'), w = c.width, h = c.height;
          x.clearRect(0, 0, w, h);
          const gauss = (mu, sg, col, dash) => {
            x.strokeStyle = col; x.lineWidth = 4; if (dash) x.setLineDash([7, 7]);
            x.beginPath();
            for (let i = 0; i <= 80; i++) {
              const u = -3 + i * 6 / 80, px = 35 + i * (w - 70) / 80, y = Math.exp(-0.5 * Math.pow((u - mu) / sg, 2)) / sg;
              if (i === 0) x.moveTo(px, 420 - y * 140); else x.lineTo(px, 420 - y * 140);
            }
            x.stroke(); x.setLineDash([]);
          };
          x.strokeStyle = PAL.navy; x.lineWidth = 3; x.beginPath(); x.moveTo(35, 420); x.lineTo(w - 35, 420); x.stroke();
          gauss(-0.7, 0.9, PAL.cyan, true);
          gauss(0.9, 0.75, PAL.aks, true);
          const blend = 0.5 + 0.5 * Math.sin(t * 1.3), muP = lerp(-0.7, 0.25, blend), sgP = lerp(0.9, 0.48, blend);
          gauss(muP, sgP, PAL.navy, false);
          fillMathText(x, [['Posterior N(\u03bc', 'n'], ['BSL', '_'], [', M', 'n'], ['BSL', '_'], [')', 'n']], w / 2, 70, { size: 18, align: 'center', color: PAL.navy });
          fillMathText(x, [['--- Prior \u03c0', 'n'], ['IV', '_']], 105, 466, { size: 15, weight: 700, align: 'center', color: PAL.cyan });
          fillMathText(x, [['--- Views Q', 'n']], 250, 466, { size: 15, weight: 700, align: 'center', color: '#B45309' });
          fillMathText(x, [['\u2014 Posterior \u03bc', 'n'], ['BSL', '_']], 395, 466, { size: 15, weight: 700, align: 'center', color: PAL.navy });
        },

        /* Slide 10 (idx 9): Exact Uniform Initialization + Simplex Repair + Bi-Objective Evaluation */
        12: function (t) {
          const c = $('#cv7'), x = c.getContext('2d'), w = c.width, h = c.height;
          x.clearRect(0, 0, w, h);

          // Exact 2-asset BSL parameters from Table 1 (Asset 1: AZN.L, Asset 2: NG.L, rho_12 = 0.25)
          const LB = [0.0, 0.0], UB = [1.0, 1.0];
          const muBSL = [0.0957, 0.0582];
          const sig1 = 0.2973, sig2 = 0.2082, rho12 = 0.25;
          const S11 = sig1 * sig1, S22 = sig2 * sig2, S12 = sig1 * rho12 * sig2;

          // Coordinate transform for decision box [0,1]^2
          const ox = 74, oy = 356, sz = 258;
          const toX = v => ox + v * sz;
          const toY = v => oy - v * sz;

          fillMathText(x, [['Decision Space [LB, UB] = [0,1]', 'n'], ['2', '^'], [' & Simplex W', 'n']], w / 2, 32, { size: 16.5, align: 'center', color: PAL.navy });

          // Shaded [LB, UB] box & grid
          x.fillStyle = '#FFFFFF';
          x.fillRect(ox, oy - sz, sz, sz);
          x.strokeStyle = '#E2E8F0'; x.lineWidth = 1.5;
          for (let g = 0.25; g < 1; g += 0.25) {
            x.beginPath(); x.moveTo(toX(g), oy - sz); x.lineTo(toX(g), oy); x.stroke();
            x.beginPath(); x.moveTo(ox, toY(g)); x.lineTo(ox + sz, toY(g)); x.stroke();
          }
          x.strokeStyle = PAL.navy; x.lineWidth = 2.5;
          x.strokeRect(ox, oy - sz, sz, sz);

          // Axis ticks & labels
          fillMathText(x, [['LB=(0,0)', 'n']], ox - 6, oy + 20, { size: 12.5, weight: 700, color: PAL.navy });
          fillMathText(x, [['UB=(1,1)', 'n']], ox + sz, oy - sz - 8, { size: 12.5, weight: 700, align: 'right', color: PAL.navy });
          fillMathText(x, [['x', 'n'], ['i,1', '_'], [' , w', 'n'], ['1', '_'], [' \u2192', 'n']], ox + sz, oy + 20, { size: 13.5, align: 'right', color: PAL.navy });
          fillMathText(x, [['\u2191 x', 'n'], ['i,2', '_'], [', w', 'n'], ['2', '_']], ox - 6, oy - sz - 8, { size: 13.5, color: PAL.navy });

          // Exact Simplex segment W: w_1 + w_2 = 1, 0 <= w_j <= 1
          x.strokeStyle = PAL.blue; x.lineWidth = 3.5;
          x.beginPath(); x.moveTo(toX(1), toY(0)); x.lineTo(toX(0), toY(1)); x.stroke();
          fillMathText(x, [['W: w', 'n'], ['1', '_'], [' + w', 'n'], ['2', '_'], [' = 1', 'n']], toX(0.56), toY(0.52), { size: 13.5, color: PAL.blue });

          // Sample N=8 agents via exact Eq. (13): x_i^0 = LB + u_i odot (UB - LB)
          const N = 8;
          const cyc = t * 0.45;
          const actIdx = Math.floor(cyc) % N;
          const subP = Math.min(1, (cyc % 1) * 1.45);

          let actU = [0, 0], actX = [0, 0], actW = [0.5, 0.5];
          for (let i = 0; i < N; i++) {
            const u1 = 0.12 + 0.82 * hash(i * 7.13 + 1.1);
            const u2 = 0.12 + 0.82 * hash(i * 3.71 + 2.3);
            // Exact Eq. (13)
            const x1 = LB[0] + u1 * (UB[0] - LB[0]);
            const x2 = LB[1] + u2 * (UB[1] - LB[1]);
            // Exact Eq. (23) simplex repair: w_{i,j} = max(x_{i,j},0) / sum_k max(x_{i,k},0)
            const s = Math.max(x1, 0) + Math.max(x2, 0);
            const w1 = x1 / s, w2 = x2 / s;

            if (i === actIdx) {
              actU = [u1, u2]; actX = [x1, x2]; actW = [w1, w2];
            } else {
              // Background population points x_j^0 and simplex projections w_j
              x.fillStyle = 'rgba(0,180,216,0.35)';
              x.beginPath(); x.arc(toX(x1), toY(x2), 5, 0, Math.PI * 2); x.fill();
              x.fillStyle = 'rgba(0,98,155,0.45)';
              x.beginPath(); x.arc(toX(w1), toY(w2), 4.5, 0, Math.PI * 2); x.fill();
            }
          }

          // Active agent: animate exact Hadamard construction & simplex projection
          const px = toX(actX[0]), py = toY(actX[1]);
          const wx = toX(actW[0]), wy = toY(actW[1]);
          x.setLineDash([5, 4]); x.strokeStyle = '#94A3B8'; x.lineWidth = 2;
          x.beginPath(); x.moveTo(ox, py); x.lineTo(px, py); x.lineTo(px, oy); x.stroke();
          x.setLineDash([]);

          // Radial ray from origin through x_i^0 onto simplex W
          const curWx = lerp(px, wx, subP), curWy = lerp(py, wy, subP);
          arrow(x, px, py, curWx, curWy, PAL.aks, 3);

          // Draw x_i^0 (Cyan) and repaired w_i on W (Gold)
          x.fillStyle = PAL.cyan; x.beginPath(); x.arc(px, py, 8, 0, Math.PI * 2); x.fill();
          x.strokeStyle = PAL.navy; x.lineWidth = 2.5; x.stroke();
          fillMathText(x, [['x', 'n'], [String(actIdx + 1), '_'], ['0', '^']], px + 10, py - 8, { size: 14, color: PAL.navy });

          x.fillStyle = PAL.aks; x.beginPath(); x.arc(curWx, curWy, 8.5, 0, Math.PI * 2); x.fill();
          x.strokeStyle = PAL.navy; x.lineWidth = 2.5; x.stroke();
          fillMathText(x, [['w', 'n'], [String(actIdx + 1), '_']], wx - 24, wy - 10, { size: 14, color: '#B45309' });

          // Exact Bi-Objective Evaluation Eq. (11): F_1(w) = -w^T mu_BSL, F_2(w) = w^T Sigma_IV w
          const F1 = -(actW[0] * muBSL[0] + actW[1] * muBSL[1]);
          const F2 = actW[0] * actW[0] * S11 + 2 * actW[0] * actW[1] * S12 + actW[1] * actW[1] * S22;

          // Live Equation Readout Card
          x.fillStyle = PAL.navy; x.beginPath(); x.roundRect(24, 392, w - 48, 130, 12); x.fill();
          fillMathText(x, [
            ['Agent i = ' + (actIdx + 1) + ':  u', 'n'], ['i', '_'],
            [' = (' + actU[0].toFixed(2) + ', ' + actU[1].toFixed(2) + ')  \u21d2  x', 'n'], ['i', '_'], ['0', '^'],
            [' = (' + actX[0].toFixed(2) + ', ' + actX[1].toFixed(2) + ')', 'n']
          ], 40, 424, { size: 13.8, weight: 700, color: '#FFFFFF' });
          fillMathText(x, [
            ['Simplex w', 'n'], ['i', '_'],
            [' = x', 'n'], ['i', '_'], ['0', '^'], [' / \u03a3x = (' + actW[0].toFixed(2) + ', ' + actW[1].toFixed(2) + '),   w', 'n'],
            ['1', '_'], ['+w', 'n'], ['2', '_'], [' = ' + (actW[0] + actW[1]).toFixed(2), 'n']
          ], 40, 456, { size: 13.8, weight: 700, color: PAL.alir });
          fillMathText(x, [
            ['F', 'n'], ['1', '_'], ['(w', 'n'], ['i', '_'], [') = \u2212w', 'n'], ['i', '_'], ['T', '^'], ['\u03bc', 'n'], ['BSL', '_'],
            [' = ' + F1.toFixed(4), 'n']
          ], 40, 490, { size: 14, weight: 800, color: PAL.aks });
          fillMathText(x, [
            ['F', 'n'], ['2', '_'], ['(w', 'n'], ['i', '_'], [') = w', 'n'], ['i', '_'], ['T', '^'], ['\u03a3', 'n'], ['IV', '_'], ['w', 'n'], ['i', '_'],
            [' = ' + F2.toFixed(4), 'n']
          ], 40, 512, { size: 14, weight: 800, color: '#FDE68A' });
        },

        /* Slide 11 (idx 10): Real Non-Dominated Sorting + Exact Crowding Distance Eq. (15)-(16) */
        13: function (t) {
          const c = $('#cv8'), x = c.getContext('2d'), w = c.width, h = c.height;
          x.clearRect(0, 0, w, h);

          // Real candidate objective vectors [F1 = -Return, F2 = Variance] (Minimization of both F1 & F2)
          const popF = [
            [-0.114, 0.148], // idx 0 (F1 extreme)
            [-0.103, 0.104], // idx 1 (F1)
            [-0.082, 0.056], // idx 2 (F1 - isolated sparse interior -> max finite CD!)
            [-0.059, 0.032], // idx 3 (F1)
            [-0.048, 0.024], // idx 4 (F1 extreme)
            [-0.098, 0.132], // idx 5 (F2)
            [-0.084, 0.096], // idx 6 (F2)
            [-0.068, 0.068], // idx 7 (F2)
            [-0.044, 0.046], // idx 8 (F2)
            [-0.076, 0.128], // idx 9 (F3)
            [-0.054, 0.098]  // idx 10 (F3)
          ];

          // 1. Exact Pareto dominance test Eq. (14): p dominates q iff F_m(p) <= F_m(q) forall m & exists m: F_m(p) < F_m(q)
          const dominates = (a, b) => (a[0] <= b[0] && a[1] <= b[1]) && (a[0] < b[0] || a[1] < b[1]);

          // Fast non-dominated sorting into fronts F_1^t, F_2^t, F_3^t...
          let rem = popF.map((_, idx) => idx);
          const fronts = [];
          while (rem.length > 0) {
            const front = rem.filter(i => !rem.some(j => j !== i && dominates(popF[j], popF[i])));
            fronts.push(front);
            rem = rem.filter(i => !front.includes(i));
          }

          // 2. Exact Crowding Distance Eq. (15) on F_1^t
          const F1Idx = fronts[0].slice().sort((a, b) => popF[a][0] - popF[b][0]);
          const K = F1Idx.length;
          const cd = new Array(K).fill(0);
          const dF1Norm = new Array(K).fill(0);
          const dF2Norm = new Array(K).fill(0);
          cd[0] = Infinity; cd[K - 1] = Infinity;

          const f1Min = popF[F1Idx[0]][0], f1Max = popF[F1Idx[K - 1]][0];
          const f2Vals = F1Idx.map(idx => popF[idx][1]);
          const f2Min = Math.min(...f2Vals), f2Max = Math.max(...f2Vals);

          for (let j = 1; j < K - 1; j++) {
            // Sorted by m=1 (ascending F1)
            dF1Norm[j] = (popF[F1Idx[j + 1]][0] - popF[F1Idx[j - 1]][0]) / (f1Max - f1Min);
            // Along m=2 on a 2D Pareto front, ascending F1 corresponds to descending F2, so neighbors in F2 are j-1 and j+1
            dF2Norm[j] = Math.abs(popF[F1Idx[j - 1]][1] - popF[F1Idx[j + 1]][1]) / (f2Max - f2Min);
            cd[j] = dF1Norm[j] + dF2Norm[j];
          }

          // Find sparsest interior leader & boundary anchors
          let bestIntJ = 1;
          for (let j = 2; j < K - 1; j++) {
            if (cd[j] > cd[bestIntJ]) bestIntJ = j;
          }

          // Plot coordinate mapping: F1 in [-0.122, -0.036], F2 in [0.010, 0.165]
          const pxL = 76, pxR = 562, pyT = 52, pyB = 398;
          const mapX = f1 => pxL + ((f1 - (-0.122)) / (-0.036 - (-0.122))) * (pxR - pxL);
          const mapY = f2 => pyB - ((f2 - 0.010) / (0.165 - 0.010)) * (pyB - pyT);

          // Axes
          x.strokeStyle = PAL.navy; x.lineWidth = 3.5;
          x.beginPath(); x.moveTo(pxL, pyT); x.lineTo(pxL, pyB); x.lineTo(pxR, pyB); x.stroke();
          fillMathText(x, [['F', 'n'], ['2', '_'], ['(w) = Variance (min \u2193)', 'n']], pxL + 10, pyT + 14, { size: 14.5, color: PAL.navy });
          fillMathText(x, [['F', 'n'], ['1', '_'], ['(w) = \u2212Return (min \u2190)', 'n']], pxR, pyB + 26, { size: 14.5, align: 'right', color: PAL.navy });

          // Cycle inspection across interior points j = 1..K-2 (pausing longest on bestIntJ)
          const seq = [1, 2, 2, 3];
          const inspJ = seq[Math.floor(t * 0.28) % seq.length];
          const pPrev = popF[F1Idx[inspJ - 1]], pCur = popF[F1Idx[inspJ]], pNext = popF[F1Idx[inspJ + 1]];

          // Shaded dominance cone of pCur showing why it dominates F_2^t / F_3^t points in {F >= F(pCur)}
          const cxCur = mapX(pCur[0]), cyCur = mapY(pCur[1]);
          x.fillStyle = 'rgba(148, 163, 184, 0.11)';
          x.fillRect(cxCur, pyT, pxR - cxCur, cyCur - pyT);

          // Exact Eq. (15) Crowding Cuboid between neighbors x_{i-1} and x_{i+1}
          const rx1 = mapX(pPrev[0]), rx2 = mapX(pNext[0]);
          const ry1 = mapY(pPrev[1]), ry2 = mapY(pNext[1]);
          const isBest = inspJ === bestIntJ;
          x.fillStyle = isBest ? 'rgba(255, 183, 3, 0.18)' : 'rgba(0, 180, 216, 0.14)';
          x.fillRect(rx1, ry1, rx2 - rx1, ry2 - ry1);
          x.strokeStyle = isBest ? PAL.aks : PAL.cyan;
          x.lineWidth = 3; x.setLineDash([7, 5]);
          x.strokeRect(rx1, ry1, rx2 - rx1, ry2 - ry1);
          x.setLineDash([]);

          // Dimension callouts Delta F_1 and Delta F_2
          fillMathText(x, [['\u0394F', 'n'], ['1', '_'], ['/(F', 'n'], ['1', '_'], ['max', '^'], ['\u2212F', 'n'], ['1', '_'], ['min', '^'], [')=' + dF1Norm[inspJ].toFixed(2), 'n']], (rx1 + rx2) / 2, ry2 + 18, { size: 12, align: 'center', color: '#B45309' });
          fillMathText(x, [['\u0394F', 'n'], ['2', '_'], [' norm=' + dF2Norm[inspJ].toFixed(2), 'n']], rx2 + 6, (ry1 + ry2) / 2, { size: 12, color: '#B45309' });

          // Draw Front curves F_3^t, F_2^t, F_1^t
          const fCols = [PAL.cyan, '#64748B', '#CBD5E1'];
          fronts.forEach((fr, fIdx) => {
            const ord = fr.slice().sort((a, b) => popF[a][0] - popF[b][0]);
            x.strokeStyle = fCols[fIdx] || '#CBD5E1';
            x.lineWidth = fIdx === 0 ? 3.2 : 2;
            if (fIdx > 0) x.setLineDash([5, 5]);
            x.beginPath();
            ord.forEach((idx, k) => {
              const px = mapX(popF[idx][0]), py = mapY(popF[idx][1]);
              if (k === 0) x.moveTo(px, py); else x.lineTo(px, py);
            });
            x.stroke(); x.setLineDash([]);

            // Label front rank
            const lastIdx = ord[ord.length - 1];
            fillMathText(x, [['F', 'n'], [String(fIdx + 1), '_'], ['t', '^']], mapX(popF[lastIdx][0]) + 10, mapY(popF[lastIdx][1]) + 4, { size: 14, color: fIdx === 0 ? PAL.blue : '#64748B' });

            // Points on dominated fronts
            if (fIdx > 0) {
              ord.forEach(idx => {
                x.fillStyle = fIdx === 1 ? '#94A3B8' : '#CBD5E1';
                x.beginPath(); x.arc(mapX(popF[idx][0]), mapY(popF[idx][1]), 6.5, 0, Math.PI * 2); x.fill();
              });
            }
          });

          // Draw F_1^t nodes with exact computed CD labels
          F1Idx.forEach((idx, j) => {
            const px = mapX(popF[idx][0]), py = mapY(popF[idx][1]);
            const isBound = j === 0 || j === K - 1;
            const isPrey = j === bestIntJ;
            const isInsp = j === inspJ;
            x.fillStyle = isPrey ? PAL.aks : isBound ? PAL.blue : PAL.cyan;
            x.beginPath(); x.arc(px, py, isPrey ? 11.5 : isInsp ? 9.5 : 8, 0, Math.PI * 2); x.fill();
            x.strokeStyle = PAL.navy; x.lineWidth = isInsp ? 3.5 : 2.5; x.stroke();

            const cdStr = isBound ? 'CD=\u221e' : 'CD=' + cd[j].toFixed(2);
            fillMathText(x, [[cdStr, 'n']], px - 8, py - 14, {
              size: 12.5,
              weight: 800,
              align: 'center',
              color: isPrey ? '#B45309' : isBound ? PAL.blue : PAL.navy
            });
          });

          // Bottom Live Formula Verification Box (Rendered via real KaTeX overlay)
          x.fillStyle = PAL.navy; x.beginPath(); x.roundRect(24, 434, w - 48, 88, 12); x.fill();
          setCanvasKatexOverlay(
            c,
            'cv8-bot',
            'is-bot-box',
            '<div>Inspecting $\\mathbf{x}_{(' + (inspJ + 1) + ')} \\in \\mathcal{F}_1^t:\\; \\mathrm{CD} = ' +
              dF1Norm[inspJ].toFixed(2) + ' + ' + dF2Norm[inspJ].toFixed(2) + ' = ' + cd[inspJ].toFixed(2) + '</div>' +
            '<div class="cv-katex-sub">Boundary anchors: $\\mathrm{CD} = \\infty$ &nbsp;|&nbsp; Sparsest interior: $\\mathrm{CD} = ' +
              cd[bestIntJ].toFixed(2) + ' \\Rightarrow \\mathbf{x}_{\\mathrm{prey}}^t$</div>'
          );
        },

        /* Slide 12 (idx 11): Exact Eq. (17) Individual Hunting & Eq. (18) Cooperative Hunting */
        14: function (t) {
          const cyc = t * 0.42;
          const trial = Math.floor(cyc);
          const p = Math.min(1, (cyc % 1) * 1.45);
          const clamp01 = v => Math.max(0, Math.min(1, v));

          const drawDomain = (x) => {
            const ox = 42, oy = 188, sz = 148;
            x.fillStyle = '#FFFFFF'; x.fillRect(ox, oy - sz, sz, sz);
            x.strokeStyle = '#E2E8F0'; x.lineWidth = 1.2;
            x.beginPath();
            x.moveTo(ox + sz * 0.5, oy - sz); x.lineTo(ox + sz * 0.5, oy);
            x.moveTo(ox, oy - sz * 0.5); x.lineTo(ox + sz, oy - sz * 0.5);
            x.stroke();
            x.strokeStyle = PAL.navy; x.lineWidth = 2;
            x.strokeRect(ox, oy - sz, sz, sz);
            fillMathText(x, [['0', 'n']], ox - 11, oy + 4, { size: 11.5, weight: 700, color: '#64748B' });
            fillMathText(x, [['1', 'n']], ox + sz - 2, oy + 14, { size: 11.5, weight: 700, color: '#64748B' });
            fillMathText(x, [['1', 'n']], ox - 11, oy - sz + 8, { size: 11.5, weight: 700, color: '#64748B' });
            return { ox, oy, sz, tx: v => ox + v * sz, ty: v => oy - v * sz };
          };

          /* --- Operator 1: Individual Hunting Eq. (17) ---
             x_tilde = x_i^t + u_i odot (x_prey^t - kappa_1 * x_i^t), kappa_1 in {1, 2}, u_i in [0,1]^2 */
          {
            const c = $('#cv9a'), x = c.getContext('2d'); x.clearRect(0, 0, 560, 220);
            const g = drawDomain(x);
            const xi = [0.24, 0.28], xp = [0.84, 0.80];
            const kappa1 = (trial % 2) + 1; // alternates 1 and 2
            const u = [0.25 + 0.65 * hash(trial * 3.17 + 0.4), 0.25 + 0.65 * hash(trial * 5.83 + 1.7)];

            // Exact Eq. (17) calculation
            const v = [xp[0] - kappa1 * xi[0], xp[1] - kappa1 * xi[1]];
            const xTilde = [xi[0] + u[0] * v[0], xi[1] + u[1] * v[1]];
            const cur = [lerp(xi[0], xTilde[0], p), lerp(xi[1], xTilde[1], p)];

            // Draw exact Hadamard reachable rectangle [x_i^t, x_i^t + v] for u in [0,1]^2
            const rx = Math.min(g.tx(xi[0]), g.tx(xi[0] + v[0]));
            const ry = Math.min(g.ty(xi[1]), g.ty(xi[1] + v[1]));
            const rw = Math.abs(g.tx(xi[0] + v[0]) - g.tx(xi[0]));
            const rh = Math.abs(g.ty(xi[1] + v[1]) - g.ty(xi[1]));
            x.fillStyle = 'rgba(0, 180, 216, 0.12)'; x.fillRect(rx, ry, rw, rh);
            x.setLineDash([5, 4]); x.strokeStyle = PAL.cyan; x.lineWidth = 1.8; x.strokeRect(rx, ry, rw, rh);

            // Orthogonal Hadamard components u_1*v_1 and u_2*v_2
            x.strokeStyle = '#94A3B8';
            x.beginPath(); x.moveTo(g.tx(xi[0]), g.ty(xi[1])); x.lineTo(g.tx(cur[0]), g.ty(xi[1])); x.lineTo(g.tx(cur[0]), g.ty(cur[1])); x.stroke();
            x.setLineDash([]);

            arrow(x, g.tx(xi[0]), g.ty(xi[1]), g.tx(cur[0]), g.ty(cur[1]), PAL.cyan, 3.2);

            // Nodes: x_prey^t (Gold), x_i^t (Navy), x_tilde_i^{t+1} (Blue)
            x.fillStyle = PAL.aks; x.beginPath(); x.arc(g.tx(xp[0]), g.ty(xp[1]), 8.5, 0, Math.PI * 2); x.fill();
            x.strokeStyle = PAL.navy; x.lineWidth = 2.2; x.stroke();
            x.fillStyle = PAL.navy; x.beginPath(); x.arc(g.tx(xi[0]), g.ty(xi[1]), 6.5, 0, Math.PI * 2); x.fill();
            x.fillStyle = PAL.blue; x.beginPath(); x.arc(g.tx(cur[0]), g.ty(cur[1]), 7.5, 0, Math.PI * 2); x.fill();

            fillMathText(x, [['x', 'n'], ['i', '_'], ['t', '^']], g.tx(xi[0]) - 22, g.ty(xi[1]) + 15, { size: 13, color: PAL.navy });
            fillMathText(x, [['x', 'n'], ['prey', '_'], ['t', '^']], g.tx(xp[0]) - 10, g.ty(xp[1]) - 12, { size: 13, color: '#B45309' });
            fillMathText(x, [['x\u0303', 'n'], ['i', '_'], ['t+1', '^']], g.tx(cur[0]) + 9, g.ty(cur[1]) + 4, { size: 13, color: PAL.blue });

            // Live Formula Readout Panel
            x.fillStyle = '#FFFFFF'; x.beginPath(); x.roundRect(246, 18, 300, 184, 10); x.fill();
            x.strokeStyle = '#CBD5E1'; x.lineWidth = 1.8; x.stroke();
            fillMathText(x, [['Exact Eq. (17) Trial (\u03ba', 'n'], ['1', '_'], [' = ' + kappa1 + ')', 'n']], 260, 44, { size: 13.5, color: PAL.navy });
            fillMathText(x, [['x', 'n'], ['i', '_'], ['t', '^'], ['=(' + xi[0].toFixed(2) + ',' + xi[1].toFixed(2) + '),  x', 'n'], ['prey', '_'], ['t', '^'], ['=(' + xp[0].toFixed(2) + ',' + xp[1].toFixed(2) + ')', 'n']], 260, 74, { size: 12.2, weight: 700, color: '#475569' });
            fillMathText(x, [['x', 'n'], ['prey', '_'], ['t', '^'], ['\u2212\u03ba', 'n'], ['1', '_'], ['x', 'n'], ['i', '_'], ['t', '^'], [' = (' + v[0].toFixed(2) + ', ' + v[1].toFixed(2) + ')', 'n']], 260, 104, { size: 12.5, weight: 700, color: PAL.blue });
            fillMathText(x, [['u', 'n'], ['i', '_'], [' = (' + u[0].toFixed(2) + ', ' + u[1].toFixed(2) + ')  (Hadamard \u2299)', 'n']], 260, 134, { size: 12.5, weight: 700, color: '#0F766E' });
            fillMathText(x, [['x\u0303', 'n'], ['i', '_'], ['t+1', '^'], [' = (' + xTilde[0].toFixed(2) + ', ' + xTilde[1].toFixed(2) + ')', 'n']], 260, 166, { size: 13.5, weight: 800, color: PAL.navy });
            fillMathText(x, kappa1 === 1
              ? [['Reachable box: [x', 'n'], ['i', '_'], ['t', '^'], [', x', 'n'], ['prey', '_'], ['t', '^'], [']', 'n']]
              : [['\u03ba', 'n'], ['1', '_'], [' = 2 shifts target by \u2212x', 'n'], ['i', '_'], ['t', '^'], [' (overshoot)', 'n']],
              260, 190, { size: 11.5, weight: 700, color: '#B45309' });
          }

          /* --- Operator 2: Cooperative Hunting Eq. (18) ---
             x_bar^t = (1/N) sum x_j^t;  x_tilde = x_bar^t + u_i odot (x_prey^t - kappa_2 * x_bar^t) */
          {
            const c = $('#cv9b'), x = c.getContext('2d'); x.clearRect(0, 0, 560, 220);
            const g = drawDomain(x);
            // 5 actual population agents (index 0 is lagging agent x_i^t)
            const swarm = [[0.10, 0.14], [0.28, 0.42], [0.38, 0.24], [0.44, 0.48], [0.30, 0.32]];
            // Exact arithmetic centroid x_bar^t = (1/5) sum_{j=1}^5 x_j^t = (0.30, 0.32)
            const xBar = [
              swarm.reduce((s, a) => s + a[0], 0) / swarm.length,
              swarm.reduce((s, a) => s + a[1], 0) / swarm.length
            ];
            const xp = [0.85, 0.82];
            const kappa2 = ((trial + 1) % 2) + 1;
            const u = [0.28 + 0.64 * hash(trial * 4.31 + 2.1), 0.28 + 0.64 * hash(trial * 6.19 + 0.9)];

            // Exact Eq. (18) calculation
            const v = [xp[0] - kappa2 * xBar[0], xp[1] - kappa2 * xBar[1]];
            const xTilde = [xBar[0] + u[0] * v[0], xBar[1] + u[1] * v[1]];
            const cur = [lerp(xBar[0], xTilde[0], p), lerp(xBar[1], xTilde[1], p)];

            // Hadamard reachable box anchored at centroid x_bar^t
            const rx = Math.min(g.tx(xBar[0]), g.tx(xBar[0] + v[0]));
            const ry = Math.min(g.ty(xBar[1]), g.ty(xBar[1] + v[1]));
            const rw = Math.abs(g.tx(xBar[0] + v[0]) - g.tx(xBar[0]));
            const rh = Math.abs(g.ty(xBar[1] + v[1]) - g.ty(xBar[1]));
            x.fillStyle = 'rgba(0, 98, 155, 0.11)'; x.fillRect(rx, ry, rw, rh);
            x.setLineDash([5, 4]); x.strokeStyle = PAL.blue; x.lineWidth = 1.6; x.strokeRect(rx, ry, rw, rh);
            x.setLineDash([]);

            // Draw all 5 swarm members & spokes to exact centroid x_bar^t
            swarm.forEach((ag, idx) => {
              x.strokeStyle = idx === 0 ? PAL.merah : '#CBD5E1';
              x.lineWidth = idx === 0 ? 1.8 : 1.3;
              if (idx === 0) x.setLineDash([3, 3]);
              x.beginPath(); x.moveTo(g.tx(ag[0]), g.ty(ag[1])); x.lineTo(g.tx(xBar[0]), g.ty(xBar[1])); x.stroke();
              x.setLineDash([]);
              x.fillStyle = idx === 0 ? PAL.merah : '#94A3B8';
              x.beginPath(); x.arc(g.tx(ag[0]), g.ty(ag[1]), idx === 0 ? 6 : 5, 0, Math.PI * 2); x.fill();
            });

            // Displacement arrow anchored at centroid x_bar^t -> x_tilde_i^{t+1}
            arrow(x, g.tx(xBar[0]), g.ty(xBar[1]), g.tx(cur[0]), g.ty(cur[1]), PAL.blue, 3.2);

            x.fillStyle = PAL.aks; x.beginPath(); x.arc(g.tx(xp[0]), g.ty(xp[1]), 8.5, 0, Math.PI * 2); x.fill();
            x.strokeStyle = PAL.navy; x.lineWidth = 2.2; x.stroke();
            x.fillStyle = PAL.cyan; x.beginPath(); x.arc(g.tx(xBar[0]), g.ty(xBar[1]), 7.5, 0, Math.PI * 2); x.fill();
            x.strokeStyle = PAL.navy; x.lineWidth = 2; x.stroke();
            x.fillStyle = PAL.navy; x.beginPath(); x.arc(g.tx(cur[0]), g.ty(cur[1]), 7.5, 0, Math.PI * 2); x.fill();

            fillMathText(x, [['x', 'n'], ['i', '_'], ['t', '^']], g.tx(swarm[0][0]) - 6, g.ty(swarm[0][1]) + 16, { size: 12, color: PAL.merah });
            fillMathText(x, [['x\u0304', 'n'], ['t', '^']], g.tx(xBar[0]) - 18, g.ty(xBar[1]) - 9, { size: 13.5, color: PAL.navy });
            fillMathText(x, [['x', 'n'], ['prey', '_'], ['t', '^']], g.tx(xp[0]) - 12, g.ty(xp[1]) - 11, { size: 13, color: '#B45309' });

            // Live Formula Readout Panel
            x.fillStyle = '#FFFFFF'; x.beginPath(); x.roundRect(246, 18, 300, 184, 10); x.fill();
            x.strokeStyle = '#CBD5E1'; x.lineWidth = 1.8; x.stroke();
            fillMathText(x, [['Exact Eq. (18) Trial (\u03ba', 'n'], ['2', '_'], [' = ' + kappa2 + ')', 'n']], 260, 44, { size: 13.5, color: PAL.navy });
            fillMathText(x, [['Centroid x\u0304', 'n'], ['t', '^'], [' = (1/5)\u03a3x', 'n'], ['j', '_'], ['t', '^'], [' = (' + xBar[0].toFixed(2) + ', ' + xBar[1].toFixed(2) + ')', 'n']], 260, 74, { size: 12.2, weight: 700, color: '#475569' });
            fillMathText(x, [['x', 'n'], ['prey', '_'], ['t', '^'], ['\u2212\u03ba', 'n'], ['2', '_'], ['x\u0304', 'n'], ['t', '^'], [' = (' + v[0].toFixed(2) + ', ' + v[1].toFixed(2) + ')', 'n']], 260, 104, { size: 12.5, weight: 700, color: PAL.blue });
            fillMathText(x, [['u', 'n'], ['i', '_'], [' = (' + u[0].toFixed(2) + ', ' + u[1].toFixed(2) + ')  (Hadamard \u2299)', 'n']], 260, 134, { size: 12.5, weight: 700, color: '#0F766E' });
            fillMathText(x, [['x\u0303', 'n'], ['i', '_'], ['t+1', '^'], [' = x\u0304', 'n'], ['t', '^'], [' + u', 'n'], ['i', '_'], ['\u2299v = (' + xTilde[0].toFixed(2) + ', ' + xTilde[1].toFixed(2) + ')', 'n']], 260, 166, { size: 13, weight: 800, color: PAL.navy });
            fillMathText(x, [['Lagging x', 'n'], ['i', '_'], ['t', '^'], ['=(0.10,0.14) jumps from x\u0304', 'n'], ['t', '^']], 260, 190, { size: 11.5, weight: 700, color: PAL.merah });
          }
        },

        /* Slide 13 (idx 12): Exact Eq. (19) Competition & Eq. (20) Relocation Jump + Box Clamping */
        15: function (t) {
          const cyc = t * 0.42;
          const trial = Math.floor(cyc);
          const p = Math.min(1, (cyc % 1) * 1.45);
          const clamp01 = v => Math.max(0, Math.min(1, v));

          const drawDomain = (x) => {
            const ox = 42, oy = 188, sz = 148;
            x.fillStyle = '#FFFFFF'; x.fillRect(ox, oy - sz, sz, sz);
            x.strokeStyle = '#E2E8F0'; x.lineWidth = 1.2;
            x.beginPath();
            x.moveTo(ox + sz * 0.5, oy - sz); x.lineTo(ox + sz * 0.5, oy);
            x.moveTo(ox, oy - sz * 0.5); x.lineTo(ox + sz, oy - sz * 0.5);
            x.stroke();
            x.strokeStyle = PAL.navy; x.lineWidth = 2;
            x.strokeRect(ox, oy - sz, sz, sz);
            fillMathText(x, [['LB', 'n']], ox - 18, oy + 4, { size: 11, weight: 800, color: '#64748B' });
            fillMathText(x, [['UB', 'n']], ox + sz + 3, oy - sz + 8, { size: 11, weight: 800, color: '#64748B' });
            return { ox, oy, sz, tx: v => ox + v * sz, ty: v => oy - v * sz };
          };

          /* --- Operator 3: Competition Eq. (19) ---
             x_tilde = x_i^t + kappa_3 * u_i odot (x_i^t - x_{N_pop}^t), kappa_3 in {1, 2} */
          {
            const c = $('#cv9c'), x = c.getContext('2d'); x.clearRect(0, 0, 560, 220);
            const g = drawDomain(x);
            const xN = [0.16, 0.20]; // Trailing individual x_{N_pop}^t
            const xi = [0.44, 0.46]; // Current agent x_i^t
            const d = [xi[0] - xN[0], xi[1] - xN[1]]; // Exact difference (0.28, 0.26)
            const kappa3 = (trial % 2) + 1;
            const u = [0.30 + 0.65 * hash(trial * 5.11 + 0.7), 0.30 + 0.65 * hash(trial * 2.93 + 1.4)];

            // Exact Eq. (19) calculation + post-update box clamp [0, 1]
            const step = [kappa3 * u[0] * d[0], kappa3 * u[1] * d[1]];
            const rawTilde = [xi[0] + step[0], xi[1] + step[1]];
            const clamped = [clamp01(rawTilde[0]), clamp01(rawTilde[1])];
            const cur = [lerp(xi[0], clamped[0], p), lerp(xi[1], clamped[1], p)];

            // Repulsion difference vector x_{N_pop}^t -> x_i^t
            x.setLineDash([4, 4]); x.strokeStyle = PAL.merah; x.lineWidth = 2;
            x.beginPath(); x.moveTo(g.tx(xN[0]), g.ty(xN[1])); x.lineTo(g.tx(xi[0]), g.ty(xi[1])); x.stroke();

            // Exact Hadamard repulsion box [x_i^t, min(UB, x_i^t + kappa_3 * d)]
            const boxMax = [clamp01(xi[0] + kappa3 * d[0]), clamp01(xi[1] + kappa3 * d[1])];
            const rx = g.tx(xi[0]), ry = g.ty(boxMax[1]);
            const rw = g.tx(boxMax[0]) - g.tx(xi[0]), rh = g.ty(xi[1]) - g.ty(boxMax[1]);
            x.fillStyle = 'rgba(255, 183, 3, 0.16)'; x.fillRect(rx, ry, rw, rh);
            x.strokeStyle = PAL.aks; x.lineWidth = 1.8; x.strokeRect(rx, ry, rw, rh);
            x.setLineDash([]);

            arrow(x, g.tx(xi[0]), g.ty(xi[1]), g.tx(cur[0]), g.ty(cur[1]), '#D97706', 3.2);

            x.fillStyle = PAL.merah; x.beginPath(); x.arc(g.tx(xN[0]), g.ty(xN[1]), 7.5, 0, Math.PI * 2); x.fill();
            x.fillStyle = PAL.navy; x.beginPath(); x.arc(g.tx(xi[0]), g.ty(xi[1]), 6.5, 0, Math.PI * 2); x.fill();
            x.fillStyle = '#B45309'; x.beginPath(); x.arc(g.tx(cur[0]), g.ty(cur[1]), 7.5, 0, Math.PI * 2); x.fill();

            fillMathText(x, [['x', 'n'], ['Npop', '_'], ['t', '^']], g.tx(xN[0]) - 6, g.ty(xN[1]) + 17, { size: 12, color: PAL.merah });
            fillMathText(x, [['x', 'n'], ['i', '_'], ['t', '^']], g.tx(xi[0]) - 18, g.ty(xi[1]) - 8, { size: 13, color: PAL.navy });
            fillMathText(x, [['x\u0303', 'n'], ['i', '_'], ['t+1', '^']], g.tx(cur[0]) + 8, g.ty(cur[1]) + 4, { size: 12.5, color: '#B45309' });

            // Live Formula Readout Panel
            x.fillStyle = '#FFFFFF'; x.beginPath(); x.roundRect(246, 18, 300, 184, 10); x.fill();
            x.strokeStyle = '#CBD5E1'; x.lineWidth = 1.8; x.stroke();
            fillMathText(x, [['Exact Eq. (19) Trial (\u03ba', 'n'], ['3', '_'], [' = ' + kappa3 + ')', 'n']], 260, 44, { size: 13.5, color: PAL.navy });
            fillMathText(x, [['x', 'n'], ['i', '_'], ['t', '^'], ['\u2212x', 'n'], ['Npop', '_'], ['t', '^'], [' = (' + d[0].toFixed(2) + ', ' + d[1].toFixed(2) + ')', 'n']], 260, 74, { size: 12.5, weight: 700, color: PAL.merah });
            fillMathText(x, [['u', 'n'], ['i', '_'], [' = (' + u[0].toFixed(2) + ', ' + u[1].toFixed(2) + ')  (Hadamard \u2299)', 'n']], 260, 104, { size: 12.5, weight: 700, color: '#0F766E' });
            fillMathText(x, [['\u03ba', 'n'], ['3', '_'], ['u', 'n'], ['i', '_'], ['\u2299(x', 'n'], ['i', '_'], ['t', '^'], ['\u2212x', 'n'], ['Npop', '_'], ['t', '^'], [') = (+' + step[0].toFixed(2) + ', +' + step[1].toFixed(2) + ')', 'n']], 260, 134, { size: 12.2, weight: 700, color: '#B45309' });
            fillMathText(x, [['x\u0303', 'n'], ['i', '_'], ['t+1', '^'], [' = (' + clamped[0].toFixed(2) + ', ' + clamped[1].toFixed(2) + ')', 'n']], 260, 166, { size: 13.5, weight: 800, color: PAL.navy });
            const wasClamped = rawTilde[0] > 1 || rawTilde[1] > 1;
            fillMathText(x, [[wasClamped ? 'Clamped to UB=1.00 from (' + rawTilde[0].toFixed(2) + ',' + rawTilde[1].toFixed(2) + ')' : 'Off-axis repulsion inside [LB, UB]', 'n']], 260, 190, { size: 11.5, weight: 700, color: '#475569' });
          }

          /* --- Operator 4: Relocation Jump Eq. (20) ---
             x_tilde = x_i^t + s * (LB + zeta_i odot (UB - LB)), s ~ U(0,1), zeta_i ~ U([0,1]^D) */
          {
            const c = $('#cv9d'), x = c.getContext('2d'); x.clearRect(0, 0, 560, 220);
            const g = drawDomain(x);
            const LB = [0.0, 0.0], UB = [1.0, 1.0];
            const xi = [0.22, 0.26];
            const s = 0.35 + 0.58 * hash(trial * 4.77 + 0.3);
            const zeta = [0.25 + 0.72 * hash(trial * 7.31 + 1.9), 0.25 + 0.72 * hash(trial * 3.59 + 2.6)];

            // Exact Eq. (20): r_i = LB + zeta_i odot (UB - LB), jump = s * r_i, x_tilde = x_i^t + s * r_i
            const rVec = [LB[0] + zeta[0] * (UB[0] - LB[0]), LB[1] + zeta[1] * (UB[1] - LB[1])];
            const jump = [s * rVec[0], s * rVec[1]];
            const rawTilde = [xi[0] + jump[0], xi[1] + jump[1]];
            const clamped = [clamp01(rawTilde[0]), clamp01(rawTilde[1])];
            const curRaw = [lerp(xi[0], rawTilde[0], p), lerp(xi[1], rawTilde[1], p)];
            const curClamp = [lerp(xi[0], clamped[0], p), lerp(xi[1], clamped[1], p)];

            // 1. Show sampled domain point r_i = LB + zeta_i odot (UB - LB) from origin LB
            x.setLineDash([3, 3]); x.strokeStyle = '#94A3B8'; x.lineWidth = 1.6;
            x.beginPath(); x.moveTo(g.tx(0), g.ty(0)); x.lineTo(g.tx(rVec[0]), g.ty(rVec[1])); x.stroke();
            x.fillStyle = '#94A3B8'; x.beginPath(); x.arc(g.tx(rVec[0]), g.ty(rVec[1]), 4.5, 0, Math.PI * 2); x.fill();
            fillMathText(x, [['\u03b6', 'n'], ['i', '_']], g.tx(rVec[0]) + 6, g.ty(rVec[1]) + 3, { size: 12, color: '#64748B' });

            // 2. Show translated jump vector x_i^t -> x_i^t + s*r_i (and box clamp if > UB)
            const exceed = rawTilde[0] > 1.001 || rawTilde[1] > 1.001;
            if (exceed && p > 0.7) {
              x.strokeStyle = PAL.merah; x.lineWidth = 1.6;
              x.beginPath(); x.moveTo(g.tx(xi[0]), g.ty(xi[1])); x.lineTo(g.tx(curRaw[0]), g.ty(curRaw[1])); x.stroke();
              x.beginPath(); x.arc(g.tx(curRaw[0]), g.ty(curRaw[1]), 5.5, 0, Math.PI * 2); x.stroke();
            }
            x.setLineDash([]);

            arrow(x, g.tx(xi[0]), g.ty(xi[1]), g.tx(curClamp[0]), g.ty(curClamp[1]), PAL.cyan, 3.2);
            x.fillStyle = PAL.navy; x.beginPath(); x.arc(g.tx(xi[0]), g.ty(xi[1]), 6.5, 0, Math.PI * 2); x.fill();
            x.fillStyle = PAL.cyan; x.beginPath(); x.arc(g.tx(curClamp[0]), g.ty(curClamp[1]), 7.5, 0, Math.PI * 2); x.fill();
            x.strokeStyle = PAL.navy; x.lineWidth = 2; x.stroke();

            fillMathText(x, [['x', 'n'], ['i', '_'], ['t', '^']], g.tx(xi[0]) - 20, g.ty(xi[1]) + 14, { size: 13, color: PAL.navy });
            fillMathText(x, [['x\u0303', 'n'], ['i', '_'], ['t+1', '^']], g.tx(curClamp[0]) + 8, g.ty(curClamp[1]) + 14, { size: 12.5, color: PAL.blue });

            // Live Formula Readout Panel
            x.fillStyle = '#FFFFFF'; x.beginPath(); x.roundRect(246, 18, 300, 184, 10); x.fill();
            x.strokeStyle = '#CBD5E1'; x.lineWidth = 1.8; x.stroke();
            fillMathText(x, [['Exact Eq. (20) Trial (s = ' + s.toFixed(2) + ')', 'n']], 260, 44, { size: 13.5, color: PAL.navy });
            fillMathText(x, [['LB+\u03b6', 'n'], ['i', '_'], ['\u2299(UB\u2212LB) = (' + rVec[0].toFixed(2) + ', ' + rVec[1].toFixed(2) + ')', 'n']], 260, 74, { size: 12.2, weight: 700, color: '#475569' });
            fillMathText(x, [['Jump s\u00b7r', 'n'], ['i', '_'], [' = (+' + jump[0].toFixed(2) + ', +' + jump[1].toFixed(2) + ')', 'n']], 260, 104, { size: 12.5, weight: 700, color: PAL.blue });
            fillMathText(x, [['Raw x\u0303', 'n'], ['i', '_'], ['t+1', '^'], [' = (' + rawTilde[0].toFixed(2) + ', ' + rawTilde[1].toFixed(2) + ')', 'n']], 260, 134, { size: 12.5, weight: 700, color: exceed ? PAL.merah : '#0F766E' });
            fillMathText(x, [['Clamped x\u0303', 'n'], ['i', '_'], ['t+1', '^'], [' = (' + clamped[0].toFixed(2) + ', ' + clamped[1].toFixed(2) + ')', 'n']], 260, 166, { size: 13.5, weight: 800, color: PAL.navy });
            fillMathText(x, [[exceed ? 'Exceeds UB \u2192 clamped onto [LB, UB]' : 'Reference-free jump inside [LB, UB]', 'n']], 260, 190, { size: 11.5, weight: 700, color: exceed ? PAL.merah : '#475569' });
          }
        },

        /* Slide 17 (idx 16): Mathematical Set & Scatter Elitist Selection */
        16: function (t) {
          const c = $('#cv10'), x = c.getContext('2d'), w = c.width, h = c.height;
          x.clearRect(0, 0, w, h);

          // 20s slow, presentation-friendly cycle across 4 mathematical stages (~5s per stage)
          const cyc = (t % 20.0) / 20.0;
          const phase = cyc < 0.25 ? 0 : cyc < 0.52 ? 1 : cyc < 0.78 ? 2 : 3;
          const pSort = phase >= 1 ? Math.min(1, (cyc - 0.25) / 0.05) : 0;
          const pCD = phase >= 2 ? Math.min(1, (cyc - 0.52) / 0.05) : 0;
          const pArch = phase >= 3 ? Math.min(1, (cyc - 0.78) / 0.05) : 0;

          // Header phase badge + dynamic set equation
          const stageTitles = [
            '1/4  Joint Pool (2N = 14 Agents)',
            '2/4  Non-Dominated Set Partition',
            '3/4  Critical Front Truncation (CD)',
            '4/4  Archive & Prey Refresh (t+1)'
          ];
          const pillW = 248, pillX = (w - pillW) / 2;
          x.fillStyle = phase === 3 ? PAL.aks : PAL.navy;
          x.beginPath(); x.roundRect(pillX, 10, pillW, 24, 12); x.fill();
          x.fillStyle = phase === 3 ? PAL.navy : '#FFFFFF';
          x.font = "800 11.5px 'Plus Jakarta Sans', sans-serif";
          x.textAlign = 'center'; x.textBaseline = 'middle';
          x.fillText(stageTitles[phase], w / 2, 22.5);
          x.textBaseline = 'alphabetic';

          const katexEqs17 = [
            '$\\mathcal{J}^t = \\mathcal{X}^t \\cup \\mathcal{O}^t \\quad (|\\mathcal{J}^t| = 14,\\; N_{\\mathrm{pop}} = 7)$',
            '$\\mathcal{J}^t = \\mathcal{F}_1^t \\sqcup \\mathcal{F}_2^t \\sqcup \\mathcal{F}_3^t \\quad (k^* = 2)$',
            '$\\mathcal{X}^{t+1} = \\mathcal{F}_1^t \\cup \\mathcal{S}_2^t \\quad (|\\mathcal{S}_2^t| = 7 - 4 = 3)$',
            '$\\mathcal{A}^{t+1} = \\mathcal{F}_1^t,\\quad \\mathbf{x}_{\\mathrm{prey}}^{t+1} = \\arg\\max\\,\\mathrm{CD}$'
          ];
          setCanvasKatexOverlay(c, 'cv10-top', 'is-top-eq', katexEqs17[phase]);

          // Plot frame (min-min objective space)
          const px0 = 68, py0 = 76, pw = 436, ph = 358;
          const toXY = (u1, u2) => [px0 + u1 * pw, py0 + (1 - u2) * ph];

          // Subtle grid
          x.strokeStyle = 'rgba(0,40,85,0.06)';
          x.lineWidth = 1;
          for (let g = 1; g <= 4; g++) {
            const gx = px0 + (pw * g) / 5, gy = py0 + (ph * g) / 5;
            x.beginPath(); x.moveTo(gx, py0); x.lineTo(gx, py0 + ph); x.stroke();
            x.beginPath(); x.moveTo(px0, gy); x.lineTo(px0 + pw, gy); x.stroke();
          }

          // Axes
          arrow(x, px0, py0 + ph, px0 + pw + 14, py0 + ph, PAL.navy, 2.5);
          arrow(x, px0, py0 + ph, px0, py0 - 10, PAL.navy, 2.5);
          fillMathText(x, [['f', 'n'], ['1', '_'], ['(x) = \u03c3', 'n'], ['p', '_'], [' (Min Risk \u2192)', 'n']], px0 + pw, py0 + ph + 20, { size: 12.5, align: 'right', color: PAL.navy });
          x.save();
          x.translate(22, py0 + ph / 2);
          x.rotate(-Math.PI / 2);
          fillMathText(x, [['f', 'n'], ['2', '_'], ['(x) = \u2212\u03bc', 'n'], ['p', '_'], [' (Min \u2212Return \u2192)', 'n']], 0, 0, { size: 12.5, align: 'center', color: PAL.navy });
          x.restore();

          // Pareto-optimal corner indicator
          x.fillStyle = 'rgba(0,180,216,0.10)';
          x.beginPath(); x.moveTo(px0, py0 + ph); x.lineTo(px0 + 62, py0 + ph); x.lineTo(px0, py0 + ph - 62); x.closePath(); x.fill();
          x.fillStyle = '#0F766E';
          x.font = "700 10.5px 'Plus Jakarta Sans', sans-serif";
          x.textAlign = 'left';
          x.fillText('\u2199 Ideal', px0 + 6, py0 + ph - 8);

          // 14 mathematical agents: 7 Parents (X^t) + 7 Offspring (O^t)
          // Each agent is a scatter point in mutually verified fronts F1, F2 (k*), F3
          const agents = [
            // F1^t (4 agents - Keep, forms A^{t+1})
            { u1: 0.10, u2: 0.80, src: 'X', f: 1, keep: true, prey: true },
            { u1: 0.24, u2: 0.44, src: 'O', f: 1, keep: true },
            { u1: 0.48, u2: 0.22, src: 'O', f: 1, keep: true },
            { u1: 0.82, u2: 0.10, src: 'X', f: 1, keep: true },
            // F2^t = F_k*^t (5 agents - need 3 by highest CD)
            { u1: 0.20, u2: 0.88, src: 'X', f: 2, keep: true, cd: '∞' },
            { u1: 0.36, u2: 0.66, src: 'O', f: 2, keep: true, cd: 'high' },
            { u1: 0.68, u2: 0.34, src: 'X', f: 2, keep: false, cd: 'low' },
            { u1: 0.73, u2: 0.30, src: 'O', f: 2, keep: false, cd: 'low' },
            { u1: 0.90, u2: 0.18, src: 'X', f: 2, keep: true, cd: '∞' },
            // F3^t (5 agents - dominated, Drop)
            { u1: 0.46, u2: 0.89, src: 'O', f: 3, keep: false },
            { u1: 0.58, u2: 0.74, src: 'X', f: 3, keep: false },
            { u1: 0.76, u2: 0.56, src: 'O', f: 3, keep: false },
            { u1: 0.84, u2: 0.44, src: 'O', f: 3, keep: false },
            { u1: 0.93, u2: 0.32, src: 'X', f: 3, keep: false }
          ];

          // Phase 0: Enclosing Joint Pool set J^t
          if (phase === 0) {
            x.save();
            x.setLineDash([7, 5]);
            x.strokeStyle = 'rgba(0,40,85,0.28)';
            x.fillStyle = 'rgba(0,98,155,0.04)';
            x.lineWidth = 2;
            x.beginPath();
            x.roundRect(px0 + 0.05 * pw, py0 + 0.05 * ph, 0.92 * pw, 0.90 * ph, 18);
            x.fill(); x.stroke();
            x.restore();
            fillMathText(x, [['J', 'n'], ['t', '^'], [' = X', 'n'], ['t', '^'], [' \u222a O', 'n'], ['t', '^']], px0 + 0.10 * pw, py0 + 0.11 * ph, { size: 13.5, color: PAL.navy });
          }

          // Helper to draw smooth front polyline + set hull band
          const drawFrontCurve = (frontIdx, strokeCol, fillCol, alpha, labelToks, lx, ly) => {
            if (alpha <= 0.01) return;
            const pts = agents.filter(a => a.f === frontIdx).map(a => toXY(a.u1, a.u2));
            x.save();
            x.globalAlpha = alpha;
            // Thick translucent set hull around the front
            x.lineCap = 'round';
            x.lineJoin = 'round';
            x.strokeStyle = fillCol;
            x.lineWidth = 28;
            x.beginPath();
            pts.forEach((p, idx) => idx === 0 ? x.moveTo(p[0], p[1]) : x.lineTo(p[0], p[1]));
            x.stroke();
            // Crisp Pareto front line
            x.strokeStyle = strokeCol;
            x.lineWidth = 2.5;
            x.setLineDash(frontIdx === 1 ? [] : [6, 5]);
            x.beginPath();
            pts.forEach((p, idx) => idx === 0 ? x.moveTo(p[0], p[1]) : x.lineTo(p[0], p[1]));
            x.stroke();
            x.restore();
            if (labelToks) {
              x.save();
              x.globalAlpha = alpha;
              fillMathText(x, labelToks, lx, ly, { size: 13, color: strokeCol });
              x.restore();
            }
          };

          // Draw Front sets (F1, F2, F3)
          if (pSort > 0) {
            const f3Alpha = pSort * (1 - 0.80 * pArch);
            const f2Alpha = pSort * (1 - 0.35 * pArch);
            drawFrontCurve(1, '#0096C7', 'rgba(0,180,216,0.16)', pSort,
              phase === 3 ? [['A', 'n'], ['t+1', '^'], [' = F', 'n'], ['1', '_'], ['t', '^']] : [['F', 'n'], ['1', '_'], ['t', '^'], [' (Keep)', 'n']],
              px0 + 0.25 * pw, py0 + (1 - 0.44) * ph - 22);
            drawFrontCurve(2, PAL.blue, 'rgba(0,98,155,0.12)', f2Alpha,
              [['F', 'n'], ['2', '_'], ['t', '^'], [' = F', 'n'], ['k*', '_'], ['t', '^']],
              px0 + 0.41 * pw, py0 + (1 - 0.66) * ph - 18);
            drawFrontCurve(3, PAL.merah, 'rgba(239,71,111,0.10)', f3Alpha,
              [['F', 'n'], ['3', '_'], ['t', '^'], [' (Drop)', 'n']],
              px0 + 0.60 * pw, py0 + (1 - 0.74) * ph - 16);
          }

          // Phase 2: Crowding Distance bounding boxes on F2^t interior points
          if (pCD > 0 && phase < 3) {
            const f2 = agents.filter(a => a.f === 2);
            const drawCDBox = (idx, col) => {
              const prev = toXY(f2[idx - 1].u1, f2[idx - 1].u2);
              const curr = toXY(f2[idx].u1, f2[idx].u2);
              const next = toXY(f2[idx + 1].u1, f2[idx + 1].u2);
              const rx = Math.min(prev[0], next[0]), ry = Math.min(prev[1], next[1]);
              const rw = Math.abs(next[0] - prev[0]), rh = Math.abs(next[1] - prev[1]);
              x.save();
              x.globalAlpha = pCD * 0.85;
              x.strokeStyle = col;
              x.lineWidth = 2;
              x.setLineDash([4, 3]);
              x.strokeRect(rx, ry, rw, rh);
              x.restore();
            };
            // Large CD box for kept interior point p2 (idx 1)
            drawCDBox(1, '#0F766E');
            // Small squeezed CD box for dropped crowded point p3 (idx 2)
            drawCDBox(2, PAL.merah);
          }

          // Draw each agent as a scatter point
          agents.forEach(a => {
            const [sx, sy] = toXY(a.u1, a.u2);
            const dropped = !a.keep;
            let alpha = 1.0;
            if (dropped && pCD > 0) alpha = lerp(1.0, 0.35, pCD);
            if (dropped && pArch > 0) alpha = lerp(0.35, 0.12, pArch);

            let col = a.src === 'X' ? PAL.blue : PAL.aks;
            if (pSort > 0 && a.f === 1) col = PAL.cyan;
            if (pSort > 0 && a.f === 3) col = PAL.merah;
            if (pCD > 0 && a.f === 2) col = a.keep ? PAL.blue : PAL.merah;

            x.save();
            x.globalAlpha = alpha;

            // Keep halo in Phase 2 & 3
            if (a.keep && pCD > 0) {
              x.strokeStyle = a.f === 1 ? PAL.cyan : PAL.blue;
              x.lineWidth = 2.2;
              x.beginPath(); x.arc(sx, sy, 11.5, 0, Math.PI * 2); x.stroke();
            }

            // Scatter marker: Circle for Parent (X^t), Diamond for Offspring (O^t)
            x.fillStyle = col;
            x.strokeStyle = '#FFFFFF';
            x.lineWidth = 2;
            if (a.src === 'X') {
              x.beginPath(); x.arc(sx, sy, 7, 0, Math.PI * 2); x.fill(); x.stroke();
            } else {
              x.beginPath();
              x.moveTo(sx, sy - 8.5); x.lineTo(sx + 8.5, sy);
              x.lineTo(sx, sy + 8.5); x.lineTo(sx - 8.5, sy);
              x.closePath(); x.fill(); x.stroke();
            }

            // Drop cross mark in Phase 2
            if (dropped && pCD > 0 && pArch < 0.7) {
              x.strokeStyle = PAL.merah;
              x.lineWidth = 2.2;
              x.beginPath();
              x.moveTo(sx - 6, sy - 6); x.lineTo(sx + 6, sy + 6);
              x.moveTo(sx + 6, sy - 6); x.lineTo(sx - 6, sy + 6);
              x.stroke();
            }
            x.restore();

            // Prey leader highlight in Phase 3
            if (a.prey && pArch > 0) {
              const pulse = 1 + 0.18 * Math.sin(t * 5);
              x.save();
              x.globalAlpha = pArch;
              x.strokeStyle = PAL.aks;
              x.lineWidth = 3;
              x.beginPath(); x.arc(sx, sy, 15 * pulse, 0, Math.PI * 2); x.stroke();
              fillMathText(x, [['x', 'n'], ['prey', '_'], ['t+1', '^']], sx + 15, sy - 6, { size: 13.5, color: PAL.navy });
              x.restore();
            }
          });

          // Footer mathematical scatter legend
          const ly1 = 486, ly2 = 514;
          x.fillStyle = PAL.blue;
          x.beginPath(); x.arc(54, ly1 - 4, 6, 0, Math.PI * 2); x.fill();
          fillMathText(x, [['Parent x \u2208 X', 'n'], ['t', '^']], 68, ly1, { size: 12.5, color: PAL.teks });

          x.fillStyle = PAL.aks;
          x.beginPath(); x.moveTo(192, ly1 - 11); x.lineTo(199, ly1 - 4); x.lineTo(192, ly1 + 3); x.lineTo(185, ly1 - 4); x.closePath(); x.fill();
          fillMathText(x, [['Offspring o \u2208 O', 'n'], ['t', '^']], 206, ly1, { size: 12.5, color: PAL.teks });

          x.strokeStyle = PAL.cyan; x.lineWidth = 2.5;
          x.beginPath(); x.arc(360, ly1 - 4, 7, 0, Math.PI * 2); x.stroke();
          fillMathText(x, [['Keep \u2192 X', 'n'], ['t+1', '^'], [' (N=7)', 'n']], 375, ly1, { size: 12.5, color: PAL.teks });

          x.strokeStyle = PAL.merah; x.lineWidth = 2.2;
          x.beginPath(); x.moveTo(49, ly2 - 9); x.lineTo(59, ly2 + 1); x.moveTo(59, ly2 - 9); x.lineTo(49, ly2 + 1); x.stroke();
          fillMathText(x, [['Drop (F', 'n'], ['3', '_'], ['t', '^'], [' & crowded)', 'n']], 68, ly2, { size: 12.5, color: PAL.teks });

          x.strokeStyle = PAL.aks; x.lineWidth = 2.5;
          x.beginPath(); x.arc(246, ly2 - 4, 7, 0, Math.PI * 2); x.stroke();
          fillMathText(x, [['Leader x', 'n'], ['prey', '_'], ['t+1', '^'], [' = arg max CD', 'n']], 260, ly2, { size: 12.5, color: PAL.teks });
        },

        /* Slide 19 (idx 18): Mathematical Scatter No-Arbitrage Screening & Brent IV */
        18: function (t) {
          const c = $('#cv11'), x = c.getContext('2d'), w = c.width, h = c.height;
          x.clearRect(0, 0, w, h);

          // 20s slow, presentation-friendly cycle across 4 mathematical screening stages (~5s per stage)
          const cyc = (t % 20.0) / 20.0;
          const phase = cyc < 0.25 ? 0 : cyc < 0.52 ? 1 : cyc < 0.78 ? 2 : 3;
          const pBounds = phase >= 1 ? Math.min(1, (cyc - 0.25) / 0.05) : 0;
          const pATM = phase >= 2 ? Math.min(1, (cyc - 0.52) / 0.05) : 0;
          const pBrent = phase >= 3 ? Math.min(1, (cyc - 0.78) / 0.05) : 0;

          // Header phase badge + dynamic mathematical expression
          const stageTitles = [
            '1/4  Raw Option Scatter Pool',
            '2/4  No-Arbitrage Corridor Filter',
            '3/4  Near-ATM Contract Selection',
            '4/4  Bounded Brent IV Inversion'
          ];
          const pillW = 248, pillX = (w - pillW) / 2;
          x.fillStyle = phase === 3 ? PAL.aks : PAL.navy;
          x.beginPath(); x.roundRect(pillX, 10, pillW, 24, 12); x.fill();
          x.fillStyle = phase === 3 ? PAL.navy : '#FFFFFF';
          x.font = "800 11.5px 'Plus Jakarta Sans', sans-serif";
          x.textAlign = 'center'; x.textBaseline = 'middle';
          x.fillText(stageTitles[phase], w / 2, 22.5);
          x.textBaseline = 'alphabetic';

          const katexEqs19 = [
            '$\\mathcal{P}_{\\mathrm{raw}} = \\{(S_i/K_i,\\; C_i^{\\mathrm{mkt}}/K_i)\\}_{i=1}^{M}$',
            '$\\mathcal{C}_{\\mathrm{adm}} = \\{\\, L_i \\le C_i^{\\mathrm{mkt}} < U_i \\,\\}$',
            '$i^* = \\arg\\min_{i \\in \\mathcal{C}_{\\mathrm{adm}}} \\left|S_i/K_i - 1\\right|$',
            '$\\text{Brent: } C_{\\mathrm{BS}}(\\sigma_i) = C_i^{\\mathrm{mkt}},\\quad \\sigma_i \\in (10^{-4},\\, 5]$'
          ];
          setCanvasKatexOverlay(c, 'cv11-top', 'is-top-eq', katexEqs19[phase]);

          // Normalized coordinates: x = S/K in [0.4, 1.5], y = C/K in [0.0, 1.5]
          const px0 = 68, py0 = 76, pw = 436, ph = 358;
          const xMin = 0.4, xMax = 1.5, yMin = 0.0, yMax = 1.5;
          const toXY = (sk, ck) => [
            px0 + ((sk - xMin) / (xMax - xMin)) * pw,
            py0 + (1 - (ck - yMin) / (yMax - yMin)) * ph
          ];

          // Exact no-arbitrage bounds: q=0.03, rf=0.045, T=0.25
          const dq = Math.exp(-0.03 * 0.25), dr = Math.exp(-0.045 * 0.25);
          const U = sk => dq * sk;
          const L = sk => Math.max(dq * sk - dr, 0);

          // Subtle grid
          x.strokeStyle = 'rgba(0,40,85,0.06)';
          x.lineWidth = 1;
          [0.6, 0.8, 1.0, 1.2, 1.4].forEach(v => {
            const [gx] = toXY(v, 0);
            x.beginPath(); x.moveTo(gx, py0); x.lineTo(gx, py0 + ph); x.stroke();
          });
          [0.3, 0.6, 0.9, 1.2].forEach(v => {
            const [, gy] = toXY(xMin, v);
            x.beginPath(); x.moveTo(px0, gy); x.lineTo(px0 + pw, gy); x.stroke();
          });

          // Axes
          arrow(x, px0, py0 + ph, px0 + pw + 14, py0 + ph, PAL.navy, 2.5);
          arrow(x, px0, py0 + ph, px0, py0 - 10, PAL.navy, 2.5);
          fillMathText(x, [['Moneyness  S', 'n'], ['i', '_'], [' / K', 'n'], ['i', '_'], [' \u2192', 'n']], px0 + pw, py0 + ph + 20, { size: 12.5, align: 'right', color: PAL.navy });
          x.save();
          x.translate(22, py0 + ph / 2);
          x.rotate(-Math.PI / 2);
          fillMathText(x, [['Normalized Call  C', 'n'], ['i', '_'], ['mkt', '^'], [' / K', 'n'], ['i', '_'], [' \u2192', 'n']], 0, 0, { size: 12.5, align: 'center', color: PAL.navy });
          x.restore();

          // Stage 1+: Exact Admissible Corridor C_adm
          if (pBounds > 0) {
            const kRatio = dr / dq; // ~0.9963
            const p00 = toXY(xMin, U(xMin));
            const p10 = toXY(xMax, U(xMax));
            const pL0 = toXY(xMin, 0);
            const pLk = toXY(kRatio, 0);
            const pL1 = toXY(xMax, L(xMax));

            x.save();
            x.globalAlpha = pBounds;
            // Shaded feasible corridor
            x.fillStyle = 'rgba(0,180,216,0.13)';
            x.beginPath();
            x.moveTo(p00[0], p00[1]); x.lineTo(p10[0], p10[1]);
            x.lineTo(pL1[0], pL1[1]); x.lineTo(pLk[0], pLk[1]); x.lineTo(pL0[0], pL0[1]);
            x.closePath(); x.fill();

            // Upper bound U_i = S_i e^{-qT}
            x.strokeStyle = PAL.blue; x.lineWidth = 2.6; x.setLineDash([7, 5]);
            x.beginPath(); x.moveTo(p00[0], p00[1]); x.lineTo(p10[0], p10[1]); x.stroke();
            x.setLineDash([]);

            // Lower bound L_i = max(S_i e^{-qT} - K_i e^{-rT}, 0)
            x.strokeStyle = PAL.navy; x.lineWidth = 2.6;
            x.beginPath(); x.moveTo(pL0[0], pL0[1]); x.lineTo(pLk[0], pLk[1]); x.lineTo(pL1[0], pL1[1]); x.stroke();

            fillMathText(x, [['U', 'n'], ['i', '_'], [' = S', 'n'], ['i', '_'], ['e', 'n'], ['\u2212qT', '^']], p00[0] + 18, p00[1] - 12, { size: 12.5, color: PAL.blue });
            fillMathText(x, [['L', 'n'], ['i', '_'], [' = (S', 'n'], ['i', '_'], ['e', 'n'], ['\u2212qT', '^'], ['\u2212K', 'n'], ['i', '_'], ['e', 'n'], ['\u2212rT', '^'], [')', 'n'], ['+', '^']], pL1[0] - 10, pL1[1] + 20, { size: 12, align: 'right', color: PAL.navy });
            x.restore();
          }

          // Stage 2+: ATM line S/K = 1.0 & Near-ATM band
          if (pATM > 0) {
            const [ax0] = toXY(0.94, 0), [ax1] = toXY(1.06, 0), [axMid] = toXY(1.0, 0);
            x.save();
            x.globalAlpha = pATM;
            x.fillStyle = 'rgba(255,183,3,0.12)';
            x.fillRect(ax0, py0, ax1 - ax0, ph);
            x.strokeStyle = '#D97706'; x.lineWidth = 2; x.setLineDash([5, 4]);
            x.beginPath(); x.moveTo(axMid, py0 + 6); x.lineTo(axMid, py0 + ph); x.stroke();
            x.setLineDash([]);
            fillMathText(x, [['ATM (S/K=1)', 'n']], axMid, py0 + 18, { size: 11.5, align: 'center', color: '#B45309' });
            x.restore();
          }

          // Stage 3: Smooth BS curve C_BS(S/K, sigma_IV) for sigma=0.28, T=0.25
          if (pBrent > 0) {
            const sig = 0.28, T = 0.25, sqT = sig * Math.sqrt(T);
            const normCdf = z => {
              const t1 = 1 / (1 + 0.2316419 * Math.abs(z));
              const d = 0.3989423 * Math.exp(-z * z / 2);
              const p = d * t1 * (0.3193815 + t1 * (-0.3565638 + t1 * (1.781478 + t1 * (-1.821256 + t1 * 1.330274))));
              return z > 0 ? 1 - p : p;
            };
            const bsCall = sk => {
              const d1 = (Math.log(sk) + (0.045 - 0.03 + 0.5 * sig * sig) * T) / sqT;
              const d2 = d1 - sqT;
              return dq * sk * normCdf(d1) - dr * normCdf(d2);
            };
            x.save();
            x.globalAlpha = pBrent;
            x.strokeStyle = PAL.aks;
            x.lineWidth = 3;
            x.beginPath();
            for (let k = 0; k <= 55; k++) {
              const sk = lerp(xMin, xMax, k / 55);
              const [bx, by] = toXY(sk, bsCall(sk));
              if (k === 0) x.moveTo(bx, by); else x.lineTo(bx, by);
            }
            x.stroke();
            x.restore();
          }

          // 18 Option Contract Scatter Points (1 agent = 1 scatter)
          const contracts = [
            // Admissible near-BS contracts
            { sk: 0.50, ck: 0.10, adm: true },
            { sk: 0.62, ck: 0.18, adm: true },
            { sk: 0.72, ck: 0.28, adm: true },
            { sk: 0.80, ck: 0.16, adm: true },
            { sk: 0.88, ck: 0.36, adm: true },
            { sk: 0.95, ck: 0.12, adm: true },
            { sk: 1.00, ck: 0.06, adm: true, atm: true },
            { sk: 1.04, ck: 0.24, adm: true },
            { sk: 1.12, ck: 0.42, adm: true },
            { sk: 1.18, ck: 0.22, adm: true },
            { sk: 1.26, ck: 0.54, adm: true },
            { sk: 1.34, ck: 0.48, adm: true },
            { sk: 1.42, ck: 0.72, adm: true },
            { sk: 1.46, ck: 0.58, adm: true },
            // Arbitrage-violating contracts (Filtered Out)
            { sk: 0.58, ck: 0.74, adm: false },
            { sk: 0.86, ck: 1.04, adm: false },
            { sk: 1.24, ck: 0.14, adm: false },
            { sk: 1.40, ck: 0.26, adm: false }
          ];

          contracts.forEach((pt, idx) => {
            const [sx, sy] = toXY(pt.sk, pt.ck);
            let alpha = 1.0;
            if (!pt.adm && pBounds > 0) alpha = lerp(1.0, 0.45, pBounds);
            if (!pt.adm && pATM > 0) alpha = lerp(0.45, 0.14, pATM);

            let col = PAL.blue;
            if (pBounds > 0) col = pt.adm ? PAL.cyan : PAL.merah;

            x.save();
            x.globalAlpha = alpha;
            const pulse = pt.adm && pBounds > 0 ? (0.92 + 0.08 * Math.sin(t * 3 + idx)) : 1;
            x.fillStyle = col;
            x.strokeStyle = '#FFFFFF';
            x.lineWidth = 2;
            x.beginPath(); x.arc(sx, sy, 6.8 * pulse, 0, Math.PI * 2); x.fill(); x.stroke();

            if (!pt.adm && pBounds > 0 && pATM < 0.7) {
              x.strokeStyle = PAL.merah; x.lineWidth = 2;
              x.beginPath();
              x.moveTo(sx - 5.5, sy - 5.5); x.lineTo(sx + 5.5, sy + 5.5);
              x.moveTo(sx + 5.5, sy - 5.5); x.lineTo(sx - 5.5, sy + 5.5);
              x.stroke();
            }
            x.restore();

            // Highlight Near-ATM & Brent IV target
            if (pt.atm && pATM > 0) {
              const rPulse = 1 + 0.16 * Math.sin(t * 5);
              x.save();
              x.globalAlpha = pATM;
              x.strokeStyle = PAL.aks; x.lineWidth = 2.8;
              x.beginPath(); x.arc(sx, sy, 13.5 * rPulse, 0, Math.PI * 2); x.stroke();
              if (pBrent > 0) {
                fillMathText(x, [['\u03c3', 'n'], ['IV', '_'], ['*', '^'], [' (err < 10', 'n'], ['\u221210', '^'], [')', 'n']], sx + 16, sy - 6, { size: 12.5, color: PAL.navy });
              } else {
                fillMathText(x, [['i* (Near-ATM)', 'n']], sx + 16, sy - 6, { size: 12.5, color: '#B45309' });
              }
              x.restore();
            }
          });

          // Footer legend
          const ly1 = 486, ly2 = 514;
          x.fillStyle = PAL.cyan;
          x.beginPath(); x.arc(54, ly1 - 4, 6, 0, Math.PI * 2); x.fill();
          fillMathText(x, [['Admissible (L', 'n'], ['i', '_'], [' \u2264 C', 'n'], ['i', '_'], ['mkt', '^'], [' < U', 'n'], ['i', '_'], [')', 'n']], 68, ly1, { size: 12.5, color: PAL.teks });

          x.fillStyle = PAL.merah;
          x.beginPath(); x.arc(298, ly1 - 4, 6, 0, Math.PI * 2); x.fill();
          fillMathText(x, [['Arbitrage Violation (Drop)', 'n']], 312, ly1, { size: 12.5, color: PAL.teks });

          x.strokeStyle = PAL.aks; x.lineWidth = 3;
          x.beginPath(); x.moveTo(46, ly2 - 4); x.lineTo(66, ly2 - 4); x.stroke();
          fillMathText(x, [['Brent BS Curve  C', 'n'], ['BS', '_'], ['(S/K, \u03c3', 'n'], ['IV', '_'], [')', 'n']], 74, ly2, { size: 12.5, color: PAL.teks });

          x.strokeStyle = PAL.aks; x.lineWidth = 2.5;
          x.beginPath(); x.arc(300, ly2 - 4, 7, 0, Math.PI * 2); x.stroke();
          fillMathText(x, [['Near-ATM Target i*', 'n']], 314, ly2, { size: 12.5, color: PAL.teks });
        },

        /* Slide 16 (idx 15): Exact O(N_con) MIQP Repair */
        19: function (t) {
          const c = $('#cv12'), x = c.getContext('2d'), w = c.width, h = c.height;
          x.clearRect(0, 0, w, h);
          fillMathText(x, [['MIQP Repair: Top-N', 'n'], ['con', '_'], [' Selection & Floor l', 'n'], ['b', '_'], [' = 5%', 'n']], w / 2, 42, { size: 17, align: 'center', color: PAL.navy });
          const raw = [0.78, 0.12, 0.64, 0.85, 0.22, 0.55], top = [true, false, true, true, false, true];
          const topSum = raw.reduce((acc, v, idx) => acc + (top[idx] ? v : 0), 0);
          const rep = raw.map((v, idx) => top[idx] ? 0.05 + (1 - 4 * 0.05) * (v / topSum) : 0);
          const blend = 0.5 + 0.5 * Math.sin(t * 1.5);
          for (let i = 0; i < 6; i++) {
            const by = 82 + i * 64, val = lerp(raw[i], rep[i], blend);
            x.fillStyle = PAL.teks; x.font = "700 15px 'Plus Jakarta Sans', sans-serif"; x.textAlign = 'left'; x.textBaseline = 'alphabetic';
            x.fillText('Asset ' + (i + 1), 35, by + 24);
            x.fillStyle = top[i] ? PAL.cyan : '#CBD5E1';
            x.beginPath(); x.roundRect(120, by, Math.max(4, val * 355), 34, 8); x.fill();
            x.fillStyle = top[i] ? PAL.navy : '#94A3B8';
            x.fillText((val * 100).toFixed(0) + '%', 488, by + 24);
          }
          x.setLineDash([6, 6]); x.strokeStyle = PAL.aks; x.lineWidth = 3;
          x.beginPath(); x.moveTo(120 + 0.05 * 355, 70); x.lineTo(120 + 0.05 * 355, 472); x.stroke(); x.setLineDash([]);
          fillMathText(x, [['l', 'n'], ['b', '_'], [' = 5% min buy-in floor', 'n']], 142, 498, { size: 15, color: '#B45309' });
        },

        /* Slide 17 (idx 16): Experimental Protocol Pipeline (Replaces Fake IGD Convergence!) */
        20: function (t) {
          const c = $('#cv13'), x = c.getContext('2d'), w = c.width, h = c.height;
          x.clearRect(0, 0, w, h);
          x.fillStyle = PAL.navy; x.font = "800 17.5px 'Plus Jakarta Sans', sans-serif"; x.textAlign = 'center';
          x.fillText('Experimental & Statistical Validation Pipeline', w / 2, 40);

          const activeStep = ((t * 0.65) | 0) % 4;
          const nodes = [
            {
              y: 74, h: 82, bg: PAL.navy, col: '#FFFFFF',
              sub: '1. BSL Inputs & Screening',
              tokens: [['22 FTSE-100 ADRs \u00b7 4,465 Calls \u00b7 \u03a3', 'n'], ['IV', '_'], [' & \u03bc', 'n'], ['BSL', '_']]
            },
            {
              y: 184, h: 86, bg: PAL.blue, col: '#FFFFFF',
              sub: '2. Multi-Run Optimization (30 Seeds)',
              tokens: [['MO-BPBO vs 8 MAs (100 Pop \u00d7 1,000 Gen) + \u03b5-SLSQP', 'n']]
            },
            {
              y: 298, h: 86, bg: PAL.cyan, col: '#FFFFFF',
              sub: '3. Five Evaluation Indicators',
              tokens: [['Best SR \u00b7 Hypervolume \u00b7 IGD \u00b7 Schott Spacing \u00b7 Runtime', 'n']]
            },
            {
              y: 412, h: 92, bg: PAL.aks, col: PAL.navy,
              sub: '4. Non-Parametric & Risk Tests',
              tokens: [['Friedman (\u03b1=0.05), Nemenyi CD, Holm\u2013Wilcoxon \u00c2', 'n'], ['12', '_'], [', VaR/CVaR', 'n']]
            }
          ];

          nodes.forEach((n, idx) => {
            const on = idx === activeStep;
            x.fillStyle = n.bg;
            x.beginPath(); x.roundRect(38, n.y, w - 76, n.h, 14); x.fill();
            if (on) {
              x.strokeStyle = PAL.teks; x.lineWidth = 4; x.stroke();
            }
            x.fillStyle = n.col; x.font = "800 17px 'Plus Jakarta Sans', sans-serif"; x.textAlign = 'center';
            x.fillText(n.sub, w / 2, n.y + 34);
            fillMathText(x, n.tokens, w / 2, n.y + 62, { size: 14, weight: 600, align: 'center', color: n.col });
            if (idx < nodes.length - 1) {
              arrow(x, w / 2, n.y + n.h + 2, w / 2, nodes[idx + 1].y - 3, PAL.navy, 3.5);
            }
          });
        }
      };

      /* ---- 12. Main Render Loop (Canvas + Timer + Laser) ---- */
      function loop(now) {
        const dt = Math.min(0.1, (now - prevLoopNow) * 0.001);
        prevLoopNow = now;
        if (animPlaying) animElapsed += dt;

        if (timerRunning) {
          elapsedMs += now - lastTick;
          lastTick = now;
          renderTimer();
        }
        const fn = ANIMATORS[current];
        if (fn) fn(animElapsed);
        drawLaserTrail(now);
        requestAnimationFrame(loop);
      }

      /* ---- 13. Interactive Neon Particle Network Background ---- */
      (function initParticleNetwork() {
        const bgCv = $('#bg-particles');
        if (!bgCv) return;
        const bCtx = bgCv.getContext('2d');
        const NEON_COLORS = ['#00E5FF', '#00B4D8', '#0EA5E9', '#38BDF8', '#FFB703'];
        let bw = 0, bh = 0, dpr = 1;
        let nodes = [];
        const mouse = { x: null, y: null, active: false };
        const CONNECT_DIST = 148;
        const MOUSE_DIST = 185;
        const REPEL_DIST = 115;

        function makeNode() {
          const isGold = Math.random() < 0.14;
          const col = isGold ? NEON_COLORS[4] : NEON_COLORS[Math.floor(Math.random() * 4)];
          const speed = 0.25 + Math.random() * 0.55;
          const ang = Math.random() * Math.PI * 2;
          return {
            x: Math.random() * bw,
            y: Math.random() * bh,
            vx: Math.cos(ang) * speed,
            vy: Math.sin(ang) * speed,
            r: 2.0 + Math.random() * 2.2,
            color: col,
            isGold: isGold,
            pulse: Math.random() * Math.PI * 2
          };
        }

        function resizeParticles() {
          dpr = Math.min(window.devicePixelRatio || 1, 2);
          bw = window.innerWidth;
          bh = window.innerHeight;
          bgCv.width = Math.round(bw * dpr);
          bgCv.height = Math.round(bh * dpr);
          const target = Math.max(48, Math.min(85, Math.round((bw * bh) / 21000)));
          if (nodes.length < target) {
            while (nodes.length < target) nodes.push(makeNode());
          } else if (nodes.length > target) {
            nodes.length = target;
          }
        }

        window.addEventListener('resize', resizeParticles);
        window.addEventListener('mousemove', e => {
          mouse.x = e.clientX;
          mouse.y = e.clientY;
          mouse.active = true;
        }, { passive: true });
        window.addEventListener('mouseleave', () => { mouse.active = false; });
        window.addEventListener('click', e => {
          const cx = e.clientX, cy = e.clientY;
          nodes.forEach(n => {
            const dx = n.x - cx, dy = n.y - cy;
            const dist = Math.hypot(dx, dy);
            if (dist > 1 && dist < 170) {
              const push = ((170 - dist) / 170) * 2.4;
              n.vx += (dx / dist) * push;
              n.vy += (dy / dist) * push;
            }
          });
        }, { passive: true });

        resizeParticles();

        function drawParticles() {
          bCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
          bCtx.clearRect(0, 0, bw, bh);

          /* Update positions + gentle mouse repulsion + speed damping */
          for (let i = 0; i < nodes.length; i++) {
            const n = nodes[i];
            if (mouse.active && mouse.x !== null) {
              const dx = n.x - mouse.x, dy = n.y - mouse.y;
              const dist = Math.hypot(dx, dy);
              if (dist > 1 && dist < REPEL_DIST) {
                const force = ((REPEL_DIST - dist) / REPEL_DIST) * 0.28;
                n.vx += (dx / dist) * force;
                n.vy += (dy / dist) * force;
              }
            }
            const spd = Math.hypot(n.vx, n.vy);
            if (spd > 1.8) {
              n.vx *= 0.96;
              n.vy *= 0.96;
            } else if (spd < 0.2) {
              n.vx *= 1.03;
              n.vy *= 1.03;
            }
            n.x += n.vx;
            n.y += n.vy;
            n.pulse += 0.04;
            if (n.x < 0) { n.x = 0; n.vx *= -1; }
            else if (n.x > bw) { n.x = bw; n.vx *= -1; }
            if (n.y < 0) { n.y = 0; n.vy *= -1; }
            else if (n.y > bh) { n.y = bh; n.vy *= -1; }
          }

          /* Connect nearby particles automatically */
          bCtx.lineWidth = 1.15;
          for (let i = 0; i < nodes.length; i++) {
            const a = nodes[i];
            for (let j = i + 1; j < nodes.length; j++) {
              const b = nodes[j];
              const dx = a.x - b.x, dy = a.y - b.y;
              const dist = Math.hypot(dx, dy);
              if (dist < CONNECT_DIST) {
                const alpha = (1 - dist / CONNECT_DIST) * 0.44;
                bCtx.strokeStyle = (a.isGold || b.isGold)
                  ? 'rgba(245, 158, 11, ' + (alpha * 0.85).toFixed(3) + ')'
                  : 'rgba(0, 180, 216, ' + alpha.toFixed(3) + ')';
                bCtx.beginPath();
                bCtx.moveTo(a.x, a.y);
                bCtx.lineTo(b.x, b.y);
                bCtx.stroke();
              }
            }
            /* Interactive cursor connections */
            if (mouse.active && mouse.x !== null) {
              const md = Math.hypot(a.x - mouse.x, a.y - mouse.y);
              if (md < MOUSE_DIST) {
                const ma = (1 - md / MOUSE_DIST) * 0.65;
                bCtx.strokeStyle = 'rgba(0, 119, 255, ' + ma.toFixed(3) + ')';
                bCtx.beginPath();
                bCtx.moveTo(a.x, a.y);
                bCtx.lineTo(mouse.x, mouse.y);
                bCtx.stroke();
              }
            }
          }

          /* Draw neon dots with glow */
          bCtx.save();
          for (let i = 0; i < nodes.length; i++) {
            const n = nodes[i];
            const rad = n.r + Math.sin(n.pulse) * 0.45;
            bCtx.shadowColor = n.color;
            bCtx.shadowBlur = 12;
            bCtx.fillStyle = n.color;
            bCtx.beginPath();
            bCtx.arc(n.x, n.y, Math.max(1.2, rad), 0, Math.PI * 2);
            bCtx.fill();
          }
          bCtx.restore();

          requestAnimationFrame(drawParticles);
        }

        requestAnimationFrame(drawParticles);
      })();

      goTo(0);
      renderTimer();
      requestAnimationFrame(loop);
    })();
  