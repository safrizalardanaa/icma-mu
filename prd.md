# Product Requirements Document (PRD): Interactive Conference Web Presentation (BSL + MO-BPBO)

---
## ZONA ATAS: SPESIFIKASI KEBUTUHAN PRODUK (BLUEPRINT AWAL)

### 1. Nama Projek & Problem Statement
- **Nama Projek:** Web Presentasi Interaktif Konferensi Internasional ICMA-MU (`presentasi.html`)
- **Problem Statement:** Peneliti membutuhkan media presentasi web bergaya PowerPoint Modern (16:9) yang menarik, interaktif, berstandar akademis IEEE, berjalan **100% offline** di laptop presentasi, serta aman terpisah dari berkas proyek video explainer yang sudah ada (`index.html`, `scene.html`, `bsl-mobpbo-explainer.mp4`).

### 2. Peran Pengguna
- **Presenter (Pengguna Utama):** `Safrizal Ardana Ardiyansa., S. Mat., M. Mat.` (Universitas Brawijaya) — mengontrol jalannya slide secara live di hadapan audiens konferensi menggunakan keyboard, mouse, touch, Slide Overview Grid, Timer, dan Laser Pointer.
- **Co-Author / Pembimbing (Tercantum di Cover):** `Prof. Drs. Mohamad Muslikh, M.Si., Ph.D.`
- **Audiens Konferensi:** Peserta & juri *The 11th International Conference in Mathematics and Application – Mahidol University (ICMA-MU)*.

### 3. Arsitektur & Lingkungan Kerja
- **Arsitektur Target:** Aplikasi Web Statis Mandiri (*Single-Entry Modular Offline Bundle*), tanpa backend/database.
- **Proteksi Berkas Eksisting (Jalur B):** Berkas video explainer eksisting (`index.html`, `scene.html`, `kata.js`, `gsap.min.js`, `three.min.js`, `naskah.md`, `gaya.md`, `assets/audio/`, `*.mp4`) **TIDAK AKAN DIUBAH atau DITIMPA**.
- **Struktur Berkas Baru:**
  - `presentasi.html` — Halaman utama PowerPoint interaktif 16:9.
  - `assets/vendor/katex/` — Bundel lokal KaTeX (`katex.min.css`, `katex.min.js`, `auto-render.min.js`, serta `fonts/*.woff2`) untuk rendering rumus matematika 100% offline.
  - `assets/vendor/fonts/` — Font lokal *Plus Jakarta Sans* (600, 700, 800) agar tipografi tetap konsisten saat offline (dengan fallback aman `system-ui`).
  - Memanfaatkan logo lokal yang sudah ada di `assets/gambar/Logo UB.webp` dan `assets/gambar/Logo ICMA-MU.png`.

### 4. Alur Kerja & Struktur Slide (Total 16 Slide — Fokus s.d. Metodologi)
Presentasi menggunakan **Bahasa Inggris** dengan palet warna **IEEE Academic** (Latar terang bersih `#F8FAFC → #EBF2FA`, Navy `#002855`, IEEE Blue `#00629B`, Cyan `#00B4D8`, Gold `#FFB703`, Coral `#EF476F`, kartu putih dengan grid halus).

1. **Slide 01 — Cover Slide:**
   - Logo resmi **University of Brawijaya** (`assets/gambar/Logo UB.webp`) dan **ICMA-MU** (`assets/gambar/Logo ICMA-MU.png`).
   - Tag acara: *The 11th International Conference in Mathematics and Application – Mahidol University*.
   - Judul: *Multi-Objective Birds of Prey Based Algorithm for Stock Portfolio Optimization Using Multidimensional Black-Scholes-Litterman Model*.
   - Presenter: `Safrizal Ardana Ardiyansa., S. Mat., M. Mat.`
   - Supervisor / Co-author: `Prof. Drs. Mohamad Muslikh, M.Si., Ph.D.`
   - Afiliasi: *Faculty of Science, Technology, and Mathematics, Department of Mathematics, University of Brawijaya*.
   - Tombol interaktif *Start Presentation* & pintasan cepat.
