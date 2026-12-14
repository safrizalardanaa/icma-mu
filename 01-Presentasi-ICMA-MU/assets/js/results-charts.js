/* ==========================================================================
   Offline Interactive Results Visualization Engine (Slides 18–30)
   100% Data-Driven from window.RESULTS_DATA (04-Code-Manuscript Python Outputs)
   ========================================================================== */
(function () {
  'use strict';

  const D = window.RESULTS_DATA;
  if (!D) return;

  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, t) => a + (b - a) * t;

  /* ---- Exact Matplotlib Colormaps ---- */
  function interpStops(stops, t) {
    const u = clamp(t, 0, 1) * (stops.length - 1);
    const i = Math.min(stops.length - 2, Math.floor(u));
    const f = u - i;
    const c0 = stops[i], c1 = stops[i + 1];
    const r = Math.round(lerp(c0[0], c1[0], f));
    const g = Math.round(lerp(c0[1], c1[1], f));
    const b = Math.round(lerp(c0[2], c1[2], f));
    return 'rgb(' + r + ',' + g + ',' + b + ')';
  }

  // Matplotlib YlGnBu (0 -> 1)
  const YLGNBU = [
    [255, 255, 217], [237, 248, 177], [199, 233, 180], [127, 205, 187],
    [65, 182, 196],  [29, 145, 192],  [34, 94, 168],   [37, 52, 148], [8, 29, 88]
  ];
  // Matplotlib YlOrRd (0 -> 1: pale yellow -> orange -> dark red)
  const YLORRD = [
    [255, 255, 204], [255, 237, 160], [254, 217, 118], [254, 178, 76],
    [253, 141, 60],  [252, 78, 42],   [227, 26, 28],   [189, 0, 38], [128, 0, 38]
  ];
  function cmapYlGnBu(t) { return interpStops(YLGNBU, t); }
  function cmapYlOrRd(t) { return interpStops(YLORRD, t); }
  function cmapYlOrRdR(t) { return interpStops(YLORRD, 1 - clamp(t, 0, 1)); }

  /* ---- Exact Matplotlib Marker Renderer ---- */
  function drawMarker(ctx, mk, cx, cy, r, fill, stroke, lw) {
    ctx.save();
    ctx.fillStyle = fill;
    ctx.strokeStyle = stroke || '#111111';
    ctx.lineWidth = lw == null ? 1.1 : lw;
    ctx.beginPath();
    if (mk === '*') {
      const spikes = 5, outer = r * 1.32, inner = r * 0.54;
      for (let i = 0; i < spikes * 2; i++) {
        const rad = i % 2 === 0 ? outer : inner;
        const ang = -Math.PI / 2 + (i * Math.PI) / spikes;
        const px = cx + Math.cos(ang) * rad, py = cy + Math.sin(ang) * rad;
        if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }
      ctx.closePath();
    } else if (mk === 's') {
      ctx.rect(cx - r * 0.85, cy - r * 0.85, r * 1.7, r * 1.7);
    } else if (mk === 'D') {
      ctx.moveTo(cx, cy - r * 1.1);
      ctx.lineTo(cx + r * 1.1, cy);
      ctx.lineTo(cx, cy + r * 1.1);
      ctx.lineTo(cx - r * 1.1, cy);
      ctx.closePath();
    } else if (mk === '^') {
      ctx.moveTo(cx, cy - r * 1.12);
      ctx.lineTo(cx + r * 1.05, cy + r * 0.88);
      ctx.lineTo(cx - r * 1.05, cy + r * 0.88);
      ctx.closePath();
    } else if (mk === 'v') {
      ctx.moveTo(cx, cy + r * 1.12);
      ctx.lineTo(cx + r * 1.05, cy - r * 0.88);
      ctx.lineTo(cx - r * 1.05, cy - r * 0.88);
      ctx.closePath();
    } else if (mk === '<') {
      ctx.moveTo(cx - r * 1.12, cy);
      ctx.lineTo(cx + r * 0.88, cy - r * 1.05);
      ctx.lineTo(cx + r * 0.88, cy + r * 1.05);
      ctx.closePath();
    } else if (mk === '>') {
      ctx.moveTo(cx + r * 1.12, cy);
      ctx.lineTo(cx - r * 0.88, cy - r * 1.05);
      ctx.lineTo(cx - r * 0.88, cy + r * 1.05);
      ctx.closePath();
    } else if (mk === 'P') {
      const a = r * 0.38, b = r * 1.05;
      ctx.moveTo(cx - a, cy - b); ctx.lineTo(cx + a, cy - b);
      ctx.lineTo(cx + a, cy - a); ctx.lineTo(cx + b, cy - a);
      ctx.lineTo(cx + b, cy + a); ctx.lineTo(cx + a, cy + a);
      ctx.lineTo(cx + a, cy + b); ctx.lineTo(cx - a, cy + b);
      ctx.lineTo(cx - a, cy + a); ctx.lineTo(cx - b, cy + a);
      ctx.lineTo(cx - b, cy - a); ctx.lineTo(cx - a, cy - a);
      ctx.closePath();
    } else if (mk === 'h') {
      for (let i = 0; i < 6; i++) {
        const ang = -Math.PI / 2 + (i * Math.PI) / 3;
        const px = cx + Math.cos(ang) * r * 1.06, py = cy + Math.sin(ang) * r * 1.06;
        if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }
      ctx.closePath();
    } else {
      ctx.arc(cx, cy, r * 0.92, 0, Math.PI * 2);
    }
    ctx.fill();
    if (lw !== 0) ctx.stroke();
    ctx.restore();
  }

  function applyDash(ctx, ls) {
    if (ls === 'dash' || ls === '--') ctx.setLineDash([8, 5]);
    else if (ls === 'dashdot' || ls === '-.') ctx.setLineDash([9, 4, 2.2, 4]);
    else if (ls === 'dot' || ls === ':') ctx.setLineDash([2.5, 4]);
    else ctx.setLineDash([]);
  }

  /* ---- Global Floating Tooltip (Works Inside Scaled Stage & Fullscreen Modal) ---- */
  const tipEl = document.createElement('div');
  tipEl.id = 'rc-tooltip';
  document.body.appendChild(tipEl);

  function showTip(ev, lines) {
    tipEl.textContent = '';
    lines.forEach((ln, idx) => {
      const d = document.createElement('div');
      d.className = idx === 0 ? 'rc-tip-h' : 'rc-tip-r';
      d.textContent = ln;
      tipEl.appendChild(d);
    });
    tipEl.style.display = 'block';
    const pad = 14;
    const tw = tipEl.offsetWidth || 220;
    const th = tipEl.offsetHeight || 80;
    let lx = ev.clientX + pad;
    let ly = ev.clientY + pad;
    if (lx + tw > window.innerWidth - 10) lx = ev.clientX - tw - pad;
    if (ly + th > window.innerHeight - 10) ly = ev.clientY - th - pad;
    tipEl.style.left = Math.max(8, lx) + 'px';
    tipEl.style.top = Math.max(8, ly) + 'px';
  }
  function hideTip() { tipEl.style.display = 'none'; }

  /* ---- Accurate Canvas Mouse Coordinates Under CSS transform: scale(...) ---- */
  function canvasPos(canvas, ev) {
    const rect = canvas.getBoundingClientRect();
    const sx = canvas.width / Math.max(1, rect.width);
    const sy = canvas.height / Math.max(1, rect.height);
    return {
      x: (ev.clientX - rect.left) * sx,
      y: (ev.clientY - rect.top) * sy
    };
  }

  /* ---- HiDPI Responsive Canvas Sizing Registry ---- */
  const REGISTRY = [];
  function setupCanvas(canvas, drawFn) {
    const entry = { canvas: canvas, draw: drawFn };
    REGISTRY.push(entry);
    return entry;
  }

  function resizeAllCanvases() {
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    REGISTRY.forEach(ent => {
      const c = ent.canvas;
      const parent = c.parentElement;
      if (!parent) return;
      const w = parent.clientWidth;
      const h = parent.clientHeight;
      if (w > 20 && h > 20) {
        const tw = Math.round(w * dpr);
        const th = Math.round(h * dpr);
        if (c.width !== tw || c.height !== th) {
          c.width = tw;
          c.height = th;
        }
        ent.dpr = dpr;
        ent.w = w;
        ent.h = h;
        ent.draw();
      }
    });
  }
  window.addEventListener('resize', resizeAllCanvases);
  window.refreshResultCharts = resizeAllCanvases;

  /* ---- Fullscreen Interactive Expand Modal (Re-parents Live Card!) ---- */
  const expModal = $('#ic-expand-modal');
  const expBody = $('#ic-expand-body');
  const expTitle = $('#ic-expand-title');
  const expClose = $('#ic-expand-close');
  let activeExpand = null;

  function openExpand(cardEl, titleText) {
    if (!expModal || activeExpand) return;
    const ph = document.createComment('ic-card-placeholder');
    cardEl.parentNode.insertBefore(ph, cardEl);
    activeExpand = { card: cardEl, placeholder: ph };
    cardEl.classList.add('is-expanded');
    expTitle.textContent = titleText || 'Interactive Result Explorer';
    expBody.appendChild(cardEl);
    expModal.classList.add('is-open');
    hideTip();
    setTimeout(resizeAllCanvases, 30);
  }

  function closeExpand() {
    if (!activeExpand) return;
    const card = activeExpand.card;
    const ph = activeExpand.placeholder;
    card.classList.remove('is-expanded');
    if (ph.parentNode) {
      ph.parentNode.insertBefore(card, ph);
      ph.parentNode.removeChild(ph);
    }
    activeExpand = null;
    expModal.classList.remove('is-open');
    hideTip();
    setTimeout(resizeAllCanvases, 30);
  }

  if (expClose) expClose.addEventListener('click', closeExpand);
  if (expModal) {
    expModal.addEventListener('click', e => {
      if (e.target === expModal) closeExpand();
    });
  }
  window.addEventListener('keydown', e => {
    if (e.key === 'Escape' && activeExpand) {
      e.stopPropagation();
      closeExpand();
    }
  }, true);

  $$('[data-expand-card]').forEach(btn => {
    btn.addEventListener('click', () => {
      const card = document.getElementById(btn.dataset.expandCard);
      if (card) openExpand(card, btn.dataset.expandTitle || '');
    });
  });

  /* ---- Shared 2D Axis & Grid Plotter ---- */
  function createPlotBox(ctx, w, h, dpr, pad, xRange, yRange, xLabel, yLabel, opts) {
    ctx.save();
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(0, 0, w, h);

    const px0 = pad.l, py0 = pad.t;
    const pw = Math.max(40, w - pad.l - pad.r);
    const ph = Math.max(40, h - pad.t - pad.b);
    const xMin = xRange[0], xMax = xRange[1];
    const yMin = yRange[0], yMax = yRange[1];

    const tx = v => px0 + ((v - xMin) / Math.max(1e-12, xMax - xMin)) * pw;
    const ty = v => py0 + ph - ((v - yMin) / Math.max(1e-12, yMax - yMin)) * ph;
    const ix = px => xMin + ((px - px0) / pw) * (xMax - xMin);
    const iy = py => yMin + ((py0 + ph - py) / ph) * (yMax - yMin);

    // Dotted grid + ticks
    const nXTicks = 6, nYTicks = 5;
    const customXTicks = opts && Array.isArray(opts.xTicks) ? opts.xTicks : null;
    ctx.strokeStyle = 'rgba(100, 116, 139, 0.25)';
    ctx.lineWidth = 1;
    ctx.setLineDash([2.5, 3.5]);
    ctx.fillStyle = '#1E293B';
    ctx.font = "700 16.5px 'Plus Jakarta Sans', sans-serif";

    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    if (customXTicks) {
      customXTicks.forEach(xv => {
        const cx = tx(xv);
        ctx.beginPath(); ctx.moveTo(cx, py0); ctx.lineTo(cx, py0 + ph); ctx.stroke();
        ctx.fillText(String(xv), cx, py0 + ph + 6);
      });
    } else {
      for (let i = 0; i <= nXTicks; i++) {
        const xv = lerp(xMin, xMax, i / nXTicks);
        const cx = tx(xv);
        ctx.beginPath(); ctx.moveTo(cx, py0); ctx.lineTo(cx, py0 + ph); ctx.stroke();
        const lbl = Math.abs(xMax - xMin) >= 80 ? Math.round(xv).toString() : xv.toFixed(1);
        ctx.fillText(lbl, cx, py0 + ph + 6);
      }
    }

    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    for (let j = 0; j <= nYTicks; j++) {
      const yv = lerp(yMin, yMax, j / nYTicks);
      const cy = ty(yv);
      ctx.beginPath(); ctx.moveTo(px0, cy); ctx.lineTo(px0 + pw, cy); ctx.stroke();
      const span = Math.abs(yMax - yMin);
      const lbl = span < 0.05 ? yv.toFixed(4) : span < 0.5 ? yv.toFixed(3) : yv.toFixed(1);
      ctx.fillText(lbl, px0 - 7, cy);
    }
    ctx.setLineDash([]);

    // Border frame
    ctx.strokeStyle = '#0F172A';
    ctx.lineWidth = 1.4;
    ctx.strokeRect(px0, py0, pw, ph);

    // Axis titles
    ctx.fillStyle = '#0B2545';
    ctx.font = "800 18px 'Plus Jakarta Sans', sans-serif";
    ctx.textAlign = 'center';
    ctx.textBaseline = 'bottom';
    ctx.fillText(xLabel, px0 + pw / 2, h - 4);

    ctx.save();
    ctx.translate(10, py0 + ph / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    ctx.fillText(yLabel, 0, 0);
    ctx.restore();

    return {
      px0, py0, pw, ph, tx, ty, ix, iy,
      clip: function () {
        ctx.save();
        ctx.beginPath();
        ctx.rect(px0, py0, pw, ph);
        ctx.clip();
      },
      unclip: function () { ctx.restore(); },
      done: function () { ctx.restore(); }
    };
  }

  function drawRandomCloud(ctx, g, showColorbar, w, pad) {
    let sMin = 999, sMax = -999;
    D.cloud.forEach(p => { if (p[2] < sMin) sMin = p[2]; if (p[2] > sMax) sMax = p[2]; });
    g.clip();
    D.cloud.forEach(p => {
      const t = (p[2] - sMin) / Math.max(1e-9, sMax - sMin);
      ctx.fillStyle = cmapYlGnBu(t);
      ctx.globalAlpha = 0.45;
      ctx.beginPath();
      ctx.arc(g.tx(p[0]), g.ty(p[1]), 2.2, 0, Math.PI * 2);
      ctx.fill();
    });
    ctx.globalAlpha = 1.0;
    g.unclip();

    if (showColorbar) {
      const bx = w - pad.r + 12, by = g.py0, bw = 11, bh = g.ph;
      for (let i = 0; i < 48; i++) {
        const u = i / 47;
        ctx.fillStyle = cmapYlGnBu(1 - u);
        ctx.fillRect(bx, by + u * bh, bw, bh / 47 + 1);
      }
      ctx.strokeStyle = '#334155';
      ctx.lineWidth = 1;
      ctx.strokeRect(bx, by, bw, bh);
      ctx.fillStyle = '#334155';
      ctx.font = "700 14px 'Plus Jakarta Sans', sans-serif";
      ctx.textAlign = 'left';
      ctx.textBaseline = 'top';
      ctx.fillText(sMax.toFixed(2), bx + bw + 4, by);
      ctx.textBaseline = 'bottom';
      ctx.fillText(sMin.toFixed(2), bx + bw + 4, by + bh);
      ctx.save();
      ctx.translate(bx + bw + 36, by + bh / 2);
      ctx.rotate(-Math.PI / 2);
      ctx.textAlign = 'center';
      ctx.textBaseline = 'bottom';
      ctx.font = "800 14.5px 'Plus Jakarta Sans', sans-serif";
      ctx.fillText('Sharpe (Random)', 0, 0);
      ctx.restore();
    }
  }

  function drawSingleStocks(ctx, g, rankFilter, selectedTicker, showLabels) {
    const rankSpec = {
      1: { mk: '*', r: 7.5, col: '#ffd700' },
      2: { mk: 's', r: 5.2, col: '#ff7f0e' },
      3: { mk: '^', r: 5.2, col: '#2ca02c' },
      4: { mk: 'o', r: 4.4, col: '#9467bd' }
    };
    g.clip();
    D.assets.forEach((a, idx) => {
      const rk = a.rank >= 4 ? 4 : a.rank;
      const match = rankFilter === 'all' || String(rk) === String(rankFilter);
      const sp = rankSpec[rk];
      const cx = g.tx(a.vol), cy = g.ty(a.ret);
      ctx.globalAlpha = match ? 1.0 : 0.16;
      const isSel = selectedTicker === a.ticker;
      if (isSel) {
        ctx.save();
        ctx.strokeStyle = '#002855';
        ctx.lineWidth = 2.6;
        ctx.beginPath(); ctx.arc(cx, cy, sp.r + 5, 0, Math.PI * 2); ctx.stroke();
        ctx.restore();
      }
      drawMarker(ctx, sp.mk, cx, cy, isSel ? sp.r + 1.8 : sp.r, sp.col, '#111111', 1.3);
      if (showLabels && match) {
        ctx.fillStyle = '#0F172A';
        ctx.font = (a.rank === 1 || isSel ? '800 ' : '600 ') + "10px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        const dy = idx % 2 === 0 ? -8 : 9;
        ctx.fillText(a.ticker, cx + 7, cy + dy);
      }
    });
    ctx.globalAlpha = 1.0;
    g.unclip();
  }

  /* ==========================================================================
     SLIDE 18: Single-Stock Pareto & 50k Dirichlet Random Cloud
     ========================================================================== */
  (function initSlide18() {
    const cv = $('#cv-s18');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    let showCloud = true;
    let showSlsqp = true;
    let rankFilter = 'all';
    let selected = D.assets.find(a => a.ticker === 'AZN.L') || D.assets[0];
    let ent = null;

    function updateInspector(a) {
      if (!a) return;
      const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
      set('s18-tk', a.ticker + ' (' + a.company + ')');
      set('s18-rk', 'Pareto Rank ' + a.rank + (a.rank === 1 ? ' (Non-Dominated)' : ''));
      set('s18-iv', a.vol.toFixed(2) + '%');
      set('s18-pi', a.pi.toFixed(2) + '% \u2192 ' + a.ret.toFixed(2) + '%');
      set('s18-wmin', a.wMinVar.toFixed(2) + '%');
      set('s18-wmax', a.wMaxSR.toFixed(2) + '%');
    }

    function draw() {
      if (!ent || !ent.w) return;
      const pad = { l: 74, r: showCloud ? 74 : 20, t: 16, b: 54 };
      const g = createPlotBox(ctx, ent.w, ent.h, ent.dpr, pad, [11, 46], [-2, 13.5],
        'Implied Volatility Risk (%)', 'BSL Posterior Return (%)');

      if (showCloud) drawRandomCloud(ctx, g, true, ent.w, pad);

      if (showSlsqp) {
        g.clip();
        ctx.strokeStyle = '#111111';
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        D.slsqp.forEach((p, i) => {
          const px = g.tx(p[0]), py = g.ty(p[1]);
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        });
        ctx.stroke();
        g.unclip();
      }

      drawSingleStocks(ctx, g, rankFilter, selected ? selected.ticker : null, true);
      ent.lastG = g;
      g.done();
    }

    ent = setupCanvas(cv, draw);
    updateInspector(selected);

    $$('[data-s18-rank]').forEach(btn => {
      btn.addEventListener('click', () => {
        rankFilter = btn.dataset.s18Rank;
        $$('[data-s18-rank]').forEach(b => b.classList.toggle('is-active', b === btn));
        draw();
      });
    });
    const btnCloud = $('#s18-toggle-cloud');
    if (btnCloud) btnCloud.addEventListener('click', () => {
      showCloud = !showCloud;
      btnCloud.classList.toggle('is-active', showCloud);
      draw();
    });
    const btnSlsqp = $('#s18-toggle-slsqp');
    if (btnSlsqp) btnSlsqp.addEventListener('click', () => {
      showSlsqp = !showSlsqp;
      btnSlsqp.classList.toggle('is-active', showSlsqp);
      draw();
    });

    function hitStock(ev) {
      if (!ent.lastG) return null;
      const pos = canvasPos(cv, ev);
      const px = pos.x / ent.dpr, py = pos.y / ent.dpr;
      let best = null, bestD = 18;
      D.assets.forEach(a => {
        const dx = ent.lastG.tx(a.vol) - px, dy = ent.lastG.ty(a.ret) - py;
        const dist = Math.hypot(dx, dy);
        if (dist < bestD) { bestD = dist; best = a; }
      });
      return best;
    }

    cv.addEventListener('mousemove', ev => {
      const a = hitStock(ev);
      if (a) {
        showTip(ev, [
          a.ticker + ' \u2014 ' + a.company + ' (Rank ' + a.rank + ')',
          'Implied Volatility \u03c3_IV: ' + a.vol.toFixed(2) + '%',
          'Prior \u03c0_IV \u2192 Posterior \u03bc_BSL: ' + a.pi.toFixed(2) + '% \u2192 ' + a.ret.toFixed(2) + '%',
          'SLSQP Min-Var: ' + a.wMinVar.toFixed(2) + '%  |  Max-SR: ' + a.wMaxSR.toFixed(2) + '%'
        ]);
      } else {
        hideTip();
      }
    });
    cv.addEventListener('mouseleave', hideTip);
    cv.addEventListener('click', ev => {
      const a = hitStock(ev);
      if (a) { selected = a; updateInspector(a); draw(); }
    });
  })();

  /* ==========================================================================
     SLIDE 19: 9 Metaheuristic Pareto Fronts vs Exact SLSQP + Box Zoom
     ========================================================================== */
  (function initSlide19() {
    const cv = $('#cv-s19');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    const algos = Object.keys(D.pareto9);
    const active = new Set(['SLSQP'].concat(algos));
    let showCloud = true;
    let showStocks = true;
    const defaultX = [11.5, 45.5], defaultY = [1.5, 12.8];
    let xRange = defaultX.slice(), yRange = defaultY.slice();
    let dragStart = null, dragCur = null;
    let ent = null;

    const chipHost = $('#s19-chips');
    function syncChips() {
      $$('.ic-chip', chipHost).forEach(ch => {
        ch.classList.toggle('is-off', !active.has(ch.dataset.algo));
      });
    }

    if (chipHost) {
      ['SLSQP'].concat(algos).forEach(name => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'ic-chip';
        btn.dataset.algo = name;
        const sw = document.createElement('span');
        sw.className = 'ic-swatch';
        sw.style.background = name === 'SLSQP' ? '#111111' : D.compareStyles[name].color;
        const tx = document.createElement('span');
        tx.textContent = name;
        btn.appendChild(sw);
        btn.appendChild(tx);
        btn.addEventListener('click', () => {
          if (active.has(name)) active.delete(name); else active.add(name);
          syncChips();
          draw();
        });
        chipHost.appendChild(btn);
      });
    }

    $$('[data-s19-preset]').forEach(btn => {
      btn.addEventListener('click', () => {
        const p = btn.dataset.s19Preset;
        active.clear();
        if (p === 'all') { active.add('SLSQP'); algos.forEach(a => active.add(a)); }
        else if (p === 'mobpbo') { active.add('SLSQP'); active.add('MO-BPBO'); }
        else if (p === 'top') { ['SLSQP', 'MO-BPBO', 'NSGA-II', 'MOEA/D', 'MO-BCO', 'MO-CGO'].forEach(a => active.add(a)); }
        else if (p === 'stagnant') { ['SLSQP', 'MO-BPBO', 'MO-CCO', 'MOPSO', 'MO-DRA'].forEach(a => active.add(a)); }
        else if (p === 'reset') {
          active.add('SLSQP'); algos.forEach(a => active.add(a));
          xRange = defaultX.slice(); yRange = defaultY.slice();
        }
        syncChips();
        draw();
      });
    });

    const btnCloud = $('#s19-cloud');
    if (btnCloud) btnCloud.addEventListener('click', () => { showCloud = !showCloud; btnCloud.classList.toggle('is-active', showCloud); draw(); });
    const btnStocks = $('#s19-stocks');
    if (btnStocks) btnStocks.addEventListener('click', () => { showStocks = !showStocks; btnStocks.classList.toggle('is-active', showStocks); draw(); });

    function draw() {
      if (!ent || !ent.w) return;
      const pad = { l: 74, r: showCloud ? 74 : 20, t: 16, b: 54 };
      const g = createPlotBox(ctx, ent.w, ent.h, ent.dpr, pad, xRange, yRange,
        'Implied Volatility Risk (%)', 'BSL Expected Return (%)');

      if (showCloud) drawRandomCloud(ctx, g, true, ent.w, pad);

      g.clip();
      if (active.has('SLSQP')) {
        ctx.strokeStyle = '#111111';
        ctx.lineWidth = 2.8;
        ctx.setLineDash([]);
        ctx.beginPath();
        D.slsqp.forEach((p, i) => {
          const px = g.tx(p[0]), py = g.ty(p[1]);
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        });
        ctx.stroke();
      }

      algos.forEach(name => {
        if (!active.has(name)) return;
        const st = D.compareStyles[name];
        const pts = D.pareto9[name];
        const isProp = name === 'MO-BPBO';
        ctx.strokeStyle = st.color;
        ctx.lineWidth = isProp ? 2.8 : 1.9;
        applyDash(ctx, st.ls);
        ctx.beginPath();
        pts.forEach((p, i) => {
          const px = g.tx(p[0]), py = g.ty(p[1]);
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        });
        ctx.stroke();
        ctx.setLineDash([]);
        const step = Math.max(1, Math.floor(pts.length / 8));
        for (let i = 0; i < pts.length; i += step) {
          drawMarker(ctx, st.marker, g.tx(pts[i][0]), g.ty(pts[i][1]), isProp ? 5.6 : 4.2, st.color, '#111111', 1.0);
        }
      });
      g.unclip();

      if (showStocks) drawSingleStocks(ctx, g, 'all', null, false);

      if (dragStart && dragCur) {
        ctx.save();
        ctx.fillStyle = 'rgba(0, 98, 155, 0.14)';
        ctx.strokeStyle = '#00629B';
        ctx.lineWidth = 1.6;
        ctx.setLineDash([5, 4]);
        const rx = Math.min(dragStart.x, dragCur.x), ry = Math.min(dragStart.y, dragCur.y);
        const rw = Math.abs(dragCur.x - dragStart.x), rh = Math.abs(dragCur.y - dragStart.y);
        ctx.fillRect(rx, ry, rw, rh);
        ctx.strokeRect(rx, ry, rw, rh);
        ctx.restore();
      }

      ent.lastG = g;
      g.done();
    }

    ent = setupCanvas(cv, draw);

    cv.addEventListener('mousedown', ev => {
      if (!ent.lastG) return;
      const p = canvasPos(cv, ev);
      dragStart = { x: p.x / ent.dpr, y: p.y / ent.dpr };
      dragCur = null;
    });
    cv.addEventListener('mousemove', ev => {
      if (!ent.lastG) return;
      const p = canvasPos(cv, ev);
      const px = p.x / ent.dpr, py = p.y / ent.dpr;
      if (dragStart) {
        dragCur = { x: px, y: py };
        draw();
        return;
      }
      let best = null, bestD = 14;
      algos.forEach(name => {
        if (!active.has(name)) return;
        D.pareto9[name].forEach(pt => {
          const d = Math.hypot(ent.lastG.tx(pt[0]) - px, ent.lastG.ty(pt[1]) - py);
          if (d < bestD) { bestD = d; best = { name: name, pt: pt }; }
        });
      });
      if (active.has('SLSQP')) {
        D.slsqp.forEach(pt => {
          const d = Math.hypot(ent.lastG.tx(pt[0]) - px, ent.lastG.ty(pt[1]) - py);
          if (d < bestD) { bestD = d; best = { name: 'Exact SLSQP', pt: pt }; }
        });
      }
      if (best) {
        showTip(ev, [
          best.name + ' Pareto Solution',
          'Volatility \u03c3: ' + best.pt[0].toFixed(2) + '%',
          'Expected Return \u03bc_BSL: ' + best.pt[1].toFixed(2) + '%',
          'Sharpe Ratio: ' + best.pt[2].toFixed(4)
        ]);
      } else hideTip();
    });
    window.addEventListener('mouseup', () => {
      if (dragStart && dragCur && ent.lastG) {
        const rw = Math.abs(dragCur.x - dragStart.x), rh = Math.abs(dragCur.y - dragStart.y);
        if (rw > 18 && rh > 18) {
          const x0 = ent.lastG.ix(Math.min(dragStart.x, dragCur.x));
          const x1 = ent.lastG.ix(Math.max(dragStart.x, dragCur.x));
          const y0 = ent.lastG.iy(Math.max(dragStart.y, dragCur.y));
          const y1 = ent.lastG.iy(Math.min(dragStart.y, dragCur.y));
          xRange = [x0, x1];
          yRange = [y0, y1];
        }
      }
      if (dragStart) { dragStart = null; dragCur = null; draw(); }
    });
    cv.addEventListener('dblclick', () => {
      xRange = defaultX.slice(); yRange = defaultY.slice(); draw();
    });
    cv.addEventListener('mouseleave', hideTip);
  })();

  /* ==========================================================================
     SLIDE 20: 30-Run Convergence (Best SR & HV + Std Band + Scrubber) & Boxplots
     ========================================================================== */
  (function initSlide20() {
    const cv = $('#cv-s20');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    const algos = Object.keys(D.bench30Styles).sort();
    const active = new Set(algos);
    let mode = 'bestSharpe'; // bestSharpe | hypervolume | IGD | Spacing
    let showBand = false;
    let scrubGen = null;
    let ent = null;

    const chipHost = $('#s20-chips');
    if (chipHost) {
      algos.forEach(name => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'ic-chip';
        const sw = document.createElement('span');
        sw.className = 'ic-swatch';
        sw.style.background = D.bench30Styles[name].color;
        const tx = document.createElement('span');
        tx.textContent = name;
        btn.appendChild(sw); btn.appendChild(tx);
        btn.addEventListener('click', () => {
          if (active.has(name)) active.delete(name); else active.add(name);
          btn.classList.toggle('is-off', !active.has(name));
          draw();
        });
        chipHost.appendChild(btn);
      });
    }

    const slider = $('#s20-gen-slider');
    const genLbl = $('#s20-gen-lbl');

    $$('[data-s20-mode]').forEach(btn => {
      btn.addEventListener('click', () => {
        mode = btn.dataset.s20Mode;
        $$('[data-s20-mode]').forEach(b => b.classList.toggle('is-active', b === btn));
        const isConv = mode === 'bestSharpe' || mode === 'hypervolume';
        if (slider && slider.parentElement) slider.parentElement.style.display = isConv ? '' : 'none';
        draw();
      });
    });

    if (slider) {
      slider.addEventListener('input', () => {
        scrubGen = parseInt(slider.value, 10);
        if (genLbl) genLbl.textContent = 'Gen ' + scrubGen;
        draw();
      });
    }

    function drawBoxView() {
      const mKey = mode;
      const boxMap = D.runs30Box[mKey];
      const activeList = algos.filter(a => active.has(a));
      let yMax = 0;
      activeList.forEach(a => { yMax = Math.max(yMax, boxMap[a].wHi); });
      yMax = yMax <= 0 ? 1 : yMax * 1.12;
      const yLbl = mKey === 'IGD' ? '30-Run Final IGD (\u2193 Lower is Better)' : '30-Run Schott Spacing (\u2193 Lower is Better)';
      const pad = { l: 98, r: 22, t: 18, b: 54 };
      const g = createPlotBox(ctx, ent.w, ent.h, ent.dpr, pad, [0.4, activeList.length + 0.6], [0, yMax],
        'Competing Multi-Objective Algorithms (30 Independent Seeds)', yLbl);

      // Overwrite x-axis labels with algorithm names
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(pad.l, pad.t + g.ph + 2, g.pw, 22);
      activeList.forEach((a, idx) => {
        const cx = g.tx(idx + 1);
        const b = boxMap[a];
        const col = D.bench30Styles[a].color;
        const bw = Math.min(38, (g.pw / Math.max(1, activeList.length)) * 0.52);

        ctx.strokeStyle = '#1E293B';
        ctx.lineWidth = 1.4;
        ctx.beginPath();
        ctx.moveTo(cx, g.ty(b.wLo)); ctx.lineTo(cx, g.ty(b.wHi));
        ctx.moveTo(cx - bw * 0.35, g.ty(b.wLo)); ctx.lineTo(cx + bw * 0.35, g.ty(b.wLo));
        ctx.moveTo(cx - bw * 0.35, g.ty(b.wHi)); ctx.lineTo(cx + bw * 0.35, g.ty(b.wHi));
        ctx.stroke();

        const yQ3 = g.ty(b.q3), yQ1 = g.ty(b.q1);
        ctx.fillStyle = col;
        ctx.globalAlpha = 0.72;
        ctx.fillRect(cx - bw / 2, yQ3, bw, Math.max(2, yQ1 - yQ3));
        ctx.globalAlpha = 1.0;
        ctx.strokeStyle = '#111111';
        ctx.strokeRect(cx - bw / 2, yQ3, bw, Math.max(2, yQ1 - yQ3));

        ctx.strokeStyle = '#111111';
        ctx.lineWidth = 2.4;
        ctx.beginPath();
        ctx.moveTo(cx - bw / 2, g.ty(b.med)); ctx.lineTo(cx + bw / 2, g.ty(b.med));
        ctx.stroke();

        ctx.fillStyle = a === 'MO-BPBO' ? '#d62728' : '#0F172A';
        ctx.font = (a === 'MO-BPBO' ? '800 ' : '700 ') + "14px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = 'center';
        ctx.textBaseline = 'top';
        ctx.fillText(a, cx, pad.t + g.ph + 6);
      });
      ent.lastBoxList = activeList;
      ent.lastG = g;
      g.done();
    }

    function draw() {
      if (!ent || !ent.w) return;
      if (mode === 'IGD' || mode === 'Spacing') { drawBoxView(); return; }

      const gens = D.conv30.gens;
      const series = D.conv30[mode];
      let yMin = 999, yMax = -999;
      algos.forEach(a => {
        if (!active.has(a)) return;
        const m = series[a].mean, s = series[a].std;
        for (let i = 0; i < m.length; i++) {
          const lo = showBand ? m[i] - s[i] : m[i];
          const hi = showBand ? m[i] + s[i] : m[i];
          if (lo < yMin) yMin = lo;
          if (hi > yMax) yMax = hi;
        }
      });
      if (yMin > yMax) { yMin = 0; yMax = 1; }
      const padY = (yMax - yMin) * 0.08 || 0.002;
      const pad = { l: 98, r: 22, t: 16, b: 54 };
      const yLbl = mode === 'bestSharpe' ? 'Best Sharpe Ratio' : 'Hypervolume';
      const g = createPlotBox(ctx, ent.w, ent.h, ent.dpr, pad, [-45, 1045], [Math.max(0, yMin - padY), yMax + padY],
        'Iteration', yLbl, { xTicks: [0, 200, 400, 600, 800, 1000] });

      g.clip();
      if (showBand) {
        algos.forEach(a => {
          if (!active.has(a)) return;
          const st = D.bench30Styles[a];
          const m = series[a].mean, s = series[a].std;
          ctx.fillStyle = st.color;
          ctx.globalAlpha = a === 'MO-BPBO' ? 0.20 : 0.10;
          ctx.beginPath();
          for (let i = 0; i < gens.length; i++) {
            const px = g.tx(gens[i]), py = g.ty(m[i] + s[i]);
            if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
          }
          for (let i = gens.length - 1; i >= 0; i--) {
            ctx.lineTo(g.tx(gens[i]), g.ty(m[i] - s[i]));
          }
          ctx.closePath();
          ctx.fill();
        });
        ctx.globalAlpha = 1.0;
      }

      algos.forEach((a, aIdx) => {
        if (!active.has(a)) return;
        const st = D.bench30Styles[a];
        const m = series[a].mean;
        const isProp = a === 'MO-BPBO';
        ctx.strokeStyle = st.color;
        ctx.lineWidth = isProp ? 3.2 : 1.8;
        applyDash(ctx, isProp ? 'solid' : 'dash');
        ctx.beginPath();
        for (let i = 0; i < gens.length; i++) {
          const px = g.tx(gens[i]), py = g.ty(m[i]);
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        }
        ctx.stroke();
        ctx.setLineDash([]);
        for (let i = aIdx * 2; i < gens.length; i += 14) {
          drawMarker(ctx, st.marker, g.tx(gens[i]), g.ty(m[i]), isProp ? 9.5 : 6.8, st.color, '#111111', 1.3);
        }
      });

      if (scrubGen !== null) {
        const sx = g.tx(scrubGen);
        ctx.strokeStyle = '#002855';
        ctx.lineWidth = 1.6;
        ctx.setLineDash([4, 4]);
        ctx.beginPath(); ctx.moveTo(sx, g.py0); ctx.lineTo(sx, g.py0 + g.ph); ctx.stroke();
        ctx.setLineDash([]);
      }
      g.unclip();
      ent.lastG = g;
      g.done();
    }

    ent = setupCanvas(cv, draw);
  })();

  /* ==========================================================================
     SLIDE 21: Interactive Sortable 30-Run Multi-Metric Table + Wilcoxon/A12
     ========================================================================== */
  (function initSlide21() {
    const tbody = $('#s21-tbody');
    if (!tbody) return;
    let sortKey = 'final_SR';
    const btnStats = $('#s21-toggle-stats');
    const simpleMode = !!(btnStats && btnStats.dataset.simple === '1');
    let showStats = true;
    const higherBetter = { final_SR: true, final_HV: true, IGD: false, Spacing: false, runtime_sec: false };
    const algos = Object.keys(D.bench30Styles).sort();

    function fmtMetric(mKey, mean, std) {
      if (mKey === 'final_SR') return mean.toFixed(4) + ' \u00b1 ' + std.toFixed(4);
      if (mKey === 'final_HV') return mean.toFixed(6) + ' \u00b1 ' + std.toFixed(6);
      if (mKey === 'runtime_sec') return mean.toFixed(2) + ' \u00b1 ' + std.toFixed(2);
      return mean.toFixed(5) + ' \u00b1 ' + std.toFixed(5);
    }

    function renderTable() {
      const hb = higherBetter[sortKey];
      const sorted = algos.slice().sort((a, b) => {
        const va = D.runs30Box[sortKey][a].mean;
        const vb = D.runs30Box[sortKey][b].mean;
        return hb ? vb - va : va - vb;
      });

      tbody.textContent = '';
      sorted.forEach((algo, rIdx) => {
        const tr = document.createElement('tr');
        if (algo === 'MO-BPBO') tr.className = 'hl-row';

        const tdRank = document.createElement('td');
        tdRank.textContent = '#' + (rIdx + 1);
        tdRank.style.fontWeight = '800';
        tr.appendChild(tdRank);

        const tdName = document.createElement('td');
        const dot = document.createElement('span');
        dot.className = 'ic-swatch';
        dot.style.background = D.bench30Styles[algo].color;
        dot.style.marginRight = '7px';
        tdName.appendChild(dot);
        const nm = document.createElement('span');
        nm.textContent = algo === 'MO-BPBO' ? 'MO-BPBO (Proposed)' : algo;
        tdName.appendChild(nm);
        tr.appendChild(tdName);

        ['final_SR', 'final_HV', 'IGD', 'Spacing', 'runtime_sec'].forEach(mKey => {
          const td = document.createElement('td');
          td.className = 'num';
          const b = D.runs30Box[mKey][algo];
          const main = document.createElement('div');
          main.textContent = fmtMetric(mKey, b.mean, b.std);
          td.appendChild(main);

          if (showStats && algo !== 'MO-BPBO') {
            const st = D.vsMobpbo[mKey][algo];
            if (st) {
              const sub = document.createElement('div');
              sub.className = 'ic-stat-sub ' + (!st.sig ? 'tie' : st.a12 >= 0.5 ? 'win' : 'loss');
              if (simpleMode) {
                sub.textContent = !st.sig ? 'MO-BPBO Tie' : st.a12 > 0.5 ? 'MO-BPBO Win' : 'MO-BPBO Lose';
              } else {
                const pStr = st.pHolm < 0.001 ? st.pHolm.toExponential(1) : st.pHolm.toFixed(3);
                const tag = !st.sig ? '\u2248 Tie' : st.a12 > 0.5 ? 'MO-BPBO Win' : 'Baseline Win';
                sub.textContent = tag + ' | p=' + pStr + ' | \u00c2\u2081\u2082=' + st.a12.toFixed(2);
              }
              td.appendChild(sub);
            }
          }
          tr.appendChild(td);
        });
        tbody.appendChild(tr);
      });

      $$('[data-s21-sort]').forEach(th => {
        th.classList.toggle('is-sorted', th.dataset.s21Sort === sortKey);
      });
    }

    $$('[data-s21-sort]').forEach(th => {
      th.addEventListener('click', () => {
        sortKey = th.dataset.s21Sort;
        renderTable();
      });
    });

    if (btnStats) {
      btnStats.addEventListener('click', () => {
        showStats = !showStats;
        btnStats.classList.toggle('is-active', showStats);
        renderTable();
      });
    }
    renderTable();
  })();

  /* ==========================================================================
     SLIDE 22: Friedman Average Ranks Heatmap (Exact YlOrRd_r Colormap)
     ========================================================================== */
  (function initSlide22() {
    const cv = $('#cv-s22');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    const F = D.friedman;
    let selectedRow = 0;
    let ent = null;

    function updateVerdict(algo) {
      const box = $('#s22-verdict');
      if (!box) return;
      if (algo === 'MO-BPBO') {
        const simpleVerdict = !!($('#s21-toggle-stats') && $('#s21-toggle-stats').dataset.simple === '1');
        box.textContent = 'Selected: MO-BPBO (#1 Combined Overall Average Rank = ' + F.matrix[F.algos.indexOf('MO-BPBO')][10].toFixed(2) + ' across all 10 Mean & Std criteria).' + (simpleVerdict ? '' : ' Click any competing row to inspect pairwise Holm\u2013Wilcoxon & Vargha\u2013Delaney \u00c2\u2081\u2082 tests.');
        return;
      }
      const parts = [];
      [['final_SR', 'SR'], ['final_HV', 'HV'], ['IGD', 'IGD'], ['Spacing', 'SP'], ['runtime_sec', 'Time']].forEach(pair => {
        const st = D.vsMobpbo[pair[0]][algo];
        if (st) {
          const v = !st.sig ? 'Tie' : st.a12 > 0.5 ? 'MO-BPBO Wins' : algo + ' Wins';
          parts.push(pair[1] + ': ' + v + ' (\u00c2\u2081\u2082=' + st.a12.toFixed(2) + ', p_Holm=' + (st.pHolm < 0.001 ? st.pHolm.toExponential(1) : st.pHolm.toFixed(3)) + ')');
        }
      });
      box.textContent = 'MO-BPBO vs ' + algo + ' \u2192  ' + parts.join('   |   ');
    }

    function draw() {
      if (!ent || !ent.w) return;
      ctx.save();
      ctx.scale(ent.dpr, ent.dpr);
      ctx.clearRect(0, 0, ent.w, ent.h);
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(0, 0, ent.w, ent.h);

      const padL = 94, padR = 54, padT = 36, padB = 14;
      const gw = ent.w - padL - padR, gh = ent.h - padT - padB;
      const nR = F.algos.length, nC = F.cols.length;
      const cw = gw / nC, ch = gh / nR;

      // Column headers
      ctx.fillStyle = '#0B2545';
      ctx.font = "800 11.5px 'Plus Jakarta Sans', sans-serif";
      ctx.textAlign = 'center';
      ctx.textBaseline = 'bottom';
      F.cols.forEach((cName, j) => {
        const parts = cName.split(' ');
        ctx.fillText(parts[0], padL + j * cw + cw / 2, padT - 16);
        ctx.fillText(parts[1] || '', padL + j * cw + cw / 2, padT - 3);
      });

      // Cells
      for (let i = 0; i < nR; i++) {
        const algo = F.algos[i];
        ctx.fillStyle = algo === 'MO-BPBO' ? '#d62728' : '#0F172A';
        ctx.font = (algo === 'MO-BPBO' || i === selectedRow ? '800 ' : '700 ') + "12.5px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = 'right';
        ctx.textBaseline = 'middle';
        ctx.fillText(algo, padL - 10, padT + i * ch + ch / 2);

        for (let j = 0; j < nC; j++) {
          const val = F.matrix[i][j];
          const t = (val - 1.0) / 8.0;
          ctx.fillStyle = cmapYlOrRdR(t);
          ctx.fillRect(padL + j * cw, padT + i * ch, cw, ch);
          ctx.strokeStyle = '#0F172A';
          ctx.lineWidth = 0.9;
          ctx.strokeRect(padL + j * cw, padT + i * ch, cw, ch);

          ctx.fillStyle = val <= 3.8 ? '#FFFFFF' : '#111111';
          ctx.font = "800 16px 'Plus Jakarta Sans', sans-serif";
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(val.toFixed(1), padL + j * cw + cw / 2, padT + i * ch + ch / 2);
        }
        if (i === selectedRow) {
          ctx.strokeStyle = '#002855';
          ctx.lineWidth = 3;
          ctx.strokeRect(padL, padT + i * ch, gw, ch);
        }
      }

      // Thick divider before Overall Avg
      ctx.strokeStyle = '#000000';
      ctx.lineWidth = 2.8;
      ctx.beginPath();
      ctx.moveTo(padL + (nC - 1) * cw, padT);
      ctx.lineTo(padL + (nC - 1) * cw, padT + gh);
      ctx.stroke();

      // Colorbar (1 best dark red -> 9 pale yellow)
      const bx = ent.w - padR + 12, by = padT, bw = 12, bh = gh;
      for (let k = 0; k < 48; k++) {
        const u = k / 47;
        ctx.fillStyle = cmapYlOrRdR(u);
        ctx.fillRect(bx, by + u * bh, bw, bh / 47 + 1);
      }
      ctx.strokeStyle = '#1E293B';
      ctx.lineWidth = 1;
      ctx.strokeRect(bx, by, bw, bh);
      ctx.fillStyle = '#1E293B';
      ctx.font = "700 10.5px 'Plus Jakarta Sans', sans-serif";
      ctx.textAlign = 'left';
      ctx.textBaseline = 'top'; ctx.fillText('1.0 (Best)', bx + bw + 4, by);
      ctx.textBaseline = 'bottom'; ctx.fillText('9.0', bx + bw + 4, by + bh);

      ent.geom = { padL, padT, cw, ch, nR, nC };
      ctx.restore();
    }

    ent = setupCanvas(cv, draw);
    updateVerdict(F.algos[0]);

    function hitCell(ev) {
      if (!ent.geom) return null;
      const p = canvasPos(cv, ev);
      const px = p.x / ent.dpr, py = p.y / ent.dpr;
      const j = Math.floor((px - ent.geom.padL) / ent.geom.cw);
      const i = Math.floor((py - ent.geom.padT) / ent.geom.ch);
      if (i >= 0 && i < ent.geom.nR && j >= 0 && j < ent.geom.nC) return { i, j };
      return null;
    }

    cv.addEventListener('mousemove', ev => {
      const c = hitCell(ev);
      if (c) {
        const algo = F.algos[c.i], colName = F.cols[c.j], val = F.matrix[c.i][c.j];
        showTip(ev, [
          algo + ' \u2014 ' + colName,
          'Friedman Rank: ' + val.toFixed(2) + ' / 9.00 (Lower is Better)',
          'Overall Combined Rank: ' + F.matrix[c.i][10].toFixed(2)
        ]);
      } else hideTip();
    });
    cv.addEventListener('mouseleave', hideTip);
    cv.addEventListener('click', ev => {
      const c = hitCell(ev);
      if (c) {
        selectedRow = c.i;
        updateVerdict(F.algos[c.i]);
        draw();
      }
    });
  })();

  /* ==========================================================================
     SLIDE 23: Nemenyi Critical Difference (CD = 2.193) Interactive 5-Metric Explorer
     ========================================================================== */
  (function initSlide23() {
    const cv = $('#cv-s23');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    let metric = 'final_SR';
    let hoverAlgo = null;
    let ent = null;

    function computeCliques(items, cd) {
      const n = items.length;
      const raw = [];
      for (let i = 0; i < n; i++) {
        let j = i;
        while (j + 1 < n && items[j + 1].rank - items[i].rank <= cd + 1e-9) j++;
        if (j > i) raw.push([i, j]);
      }
      // Keep only maximal cliques
      return raw.filter((c, idx) => !raw.some((o, oIdx) => oIdx !== idx && o[0] <= c[0] && o[1] >= c[1]));
    }

    function draw() {
      if (!ent || !ent.w) return;
      ctx.save();
      ctx.scale(ent.dpr, ent.dpr);
      ctx.clearRect(0, 0, ent.w, ent.h);
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(0, 0, ent.w, ent.h);

      const M = D.friedman.byMetric[metric];
      const items = M.items;
      const cd = M.cd;
      const k = items.length;
      const padL = 175, padR = 175, yAxis = 84;
      const aw = Math.max(120, ent.w - padL - padR);
      const rx = r => padL + ((r - 1) / (k - 1)) * aw;

      // Top Friedman header badge
      ctx.fillStyle = '#002855';
      ctx.font = "800 13.5px 'Plus Jakarta Sans', sans-serif";
      ctx.textAlign = 'left';
      ctx.textBaseline = 'top';
      ctx.fillText(M.label + '  \u00b7  Friedman \u03c7\u00b2 = ' + M.chi2.toFixed(2) + ' (p = ' + M.p.toExponential(2) + ')', 20, 12);

      // Nemenyi CD reference bar (Exact red #d62728 as in q1_statistical_analysis.py)
      const cdY = 46;
      const cdX0 = rx(1), cdX1 = rx(1 + cd);
      ctx.strokeStyle = '#d62728';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(cdX0, cdY); ctx.lineTo(cdX1, cdY);
      ctx.moveTo(cdX0, cdY - 6); ctx.lineTo(cdX0, cdY + 6);
      ctx.moveTo(cdX1, cdY - 6); ctx.lineTo(cdX1, cdY + 6);
      ctx.stroke();
      ctx.fillStyle = '#d62728';
      ctx.font = "800 12.5px 'Plus Jakarta Sans', sans-serif";
      ctx.textAlign = 'center';
      ctx.textBaseline = 'bottom';
      ctx.fillText('Nemenyi CD = ' + cd.toFixed(3) + ' (\u03b1 = 0.05)', (cdX0 + cdX1) / 2, cdY - 5);

      // Hover +-CD equivalence band
      if (hoverAlgo) {
        const hItem = items.find(it => it.algo === hoverAlgo);
        if (hItem) {
          const hx0 = rx(Math.max(1, hItem.rank - cd));
          const hx1 = rx(Math.min(k, hItem.rank + cd));
          ctx.fillStyle = 'rgba(214, 39, 40, 0.09)';
          ctx.fillRect(hx0, yAxis - 16, hx1 - hx0, ent.h - yAxis);
        }
      }

      // Main rank axis 1..9
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(rx(1), yAxis); ctx.lineTo(rx(k), yAxis); ctx.stroke();
      for (let r = 1; r <= k; r++) {
        const x = rx(r);
        ctx.beginPath(); ctx.moveTo(x, yAxis - 7); ctx.lineTo(x, yAxis + 7); ctx.stroke();
        ctx.fillStyle = '#111111';
        ctx.font = "800 13px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = 'center';
        ctx.textBaseline = 'bottom';
        ctx.fillText(String(r), x, yAxis - 10);
      }

      // Maximal non-significant cliques (thick horizontal bars below axis)
      const cliques = computeCliques(items, cd);
      cliques.forEach((cl, cIdx) => {
        const cy = yAxis + 22 + cIdx * 13;
        const x0 = rx(items[cl[0]].rank) - 3;
        const x1 = rx(items[cl[1]].rank) + 3;
        ctx.strokeStyle = '#1E293B';
        ctx.lineWidth = 4.5;
        ctx.lineCap = 'round';
        ctx.beginPath(); ctx.moveTo(x0, cy); ctx.lineTo(x1, cy); ctx.stroke();
        ctx.lineCap = 'butt';
      });

      // Left (top half ranks) & Right (bottom half ranks) leader lines
      const mid = Math.ceil(k / 2);
      const baseTop = yAxis + 32 + cliques.length * 14;
      const stepY = Math.min(42, (ent.h - baseTop - 22) / Math.max(1, mid));
      const hitBoxes = [];

      items.forEach((it, idx) => {
        const isLeft = idx < mid;
        const posI = isLeft ? idx : (k - 1 - idx);
        const yLvl = baseTop + posI * stepY;
        const xPt = rx(it.rank);
        const isProp = it.algo === 'MO-BPBO';
        const isHov = hoverAlgo === it.algo;
        let eqToHov = true;
        if (hoverAlgo) {
          const hIt = items.find(x => x.algo === hoverAlgo);
          if (hIt) eqToHov = Math.abs(hIt.rank - it.rank) <= cd + 1e-9;
        }

        ctx.globalAlpha = hoverAlgo && !eqToHov ? 0.25 : 1.0;
        const col = isProp ? '#d62728' : isHov ? '#00629B' : '#111111';
        ctx.strokeStyle = col;
        ctx.lineWidth = isProp || isHov ? 2.4 : 1.5;
        const xEnd = isLeft ? padL - 16 : ent.w - padR + 16;

        ctx.beginPath();
        ctx.moveTo(xPt, yAxis);
        ctx.lineTo(xPt, yLvl);
        ctx.lineTo(xEnd, yLvl);
        ctx.stroke();

        drawMarker(ctx, isProp ? '*' : 'o', xPt, yAxis, isProp ? 6.5 : 4.2, col, '#FFFFFF', 1.2);

        ctx.fillStyle = col;
        ctx.font = (isProp || isHov ? '800 ' : '700 ') + "13.5px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = isLeft ? 'right' : 'left';
        ctx.textBaseline = 'middle';
        const label = it.algo + ' (' + it.rank.toFixed(2) + ')';
        const lx = isLeft ? padL - 22 : ent.w - padR + 22;
        ctx.fillText(label, lx, yLvl);

        hitBoxes.push({
          algo: it.algo, item: it,
          x0: isLeft ? 10 : ent.w - padR + 8,
          x1: isLeft ? padL - 8 : ent.w - 10,
          y0: yLvl - 14, y1: yLvl + 14,
          ptX: xPt, ptY: yAxis
        });
      });
      ctx.globalAlpha = 1.0;
      ent.hits = hitBoxes;
      ctx.restore();
    }

    ent = setupCanvas(cv, draw);

    $$('[data-s23-metric]').forEach(btn => {
      btn.addEventListener('click', () => {
        metric = btn.dataset.s23Metric;
        $$('[data-s23-metric]').forEach(b => b.classList.toggle('is-active', b === btn));
        draw();
      });
    });

    cv.addEventListener('mousemove', ev => {
      if (!ent.hits) return;
      const p = canvasPos(cv, ev);
      const px = p.x / ent.dpr, py = p.y / ent.dpr;
      let found = null;
      ent.hits.forEach(h => {
        if ((px >= h.x0 && px <= h.x1 && py >= h.y0 && py <= h.y1) || Math.hypot(px - h.ptX, py - h.ptY) < 12) {
          found = h;
        }
      });
      const nextHov = found ? found.algo : null;
      if (nextHov !== hoverAlgo) { hoverAlgo = nextHov; draw(); }
      if (found) {
        const M = D.friedman.byMetric[metric];
        const eqList = M.items.filter(it => Math.abs(it.rank - found.item.rank) <= M.cd + 1e-9).map(it => it.algo);
        showTip(ev, [
          found.algo + ' \u2014 ' + M.label,
          'Friedman Average Rank: ' + found.item.rank.toFixed(3),
          '30-Run Mean \u00b1 Std: ' + found.item.mean + ' \u00b1 ' + found.item.std,
          'Nemenyi Clique (\u00b1' + M.cd.toFixed(2) + '): ' + eqList.join(', ')
        ]);
      } else hideTip();
    });
    cv.addEventListener('mouseleave', () => { hoverAlgo = null; hideTip(); draw(); });
  })();

  /* ==========================================================================
     SLIDE 24: Mean Best-SR Portfolio Weights Heatmap (10 Solvers x 22 Stocks)
     ========================================================================== */
  (function initSlide24() {
    const cv = $('#cv-s24');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    let coreOnly = false;
    let selRow = D.weights.labels.indexOf('MO-BPBO');
    let ent = null;

    function activeCols() {
      const cols = [];
      D.tickers.forEach((tk, j) => {
        let maxV = 0;
        D.weights.heatmap.forEach(r => { if (r[j] > maxV) maxV = r[j]; });
        if (!coreOnly || maxV >= 1.0) cols.push({ tk: tk, j: j });
      });
      return cols;
    }

    function draw() {
      if (!ent || !ent.w) return;
      ctx.save();
      ctx.scale(ent.dpr, ent.dpr);
      ctx.clearRect(0, 0, ent.w, ent.h);
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(0, 0, ent.w, ent.h);

      const cols = activeCols();
      const labels = D.weights.labels;
      const padL = 88, padR = 52, padT = 16, padB = 56;
      const gw = ent.w - padL - padR, gh = ent.h - padT - padB;
      const cw = gw / cols.length, ch = gh / labels.length;
      const vMax = 45.0;

      labels.forEach((lb, i) => {
        const isProp = lb === 'MO-BPBO' || lb === 'SLSQP';
        ctx.fillStyle = lb === 'MO-BPBO' ? '#d62728' : lb === 'SLSQP' ? '#002855' : '#1E293B';
        ctx.font = (isProp ? '800 ' : '700 ') + "12px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = 'right';
        ctx.textBaseline = 'middle';
        ctx.fillText(lb, padL - 8, padT + i * ch + ch / 2);

        cols.forEach((cObj, cIdx) => {
          const val = D.weights.heatmap[i][cObj.j];
          ctx.fillStyle = cmapYlOrRd(clamp(val / vMax, 0, 1));
          ctx.fillRect(padL + cIdx * cw, padT + i * ch, cw, ch);
          ctx.strokeStyle = 'rgba(15, 23, 42, 0.25)';
          ctx.lineWidth = 0.8;
          ctx.strokeRect(padL + cIdx * cw, padT + i * ch, cw, ch);

          const txt = val < 0.05 ? '0' : val.toFixed(1);
          ctx.fillStyle = val >= 22.0 ? '#FFFFFF' : '#111111';
          ctx.font = (val >= 1.0 ? '800 ' : '600 ') + (cols.length > 14 ? '13.5px' : '15.5px') + " 'Plus Jakarta Sans', sans-serif";
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(txt, padL + cIdx * cw + cw / 2, padT + i * ch + ch / 2);
        });

        if (i === selRow) {
          ctx.strokeStyle = '#002855';
          ctx.lineWidth = 2.6;
          ctx.strokeRect(padL, padT + i * ch, gw, ch);
        }
      });

      // Rotated ticker labels
      cols.forEach((cObj, cIdx) => {
        ctx.save();
        ctx.translate(padL + cIdx * cw + cw / 2, padT + gh + 8);
        ctx.rotate(-Math.PI / 4);
        ctx.fillStyle = '#0F172A';
        ctx.font = "800 11px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = 'right';
        ctx.textBaseline = 'middle';
        ctx.fillText(cObj.tk, 0, 0);
        ctx.restore();
      });

      // Colorbar
      const bx = ent.w - padR + 12, by = padT, bw = 11, bh = gh;
      for (let k = 0; k < 48; k++) {
        const u = k / 47;
        ctx.fillStyle = cmapYlOrRd(1 - u);
        ctx.fillRect(bx, by + u * bh, bw, bh / 47 + 1);
      }
      ctx.strokeStyle = '#1E293B';
      ctx.strokeRect(bx, by, bw, bh);
      ctx.fillStyle = '#1E293B';
      ctx.font = "700 10px 'Plus Jakarta Sans', sans-serif";
      ctx.textAlign = 'left';
      ctx.textBaseline = 'top'; ctx.fillText('45%+', bx + bw + 3, by);
      ctx.textBaseline = 'bottom'; ctx.fillText('0%', bx + bw + 3, by + bh);

      ent.geom = { padL, padT, cw, ch, cols, nR: labels.length };
      ctx.restore();
    }

    ent = setupCanvas(cv, draw);

    const btnCore = $('#s24-core');
    if (btnCore) btnCore.addEventListener('click', () => {
      coreOnly = !coreOnly;
      btnCore.classList.toggle('is-active', coreOnly);
      btnCore.textContent = coreOnly ? 'Showing Active Core (>=1%)' : 'Filter Active Stocks (>=1%)';
      draw();
    });

    cv.addEventListener('mousemove', ev => {
      if (!ent.geom) return;
      const p = canvasPos(cv, ev);
      const px = p.x / ent.dpr, py = p.y / ent.dpr;
      const cIdx = Math.floor((px - ent.geom.padL) / ent.geom.cw);
      const rIdx = Math.floor((py - ent.geom.padT) / ent.geom.ch);
      if (rIdx >= 0 && rIdx < ent.geom.nR && cIdx >= 0 && cIdx < ent.geom.cols.length) {
        const colObj = ent.geom.cols[cIdx];
        const solver = D.weights.labels[rIdx];
        const val = D.weights.heatmap[rIdx][colObj.j];
        const slsqpVal = D.weights.heatmap[D.weights.labels.indexOf('SLSQP')][colObj.j];
        const asset = D.assets[colObj.j];
        showTip(ev, [
          solver + ' \u2192 ' + asset.ticker + ' (' + asset.company + ')',
          'Mean Best-SR Weight: ' + val.toFixed(2) + '%  (Exact SLSQP: ' + slsqpVal.toFixed(2) + '%)',
          'Deviation vs SLSQP: ' + (val - slsqpVal >= 0 ? '+' : '') + (val - slsqpVal).toFixed(2) + '%',
          'Asset \u03c3_IV: ' + asset.vol.toFixed(2) + '%  |  \u03bc_BSL: ' + asset.ret.toFixed(2) + '%'
        ]);
      } else hideTip();
    });
    cv.addEventListener('click', ev => {
      if (!ent.geom) return;
      const p = canvasPos(cv, ev);
      const rIdx = Math.floor((p.y / ent.dpr - ent.geom.padT) / ent.geom.ch);
      if (rIdx >= 0 && rIdx < ent.geom.nR) { selRow = rIdx; draw(); }
    });
    cv.addEventListener('mouseleave', hideTip);
  })();

  /* ==========================================================================
     SLIDE 25: 30-Run Weight Stability Boxplots (All 9 Algorithms Selector)
     ========================================================================== */
  (function initSlide25() {
    const cv = $('#cv-s25');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    const algos = Object.keys(D.weights.boxplots).sort();
    let curAlgo = 'MO-BPBO';
    let overlayMobpbo = false;
    let ent = null;

    const host = $('#s25-algos');
    if (host) {
      algos.forEach(a => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'ic-chip' + (a === curAlgo ? ' is-sel' : '');
        const sw = document.createElement('span');
        sw.className = 'ic-swatch';
        sw.style.background = D.bench30Styles[a].color;
        const tx = document.createElement('span');
        tx.textContent = a;
        btn.appendChild(sw); btn.appendChild(tx);
        btn.addEventListener('click', () => {
          curAlgo = a;
          $$('.ic-chip', host).forEach(b => b.classList.toggle('is-sel', b === btn));
          draw();
        });
        host.appendChild(btn);
      });
    }

    const btnOv = $('#s25-overlay');
    if (btnOv) btnOv.addEventListener('click', () => {
      overlayMobpbo = !overlayMobpbo;
      btnOv.classList.toggle('is-active', overlayMobpbo);
      draw();
    });

    function drawSingleBoxSet(g, algoName, offsetPx, boxW, alpha) {
      const col = D.bench30Styles[algoName].color;
      const stats = D.weights.boxplots[algoName];
      stats.forEach((b, j) => {
        const cx = g.tx(j + 1) + offsetPx;
        ctx.strokeStyle = '#334155';
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.moveTo(cx, g.ty(b.wLo)); ctx.lineTo(cx, g.ty(b.wHi));
        ctx.moveTo(cx - boxW * 0.35, g.ty(b.wLo)); ctx.lineTo(cx + boxW * 0.35, g.ty(b.wLo));
        ctx.moveTo(cx - boxW * 0.35, g.ty(b.wHi)); ctx.lineTo(cx + boxW * 0.35, g.ty(b.wHi));
        ctx.stroke();

        const yQ3 = g.ty(b.q3), yQ1 = g.ty(b.q1);
        ctx.fillStyle = col;
        ctx.globalAlpha = alpha;
        ctx.fillRect(cx - boxW / 2, yQ3, boxW, Math.max(2, yQ1 - yQ3));
        ctx.globalAlpha = 1.0;
        ctx.strokeStyle = '#111111';
        ctx.lineWidth = 1.1;
        ctx.strokeRect(cx - boxW / 2, yQ3, boxW, Math.max(2, yQ1 - yQ3));

        ctx.strokeStyle = '#111111';
        ctx.lineWidth = 2.0;
        ctx.beginPath();
        ctx.moveTo(cx - boxW / 2, g.ty(b.med)); ctx.lineTo(cx + boxW / 2, g.ty(b.med));
        ctx.stroke();

        b.fliers.forEach(fv => {
          ctx.fillStyle = col;
          ctx.globalAlpha = 0.6;
          ctx.beginPath(); ctx.arc(cx, g.ty(fv), 3, 0, Math.PI * 2); ctx.fill();
          ctx.globalAlpha = 1.0;
          ctx.strokeStyle = '#111111';
          ctx.lineWidth = 0.8;
          ctx.stroke();
        });
      });
    }

    function draw() {
      if (!ent || !ent.w) return;
      const nT = D.tickers.length;
      const pad = { l: 54, r: 18, t: 18, b: 56 };
      const g = createPlotBox(ctx, ent.w, ent.h, ent.dpr, pad, [0.4, nT + 0.6], [-2, D.weights.yUpper],
        '', 'Best-SR Portfolio Weight (%)  [30 Seeds]');

      // Clear numeric x ticks & draw 22 rotated tickers
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(pad.l, pad.t + g.ph + 2, g.pw, pad.b - 4);
      D.tickers.forEach((tk, j) => {
        ctx.save();
        ctx.translate(g.tx(j + 1), pad.t + g.ph + 8);
        ctx.rotate(-Math.PI / 4);
        ctx.fillStyle = '#0F172A';
        ctx.font = "800 11px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = 'right';
        ctx.textBaseline = 'middle';
        ctx.fillText(tk, 0, 0);
        ctx.restore();
      });

      g.clip();
      const slotW = g.pw / nT;
      if (overlayMobpbo && curAlgo !== 'MO-BPBO') {
        const bw = Math.min(13, slotW * 0.34);
        drawSingleBoxSet(g, curAlgo, -bw * 0.58, bw, 0.72);
        drawSingleBoxSet(g, 'MO-BPBO', bw * 0.58, bw, 0.78);
      } else {
        drawSingleBoxSet(g, curAlgo, 0, Math.min(20, slotW * 0.56), 0.72);
      }
      g.unclip();

      // Title badge inside plot
      ctx.fillStyle = '#002855';
      ctx.font = "800 13px 'Plus Jakarta Sans', sans-serif";
      ctx.textAlign = 'right';
      ctx.textBaseline = 'top';
      const sumIqr = D.weights.boxplots[curAlgo].reduce((acc, b) => acc + b.iqr, 0);
      ctx.fillText(curAlgo + '  |  Total Cross-Asset IQR = ' + sumIqr.toFixed(2) + '%', pad.l + g.pw - 12, pad.t + 10);

      ent.lastG = g;
      g.done();
    }

    ent = setupCanvas(cv, draw);

    cv.addEventListener('mousemove', ev => {
      if (!ent.lastG) return;
      const p = canvasPos(cv, ev);
      const j = Math.round(ent.lastG.ix(p.x / ent.dpr)) - 1;
      if (j >= 0 && j < D.tickers.length) {
        const b = D.weights.boxplots[curAlgo][j];
        const lines = [
          curAlgo + ' \u2014 ' + D.tickers[j] + ' (' + D.assets[j].company + ')',
          'Median: ' + b.med.toFixed(2) + '%  |  Mean: ' + b.mean.toFixed(2) + '%',
          'IQR (Q1 \u2013 Q3): ' + b.iqr.toFixed(2) + '% (' + b.q1.toFixed(2) + '% \u2013 ' + b.q3.toFixed(2) + '%)',
          'Whiskers: ' + b.wLo.toFixed(2) + '% \u2013 ' + b.wHi.toFixed(2) + '%  |  Outliers: ' + b.fliers.length
        ];
        if (overlayMobpbo && curAlgo !== 'MO-BPBO') {
          const bm = D.weights.boxplots['MO-BPBO'][j];
          lines.push('MO-BPBO Reference Median: ' + bm.med.toFixed(2) + '% (IQR ' + bm.iqr.toFixed(2) + '%)');
        }
        showTip(ev, lines);
      } else hideTip();
    });
    cv.addEventListener('mouseleave', hideTip);
  })();

  /* ==========================================================================
     SLIDE 26: Model Ablation Interactive Frontier (BSL vs BL-Hist vs BS Eq.)
     ========================================================================== */
  (function initSlide26() {
    const cv = $('#cv-s26');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    const models = Object.keys(D.ablation.curves);
    const active = new Set(models);
    let focusModel = 'Proposed BSL';
    let showCloud = true;
    let ent = null;

    function syncBars() {
      const host = $('#s26-weights-bars');
      if (!host) return;
      host.textContent = '';
      const wArr = D.ablation.weights[focusModel] || [];
      const pairs = wArr.map((w, idx) => ({ tk: D.tickers[idx], w: w }))
        .filter(x => x.w >= 1.0)
        .sort((a, b) => b.w - a.w);
      pairs.forEach(item => {
        const row = document.createElement('div');
        row.className = 'ic-mini-bar';
        const lbl = document.createElement('span');
        lbl.className = 'ic-mini-tk';
        lbl.textContent = item.tk;
        const track = document.createElement('div');
        track.className = 'ic-mini-track';
        const fill = document.createElement('div');
        fill.className = 'ic-mini-fill';
        fill.style.width = Math.min(100, item.w * 1.6) + '%';
        fill.style.background = D.ablation.styles[focusModel].color;
        track.appendChild(fill);
        const val = document.createElement('span');
        val.className = 'ic-mini-val';
        val.textContent = item.w.toFixed(1) + '%';
        row.appendChild(lbl); row.appendChild(track); row.appendChild(val);
        host.appendChild(row);
      });
      const titleEl = $('#s26-focus-lbl');
      if (titleEl) titleEl.textContent = 'Max-Sharpe Holdings \u2014 ' + focusModel;
      $$('[data-s26-row]').forEach(tr => tr.classList.toggle('hl-row', tr.dataset.s26Row === focusModel));
    }

    function draw() {
      if (!ent || !ent.w) return;
      const pad = { l: 74, r: showCloud ? 74 : 20, t: 16, b: 54 };
      const g = createPlotBox(ctx, ent.w, ent.h, ent.dpr, pad, [10.5, 45.5], [1.0, 12.8],
        'Implied / Historical Volatility Risk \u03c3 (%)', 'Expected Return \u03bc (%)');

      if (showCloud) drawRandomCloud(ctx, g, true, ent.w, pad);

      g.clip();
      models.forEach(mName => {
        if (!active.has(mName)) return;
        const st = D.ablation.styles[mName];
        const pts = D.ablation.curves[mName];
        const isFoc = mName === focusModel;
        ctx.strokeStyle = st.color;
        ctx.lineWidth = isFoc ? 3.0 : 2.0;
        applyDash(ctx, st.ls);
        ctx.beginPath();
        pts.forEach((p, i) => {
          const px = g.tx(p[0]), py = g.ty(p[1]);
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        });
        ctx.stroke();
        ctx.setLineDash([]);
        const step = Math.max(1, Math.floor(pts.length / 8));
        for (let i = 0; i < pts.length; i += step) {
          drawMarker(ctx, st.marker, g.tx(pts[i][0]), g.ty(pts[i][1]), isFoc ? 6.0 : 4.5, st.color, '#111111', 1.1);
        }
        const bp = D.ablation.bestPt[mName];
        if (bp) {
          drawMarker(ctx, '*', g.tx(bp[0]), g.ty(bp[1]), isFoc ? 9.0 : 6.5, st.color, '#111111', 1.6);
        }
      });
      g.unclip();
      ent.lastG = g;
      g.done();
    }

    ent = setupCanvas(cv, draw);
    syncBars();

    $$('[data-s26-model]').forEach(btn => {
      btn.addEventListener('click', () => {
        const m = btn.dataset.s26Model;
        focusModel = m;
        active.add(m);
        $$('[data-s26-model]').forEach(b => b.classList.toggle('is-active', b.dataset.s26Model === focusModel));
        syncBars();
        draw();
      });
    });
    $$('[data-s26-row]').forEach(tr => {
      tr.style.cursor = 'pointer';
      tr.addEventListener('click', () => {
        focusModel = tr.dataset.s26Row;
        $$('[data-s26-model]').forEach(b => b.classList.toggle('is-active', b.dataset.s26Model === focusModel));
        syncBars();
        draw();
      });
    });
    const btnCloud = $('#s26-cloud');
    if (btnCloud) btnCloud.addEventListener('click', () => { showCloud = !showCloud; btnCloud.classList.toggle('is-active', showCloud); draw(); });

    cv.addEventListener('mousemove', ev => {
      if (!ent.lastG) return;
      const p = canvasPos(cv, ev);
      const px = p.x / ent.dpr, py = p.y / ent.dpr;
      let best = null, bestD = 15;
      models.forEach(mName => {
        if (!active.has(mName)) return;
        D.ablation.curves[mName].forEach(pt => {
          const d = Math.hypot(ent.lastG.tx(pt[0]) - px, ent.lastG.ty(pt[1]) - py);
          if (d < bestD) { bestD = d; best = { mName, pt }; }
        });
      });
      if (best) {
        showTip(ev, [
          best.mName,
          'Volatility \u03c3: ' + best.pt[0].toFixed(2) + '%  |  Return \u03bc: ' + best.pt[1].toFixed(2) + '%',
          'Sharpe Ratio: ' + best.pt[2].toFixed(4)
        ]);
      } else hideTip();
    });
    cv.addEventListener('mouseleave', hideTip);
  })();

  /* ==========================================================================
     SLIDE 27: Risk-Aversion Parameter Sensitivity (Delta 0.0 -> 4.0)
     ========================================================================== */
  (function initSlide27() {
    const cv = $('#cv-s27');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    const deltas = ['0.0', '0.5', '1.0', '1.5', '2.0', '2.5', '3.0', '3.5', '4.0'];
    let selDelta = '2.5';
    let showAll = true;
    let ent = null;

    function updateReadout() {
      const numVal = parseFloat(selDelta);
      const row = D.sensitivity.summary.find(r => r.Parameter === 'delta' && Math.abs(r.Value - numVal) < 1e-6);
      const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
      set('s27-d-lbl', '\u03b4 = ' + selDelta + (selDelta === '2.5' ? ' (Baseline)' : ''));
      if (row) {
        set('s27-sr', row.Best_Sharpe.toFixed(4));
        set('s27-ret', row.Best_Return_pct.toFixed(2) + '%');
        set('s27-vol', row.Best_Vol_pct.toFixed(2) + '%');
        set('s27-act', String(row.Active_Assets_gt1pct) + ' assets');
      }
    }

    function draw() {
      if (!ent || !ent.w) return;
      const pad = { l: 74, r: 20, t: 16, b: 54 };
      const g = createPlotBox(ctx, ent.w, ent.h, ent.dpr, pad, [11.5, 45.0], [0.5, 19.5],
        'Implied Volatility Risk \u03c3 (%)', 'BSL Posterior Return \u03bc_BSL (%)');

      g.clip();
      deltas.forEach((dKey, idx) => {
        const isSel = dKey === selDelta;
        if (!showAll && !isSel && dKey !== '2.5') return;
        const st = D.sensitivity.deltaStyles[dKey];
        const pts = D.sensitivity.deltaCurves[dKey];
        ctx.strokeStyle = st.color;
        ctx.lineWidth = isSel ? 3.2 : 1.5;
        ctx.globalAlpha = isSel ? 1.0 : 0.62;
        applyDash(ctx, isSel ? 'solid' : st.ls);
        ctx.beginPath();
        pts.forEach((p, i) => {
          const px = g.tx(p[0]), py = g.ty(p[1]);
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        });
        ctx.stroke();
        ctx.setLineDash([]);
        const step = Math.max(1, Math.floor(pts.length / 7));
        for (let i = idx % step; i < pts.length; i += step) {
          drawMarker(ctx, st.marker, g.tx(pts[i][0]), g.ty(pts[i][1]), isSel ? 6.2 : 4.0, st.color, '#111111', 1.0);
        }
        if (isSel && D.sensitivity.deltaBestPt[dKey]) {
          const bp = D.sensitivity.deltaBestPt[dKey];
          drawMarker(ctx, '*', g.tx(bp[0]), g.ty(bp[1]), 9.0, st.color, '#111111', 1.6);
        }
      });
      ctx.globalAlpha = 1.0;
      g.unclip();
      ent.lastG = g;
      g.done();
    }

    ent = setupCanvas(cv, draw);
    updateReadout();

    const slider = $('#s27-slider');
    if (slider) {
      slider.addEventListener('input', () => {
        selDelta = parseFloat(slider.value).toFixed(1);
        updateReadout();
        draw();
      });
    }
    const btnAll = $('#s27-all');
    if (btnAll) btnAll.addEventListener('click', () => {
      showAll = !showAll;
      btnAll.classList.toggle('is-active', showAll);
      btnAll.textContent = showAll ? 'Showing All 9 \u03b4 Curves' : 'Comparing Selected vs \u03b4=2.5';
      draw();
    });
    const btnBase = $('#s27-base');
    if (btnBase) btnBase.addEventListener('click', () => {
      selDelta = '2.5';
      if (slider) slider.value = '2.5';
      updateReadout();
      draw();
    });

    cv.addEventListener('mousemove', ev => {
      if (!ent.lastG) return;
      const p = canvasPos(cv, ev);
      const px = p.x / ent.dpr, py = p.y / ent.dpr;
      let best = null, bestD = 15;
      deltas.forEach(dKey => {
        if (!showAll && dKey !== selDelta && dKey !== '2.5') return;
        D.sensitivity.deltaCurves[dKey].forEach(pt => {
          const d = Math.hypot(ent.lastG.tx(pt[0]) - px, ent.lastG.ty(pt[1]) - py);
          if (d < bestD) { bestD = d; best = { dKey, pt }; }
        });
      });
      if (best) {
        showTip(ev, [
          'Risk-Aversion \u03b4 = ' + best.dKey,
          'Volatility \u03c3: ' + best.pt[0].toFixed(2) + '%  |  Return \u03bc_BSL: ' + best.pt[1].toFixed(2) + '%',
          'Sharpe Ratio: ' + best.pt[2].toFixed(4)
        ]);
      } else hideTip();
    });
    cv.addEventListener('mouseleave', hideTip);
  })();

  /* ==========================================================================
     SLIDE 28: Exact Prior Uncertainty Invariance (Tau in {0.01, 0.05, 0.10, 0.25})
     ========================================================================== */
  (function initSlide28() {
    const cv = $('#cv-s28');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    const taus = ['0.01', '0.05', '0.1', '0.25'];
    const labels = { '0.01': '\u03c4 = 0.01', '0.05': '\u03c4 = 0.05 (Baseline)', '0.1': '\u03c4 = 0.10', '0.25': '\u03c4 = 0.25' };
    const active = new Set(taus);
    let separateOffset = false;
    let ent = null;

    const host = $('#s28-chips');
    if (host) {
      taus.forEach(tKey => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'ic-chip';
        const sw = document.createElement('span');
        sw.className = 'ic-swatch';
        sw.style.background = D.sensitivity.tauStyles[tKey].color;
        const tx = document.createElement('span');
        tx.textContent = labels[tKey];
        btn.appendChild(sw); btn.appendChild(tx);
        btn.addEventListener('click', () => {
          if (active.has(tKey)) active.delete(tKey); else active.add(tKey);
          btn.classList.toggle('is-off', !active.has(tKey));
          draw();
        });
        host.appendChild(btn);
      });
    }

    const btnOff = $('#s28-offset');
    if (btnOff) btnOff.addEventListener('click', () => {
      separateOffset = !separateOffset;
      btnOff.classList.toggle('is-active', separateOffset);
      btnOff.textContent = separateOffset ? 'Visual Offset ON (\u00b13px Proof)' : 'Exact Coincidence (0px Offset)';
      draw();
    });

    function draw() {
      if (!ent || !ent.w) return;
      const pad = { l: 74, r: 20, t: 16, b: 54 };
      const g = createPlotBox(ctx, ent.w, ent.h, ent.dpr, pad, [12.0, 44.5], [4.0, 12.6],
        'Implied Volatility Risk \u03c3 (%)', 'BSL Posterior Return \u03bc_BSL (%)');

      g.clip();
      taus.forEach((tKey, idx) => {
        if (!active.has(tKey)) return;
        const st = D.sensitivity.tauStyles[tKey];
        const pts = D.sensitivity.tauCurves[tKey];
        const dy = separateOffset ? (idx - 1.5) * 3.2 : 0;
        ctx.strokeStyle = st.color;
        ctx.lineWidth = tKey === '0.05' ? 2.8 : 2.0;
        applyDash(ctx, st.ls);
        ctx.beginPath();
        pts.forEach((p, i) => {
          const px = g.tx(p[0]), py = g.ty(p[1]) + dy;
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        });
        ctx.stroke();
        ctx.setLineDash([]);
        const step = Math.max(1, Math.floor(pts.length / 8));
        for (let i = idx * 2; i < pts.length; i += step) {
          drawMarker(ctx, st.marker, g.tx(pts[i][0]), g.ty(pts[i][1]) + dy, tKey === '0.05' ? 6.5 : 4.8, st.color, '#111111', 1.1);
        }
      });
      g.unclip();
      ent.lastG = g;
      g.done();
    }

    ent = setupCanvas(cv, draw);

    cv.addEventListener('mousemove', ev => {
      if (!ent.lastG) return;
      const p = canvasPos(cv, ev);
      const px = p.x / ent.dpr, py = p.y / ent.dpr;
      let best = null, bestD = 16;
      D.sensitivity.tauCurves['0.05'].forEach(pt => {
        const d = Math.hypot(ent.lastG.tx(pt[0]) - px, ent.lastG.ty(pt[1]) - py);
        if (d < bestD) { bestD = d; best = pt; }
      });
      if (best) {
        showTip(ev, [
          'Exact \u03c4-Invariant Frontier (\u03c4 \u2208 {0.01, 0.05, 0.10, 0.25})',
          'Volatility \u03c3: ' + best[0].toFixed(2) + '%  |  Return \u03bc_BSL: ' + best[1].toFixed(2) + '%',
          'Sharpe Ratio: ' + best[2].toFixed(4) + '  (\u0394 across \u03c4 = 0.0000)'
        ]);
      } else hideTip();
    });
    cv.addEventListener('mouseleave', hideTip);
  })();

  /* ==========================================================================
     SLIDE 29: Cardinality & 5% Floor MIQP (K in {3, 5, 8, 10, 15, 20})
     ========================================================================== */
  (function initSlide29() {
    const cv = $('#cv-s29');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    const keys = Object.keys(D.cardinality.styles);
    const active = new Set(keys);
    let focusKey = 'K=5';
    let showCloud = true;
    let ent = null;

    const host = $('#s29-chips');
    function syncUI() {
      if (host) {
        $$('.ic-chip', host).forEach(b => {
          b.classList.toggle('is-off', !active.has(b.dataset.ckey));
          b.classList.toggle('is-sel', b.dataset.ckey === focusKey);
        });
      }
      $$('[data-s29-row]').forEach(tr => tr.classList.toggle('hl-row', tr.dataset.s29Row === focusKey));
    }

    if (host) {
      keys.forEach(k => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'ic-chip';
        btn.dataset.ckey = k;
        const sw = document.createElement('span');
        sw.className = 'ic-swatch';
        sw.style.background = D.cardinality.styles[k].color;
        const tx = document.createElement('span');
        tx.textContent = k === 'Unconstrained' ? 'Unconstrained' : k.replace('K=', 'N_con = ');
        btn.appendChild(sw); btn.appendChild(tx);
        btn.addEventListener('click', () => {
          if (focusKey !== k) {
            focusKey = k;
            active.add(k);
          } else {
            if (active.has(k) && active.size > 1) active.delete(k); else active.add(k);
          }
          syncUI();
          draw();
        });
        host.appendChild(btn);
      });
    }

    $$('[data-s29-row]').forEach(tr => {
      tr.style.cursor = 'pointer';
      tr.addEventListener('click', () => {
        focusKey = tr.dataset.s29Row;
        active.add(focusKey);
        syncUI();
        draw();
      });
    });

    const btnCloud = $('#s29-cloud');
    if (btnCloud) btnCloud.addEventListener('click', () => { showCloud = !showCloud; btnCloud.classList.toggle('is-active', showCloud); draw(); });

    function draw() {
      if (!ent || !ent.w) return;
      const pad = { l: 74, r: showCloud ? 74 : 20, t: 16, b: 54 };
      const g = createPlotBox(ctx, ent.w, ent.h, ent.dpr, pad, [11.5, 45.0], [3.5, 12.6],
        'Implied Volatility Risk \u03c3 (%)', 'BSL Posterior Return \u03bc_BSL (%)');

      if (showCloud) drawRandomCloud(ctx, g, true, ent.w, pad);

      g.clip();
      keys.forEach((k, idx) => {
        if (!active.has(k)) return;
        const st = D.cardinality.styles[k];
        const pts = D.cardinality.curves[k];
        if (!pts || !pts.length) return;
        const isFoc = k === focusKey;
        ctx.strokeStyle = st.color;
        ctx.lineWidth = isFoc ? 3.2 : 1.9;
        applyDash(ctx, st.ls);
        ctx.beginPath();
        pts.forEach((p, i) => {
          const px = g.tx(p[0]), py = g.ty(p[1]);
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        });
        ctx.stroke();
        ctx.setLineDash([]);
        const step = Math.max(1, Math.floor(pts.length / 7));
        for (let i = idx % step; i < pts.length; i += step) {
          drawMarker(ctx, st.marker, g.tx(pts[i][0]), g.ty(pts[i][1]), isFoc ? 6.4 : 4.3, st.color, '#111111', 1.0);
        }
      });
      g.unclip();
      ent.lastG = g;
      g.done();
    }

    ent = setupCanvas(cv, draw);
    syncUI();

    cv.addEventListener('mousemove', ev => {
      if (!ent.lastG) return;
      const p = canvasPos(cv, ev);
      const px = p.x / ent.dpr, py = p.y / ent.dpr;
      let best = null, bestD = 15;
      keys.forEach(k => {
        if (!active.has(k)) return;
        (D.cardinality.curves[k] || []).forEach(pt => {
          const d = Math.hypot(ent.lastG.tx(pt[0]) - px, ent.lastG.ty(pt[1]) - py);
          if (d < bestD) { bestD = d; best = { k, pt }; }
        });
      });
      if (best) {
        showTip(ev, [
          D.cardinality.styles[best.k].label,
          'Volatility \u03c3: ' + best.pt[0].toFixed(2) + '%  |  Return \u03bc_BSL: ' + best.pt[1].toFixed(2) + '%',
          'Sharpe Ratio: ' + best.pt[2].toFixed(4)
        ]);
      } else hideTip();
    });
    cv.addEventListener('mouseleave', hideTip);
  })();

  /* ==========================================================================
     SLIDE 30: Investor Risk Profiles (Stacked Bar + Live Pareto Locator)
     ========================================================================== */
  (function initSlide30() {
    const cvBar = $('#cv-s30-bar');
    const cvPar = $('#cv-s30-pareto');
    if (!cvBar || !cvPar) return;
    const ctxB = cvBar.getContext('2d');
    const ctxP = cvPar.getContext('2d');
    const P = D.profiles;
    let selProf = 'Balanced (Max-Sharpe)';
    let entB = null, entP = null;

    function syncUI() {
      $$('[data-s30-prof]').forEach(el => el.classList.toggle('hl-row', el.dataset.s30Prof === selProf));
      $$('[data-s30-btn]').forEach(b => b.classList.toggle('is-active', b.dataset.s30Btn === selProf));
    }

    function drawBars() {
      if (!entB || !entB.w) return;
      ctxB.save();
      ctxB.scale(entB.dpr, entB.dpr);
      ctxB.clearRect(0, 0, entB.w, entB.h);
      ctxB.fillStyle = '#FFFFFF';
      ctxB.fillRect(0, 0, entB.w, entB.h);

      const padL = 172, padR = 20, padT = 18, padB = 56;
      const gw = entB.w - padL - padR, gh = entB.h - padT - padB;
      const rowH = gh / 3;
      const segHits = [];

      // X grid 0..100%
      ctxB.strokeStyle = 'rgba(100,116,139,0.25)';
      ctxB.setLineDash([2.5, 3.5]);
      ctxB.fillStyle = '#1E293B';
      ctxB.font = "700 11px 'Plus Jakarta Sans', sans-serif";
      ctxB.textAlign = 'center';
      ctxB.textBaseline = 'top';
      for (let pct = 0; pct <= 100; pct += 20) {
        const x = padL + (pct / 100) * gw;
        ctxB.beginPath(); ctxB.moveTo(x, padT); ctxB.lineTo(x, padT + gh); ctxB.stroke();
        ctxB.fillText(pct + '%', x, padT + gh + 6);
      }
      ctxB.setLineDash([]);

      P.order.forEach((pName, rIdx) => {
        const cy = padT + rIdx * rowH + rowH / 2;
        const bh = Math.min(44, rowH * 0.62);
        const isSel = pName === selProf;

        ctxB.fillStyle = isSel ? '#002855' : '#334155';
        ctxB.font = (isSel ? '800 ' : '700 ') + "12.5px 'Plus Jakarta Sans', sans-serif";
        ctxB.textAlign = 'right';
        ctxB.textBaseline = 'middle';
        ctxB.fillText(pName, padL - 10, cy);

        let leftPct = 0;
        P.barLabels.forEach((lbl, j) => {
          const v = P.barMatrix[rIdx][j];
          if (v <= 0.05) return;
          const x0 = padL + (leftPct / 100) * gw;
          const sw = (v / 100) * gw;
          ctxB.fillStyle = P.barColors[j];
          ctxB.fillRect(x0, cy - bh / 2, sw, bh);
          ctxB.strokeStyle = '#111111';
          ctxB.lineWidth = 0.8;
          ctxB.strokeRect(x0, cy - bh / 2, sw, bh);
          if (v >= 6.0) {
            ctxB.fillStyle = '#111111';
            ctxB.font = "800 11px 'Plus Jakarta Sans', sans-serif";
            ctxB.textAlign = 'center';
            ctxB.textBaseline = 'middle';
            ctxB.fillText(v.toFixed(1) + '%', x0 + sw / 2, cy);
          }
          segHits.push({ pName, lbl, val: v, x0, x1: x0 + sw, y0: cy - bh / 2, y1: cy + bh / 2 });
          leftPct += v;
        });

        if (isSel) {
          ctxB.strokeStyle = '#FFB703';
          ctxB.lineWidth = 3;
          ctxB.strokeRect(padL - 1, cy - bh / 2 - 2, gw + 2, bh + 4);
        }
      });

      // Compact legend row at bottom
      let lx = padL;
      const ly = entB.h - 14;
      ctxB.font = "700 10.5px 'Plus Jakarta Sans', sans-serif";
      ctxB.textAlign = 'left';
      ctxB.textBaseline = 'middle';
      P.barLabels.forEach((lbl, j) => {
        if (lx > entB.w - 65) return;
        ctxB.fillStyle = P.barColors[j];
        ctxB.fillRect(lx, ly - 5, 10, 10);
        ctxB.strokeStyle = '#111111'; ctxB.lineWidth = 0.7; ctxB.strokeRect(lx, ly - 5, 10, 10);
        ctxB.fillStyle = '#1E293B';
        ctxB.fillText(lbl, lx + 14, ly);
        lx += ctxB.measureText(lbl).width + 26;
      });

      entB.hits = segHits;
      ctxB.restore();
    }

    function drawPareto() {
      if (!entP || !entP.w) return;
      const pad = { l: 70, r: 18, t: 16, b: 52 };
      const g = createPlotBox(ctxP, entP.w, entP.h, entP.dpr, pad, [11.5, 45.0], [3.5, 12.8],
        'Volatility Risk \u03c3 (%)', 'BSL Return \u03bc_BSL (%)');

      const pts = D.ablation.curves['Proposed BSL'];
      g.clip();
      ctxP.strokeStyle = '#00629B';
      ctxP.lineWidth = 2.6;
      ctxP.beginPath();
      pts.forEach((p, i) => {
        const px = g.tx(p[0]), py = g.ty(p[1]);
        if (i === 0) ctxP.moveTo(px, py); else ctxP.lineTo(px, py);
      });
      ctxP.stroke();

      const pColors = {
        'Conservative (Min-Risk)': '#2ca02c',
        'Balanced (Max-Sharpe)': '#d62728',
        'Aggressive (Max-Return)': '#ff7f0e'
      };
      P.order.forEach(pName => {
        const pt = P.paretoPts[pName];
        if (!pt) return;
        const isSel = pName === selProf;
        const cx = g.tx(pt[0]), cy = g.ty(pt[1]);
        if (isSel) {
          ctxP.strokeStyle = '#FFB703';
          ctxP.lineWidth = 3;
          ctxP.beginPath(); ctxP.arc(cx, cy, 13, 0, Math.PI * 2); ctxP.stroke();
        }
        drawMarker(ctxP, '*', cx, cy, isSel ? 8.5 : 6.2, pColors[pName], '#111111', 1.4);
      });
      g.unclip();
      entP.lastG = g;
      g.done();
    }

    entB = setupCanvas(cvBar, drawBars);
    entP = setupCanvas(cvPar, drawPareto);
    syncUI();

    $$('[data-s30-btn]').forEach(btn => {
      btn.addEventListener('click', () => {
        selProf = btn.dataset.s30Btn;
        syncUI(); drawBars(); drawPareto();
      });
    });
    $$('[data-s30-prof]').forEach(tr => {
      tr.style.cursor = 'pointer';
      tr.addEventListener('click', () => {
        selProf = tr.dataset.s30Prof;
        syncUI(); drawBars(); drawPareto();
      });
    });

    cvBar.addEventListener('mousemove', ev => {
      if (!entB.hits) return;
      const p = canvasPos(cvBar, ev);
      const px = p.x / entB.dpr, py = p.y / entB.dpr;
      const h = entB.hits.find(s => px >= s.x0 && px <= s.x1 && py >= s.y0 && py <= s.y1);
      if (h) {
        const asset = D.assets.find(a => a.ticker === h.lbl);
        showTip(ev, [
          h.pName + ' \u2192 ' + h.lbl + (asset ? ' (' + asset.company + ')' : ''),
          'Capital Allocation: ' + h.val.toFixed(2) + '%',
          asset ? ('Asset \u03c3_IV: ' + asset.vol.toFixed(2) + '%  |  \u03bc_BSL: ' + asset.ret.toFixed(2) + '%') : 'Aggregated minor holdings (<2% each)'
        ]);
      } else hideTip();
    });
    cvBar.addEventListener('click', ev => {
      if (!entB.hits) return;
      const p = canvasPos(cvBar, ev);
      const px = p.x / entB.dpr, py = p.y / entB.dpr;
      const h = entB.hits.find(s => px >= s.x0 && px <= s.x1 && py >= s.y0 && py <= s.y1);
      if (h) { selProf = h.pName; syncUI(); drawBars(); drawPareto(); }
    });
    cvBar.addEventListener('mouseleave', hideTip);
  })();

  // Initial sizing pass
  setTimeout(resizeAllCanvases, 60);
})();