2. **Slide 02 — Interactive Outline / Agenda:**
   - Peta 4 Bab Presentasi yang **dapat diklik untuk langsung melompat** ke bagian terkait:
     1. *Background & Motivation* (Slides 03–04)
     2. *Black–Scholes–Litterman (BSL) Model* (Slides 05–08)
     3. *MO-BPBO Optimization Algorithm* (Slides 09–12)
     4. *Empirical Methodology & Setup* (Slides 13–15)
     5. *Results & Future Placeholder* (Slide 16 — siap diisi data hasil nanti)
3. **Slide 03 — Background: Volatile Stock Markets & Portfolio Model** (Canvas animasi bobot portofolio live + persamaan $\mathbb{E}[r_P]$ & $\operatorname{Var}(r_P)$).
4. **Slide 04 — Background: Mean-Variance Fragility & CAPM Limits** (Canvas sensitivitas error $\Delta\boldsymbol{\mu} \to \Delta\mathbf{w}$).
5. **Slide 05 — BSL Method: Black–Scholes Implied Volatility ($\sigma_{i,\mathrm{IV}}$)** (Persamaan call option & Brent inversion + kurva konvergensi).
6. **Slide 06 — BSL Method: IV-Based Covariance Matrix ($\boldsymbol{\Sigma}_{\mathrm{IV}}$)** (Matriks $\mathbf{D}_{\mathrm{IV}}\boldsymbol{\rho}\mathbf{D}_{\mathrm{IV}}$ & bukti PSD + animasi sweep sel matriks).
7. **Slide 07 — BSL Method: Market Equilibrium Prior ($\boldsymbol{\pi}_{\mathrm{IV}}$) & Investor Views ($\mathbf{Q}$)** (Distribusi Gaussian interaktif).
8. **Slide 08 — BSL Method: Bayesian Fusion & Posterior ($\boldsymbol{\mu}_{\mathrm{BSL}}, \mathbf{M}_{\mathrm{BSL}}$)** (Animasi pergeseran prior + views $\to$ posterior).
9. **Slide 09 — Algorithm: Bi-Objective MOOP & Uniform Initialization** (Formulasi $\min \mathbf{F}(\mathbf{w})$ & sampling seragam $[\mathbf{LB}, \mathbf{UB}]$).
10. **Slide 10 — Algorithm: Pareto Dominance & Crowding Distance** (Layer $\mathcal{F}_1^t, \mathcal{F}_2^t$, cuboid crowding distance, pemilihan $\mathbf{x}_{\mathrm{prey}}^t$).
11. **Slide 11 — Algorithm: 4 Predatory Position Update Mechanisms** (Individual Hunting, Cooperative Hunting, Competition, Relocation Jump + 4 diagram vektor live).
12. **Slide 12 — Algorithm: Elitist Environmental Selection & Leader Refresh** (Pipeline $\mathcal{J}^t = \mathcal{X}^t \cup \mathcal{Q}^t \to \mathcal{X}^{t+1}$ & $\mathcal{A}^{t+1}$).
13. **Slide 13 — Methodology: FTSE-100 Option Data & No-Arbitrage Screening** (4,465 kontrak opsi, 22 ADR, batas no-arbitrage, Brent $\sigma_i \in (10^{-4}, 5.0]$).
14. **Slide 14 — Methodology: Convex Simplex & Exact $\mathcal{O}(N_{\mathrm{asset}}\log N_{\mathrm{con}})$ MIQP Repair** (Visualisasi buy-in threshold $l_b = 5\%$).
15. **Slide 15 — Methodology: BSL Parameters & 8 Benchmark Algorithms** ($r_f=0.04, \delta=2.5, \tau=0.05$, views AZN.L & BP.L vs VOD.L, 8 algoritma pembanding: 100 Pop × 1,000 Gen × 30 Seeds).
16. **Slide 16 — Results Section Placeholder & Q&A Anchor:**
    - Penanda terstruktur *"Results & Comparative Analysis — Upcoming Section"* (bersih & profesional sehingga presenter dapat menutup sementara atau langsung menyisipkan tabel/grafik hasil saat data siap).

### 5. Desain Basis Data
- Tidak menggunakan database eksternal (aplikasi presentasi statis murni offline). Seluruh konfigurasi slide dan aset berada di lokal folder proyek.

### 6. Aturan Validasi, Kontrol Interaktif & Batasan Teknis
- **Mode PowerPoint Modern:** Tampilan 16:9 proporsional otomatis (*auto-scale viewport* agar muat sempurna di berbagai resolusi proyektor maupun layar laptop).
- **Navigasi:**
  - Tombol `Prev` / `Next` di floating control bar yang elegan (otomatis meredup saat kursor diam).
  - Keyboard shortcuts: `→` / `Space` / `PageDown` (Slide berikut), `←` / `PageUp` (Slide sebelum), `Home` / `End`, `F` (Fullscreen), `G` (Slide Overview Grid), `T` (Toggle/Reset Timer), `L` (Toggle Laser Pointer), `Esc` (Tutup modal/matikan laser).
  - Klik bagian Agenda di Slide 02 atau kartu di Slide Overview Grid (`G`) untuk lompat langsung ke slide tujuan.
  - Dukungan sentuhan (*touch swipe* kiri/kanan).
- **Fitur Presenter yang Diminta:**
  1. **Slide Overview / Grid (`G`):** Tampilan grid thumbnail seluruh 16 slide dengan indikator bab, nomor slide, dan highlight slide aktif.
  2. **Presentation Timer (`T`):** Stopwatch/timer ringkas di HUD (Play/Pause/Reset) untuk memantau durasi presentasi konferensi tanpa mengganggu konten slide.
  3. **Virtual Laser Pointer (`L`):** Kursor titik merah berpendar (*glowing laser dot* dengan jejak halus) yang mengikuti mouse saat diaktifkan untuk menunjuk rumus atau grafik di proyektor.
- **Kesiapan Offline Mutlak:** Tidak ada `<link>` atau `<script>` ke domain eksternal (`cdn.jsdelivr.net`, `fonts.googleapis.com`) pada `presentasi.html`. Semua rendering KaTeX dan font bersumber dari `assets/vendor/`.

### 7. Rencana Antarmuka (UI/UX Anti-AI & Akademis)
- Mengusung desain **IEEE Academic** yang bersih dan tajam (White cards `#FFFFFF`, IEEE Navy `#002855`, IEEE Blue `#00629B`, Cyan `#00B4D8`, Gold `#FFB703`).
- Seluruh kontrol navigasi menggunakan ikon vektor **SVG inline** (tanpa emoji berlebihan), *micro-interaction* hover/focus yang halus, dan progress bar tipis di bagian bawah panggung.
- Animasi canvas 2D dari `scene.html` diadaptasi dan berjalan mulus secara *real-time* hanya pada slide yang sedang aktif (menghemat CPU/baterai laptop saat presentasi).

### 8. Kriteria Pengujian
- [ ] `presentasi.html` dibuka langsung via `file://` atau server lokal tanpa koneksi internet: seluruh rumus KaTeX ter-render sempurna tanpa fallback teks mentah `$...$`.
- [ ] Logo `Logo UB.webp` dan `Logo ICMA-MU.png` tampil tajam dan proporsional pada Slide 01 (Cover).
- [ ] Nama presenter, pembimbing/co-author, afiliasi, dan nama konferensi tampil lengkap tanpa terpotong.
- [ ] Klik setiap item di Slide 02 (Outline/Agenda) melompat tepat ke slide bab masing-masing.
- [ ] Shortcut `G` (Grid Overview), `T` (Timer Play/Pause/Reset), `L` (Laser Pointer), `F` (Fullscreen), dan panah kiri/kanan berfungsi 100%.
- [ ] Berkas video (`index.html`, `scene.html`, `*.mp4`) tetap utuh dan tidak berubah.

---
## ZONA BAWAH: MASTER CONTEXT & LOGIKA SISTEM TERKINI (LIVING CONTEXT)
- **Status Proyek:** Implementasi v2.4 Selesai (27 Slide Interaktif + Live WYSIWYG Slide Editor 100% Offline).
- **Arsitektur Aktif:**
  - `01-Presentasi-ICMA-MU/Presentasi-ICMA-MU.html` + `assets/data/results-data.js` + `assets/js/results-charts.js` + `assets/js/slide-editor.js` + `assets/{logo,icons,vendor}/` (Web Statis 27 Slide, 100% Offline, bebas CORS `file://`).
  - `02-Video-Explainer/` (Paket Motion Format utuh).
  - `03-Output-Video/` (`Video-Final-BSL-MOBPBO.mp4`, `Video-Preview-Cek.mp4`).
  - `04-Code-Manuscript/` (`Manuscript/`, `Scripts/`, `CSV/`, `Figures/`, `Cache/`, `PRD.md`).
  - Root Workspace: `README.md`, `prd.md`, `revisi.md` (kosong/siap revisi berikutnya), `ZettBOT.md`.
- **Spesifikasi Slide Aktif (27 Slide — `01/27` s.d. `27/27`):**
  - **Slides 01–17:** Cover (UB + ICMA-MU), Interactive Outline, Background & End-to-End Architecture, BSL Model, MO-BPBO Algorithm ($\Pi=0.7$, dengan visualisasi matematis 2D eksak di Slide 10–13), Empirical Methodology.
  - **Slides 18–26 (Results & Discussion — 100% Data & Figur Manuscript):** Single-Stock Pareto, Metaheuristic vs. SLSQP, 30-Run Convergence, Interactive Sortable 9-MA Benchmark Table, Friedman Ranks Heatmap, Portfolio Weights Heatmap, Model Ablation, Cardinality & 5% Floor MIQP ($N_{\mathrm{con}}=5$ sweet spot), Investor Risk Profiles.
  - **Slide 27:** Conclusions, Future Research Directions & Q&A.
- **Fitur Interaktif Aktif:** Interactive Neon Particle Network Background (`#bg-particles` HTML5 Canvas), Interactive Outline, Left Section Rail (`#section-rail`), Pause/Play Animasi (`P`), Presentation Timer (`T`), Virtual Laser Pointer (`L`), Fullscreen (`F`), Live WYSIWYG Slide Editor (`E` — edit teks/LaTeX, ukuran/posisi box, **Del Box / × / `Delete`**, serta **+ Image** dari file lokal komputer dengan *drag/resize* & `Save HTML`), Sortable Benchmark Table (Slide 21), dan Click-to-Zoom Figure Lightbox (`Esc`).
- **Log Pembaruan Resmi:**
  - *v1.0–v1.2:* Pembuatan aplikasi presentasi offline 18 slide (Cover s.d. Metodologi) dengan 14 perbaikan audit & sinkronisasi penuh `manuscript.tex`.
  - *v2.0 Full Deck:* Melanjutkan basis v1.2 dengan slide Results & Discussion + Conclusions & Q&A.
  - *v2.1 Live WYSIWYG Slide Editor:* Penambahan `assets/js/slide-editor.js` dan integrasi tombol HUD `Edit` (`E`) untuk mengedit teks/LaTeX langsung di layar, mengatur `Font Size (px)` & warna IEEE, mengubah ukuran/posisi box (`W×H`, `Pad`, *drag handles*), `Undo`, `Reset Slide`, auto-save `localStorage`, serta ekspor permanen **Save HTML**.
  - *v2.2 Formula-Exact 2D Visualizations (Slides 10–13):* Visualisasi matematis 2D eksak pada Slides 10–13 sesuai rumus di slide dan `manuscript.tex` (AZN.L/NG.L simplex repair, `NonDominatedSort` & `CrowdingDistance`, serta 4 operator pencarian MO-BPBO).
  - *v2.3–v2.4 Streamlined 27-Slide Deck & Editor Upgrade:* Menghapus Slide 23 (Nemenyi CD), Slide 25 (Weight Boxplots), Slide $\delta$-Sensitivity, dan Slide $\tau$-Invariance menjadi 27 slide (`01/27`–`27/27`), menyinkronkan `#section-rail` & Outline, serta menambahkan fitur **Del Box** dan **+ Image** lokal di `slide-editor.js`.
