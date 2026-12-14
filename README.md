# BSL + MO-BPBO Conference Presentation & Research Workspace

Workspace terstruktur untuk presentasi konferensi internasional (**The 11th International Conference in Mathematics and Application – Mahidol University / ICMA-MU**), video explainer, dan repositori kode-naskah penelitian **Multi-Objective Birds of Prey Based Algorithm for Stock Portfolio Optimization Using Multidimensional Black–Scholes–Litterman Model**.

## Peta Folder Utama

```text
bsl-mobpbo-explainer/
├── 01-Presentasi-ICMA-MU/         # Aplikasi Web Presentasi Interaktif (31 Slide, 100% Offline)
│   ├── Presentasi-ICMA-MU.html    # <-- BUKA FILE INI DI BROWSER UNTUK PRESENTASI
│   └── assets/
│       ├── data/results-data.js   # Data riil eksperimen (bebas CORS file://)
│       ├── js/results-charts.js   # Engine grafik interaktif Canvas/DOM + Expand Modal
│       ├── js/slide-editor.js     # Live WYSIWYG Slide Editor (Edit teks/KaTeX/box + Save HTML)
│       ├── icons/                 # 22 ikon visual slide
│       ├── logo/                  # Logo-UB.webp & Logo-ICMA-MU.png
│       └── vendor/                # Bundel offline KaTeX & font Plus Jakarta Sans
│
├── 02-Video-Explainer/            # Sumber proyek video Motion Format (index.html, scene.html, audio)
├── 03-Output-Video/               # Hasil render video (.mp4)
│   ├── Video-Final-BSL-MOBPBO.mp4
│   └── Video-Preview-Cek.mp4
│
├── 04-Code-Manuscript/            # Draft manuscript & kode riset lengkap
│   ├── Manuscript/                # manuscript.tex, manuscript.pdf, iapress.cls, IAPress(LOGO)
│   ├── Scripts/                   # Skrip Python eksperimen (BSL, MO-BPBO, benchmark 30 runs)
│   ├── CSV/                       # Dataset input & hasil statistik CSV
│   ├── Figures/                   # Figur asli beresolusi tinggi hasil skrip Python
│   ├── Cache/                     # Cache harga historis, sigma IV, dan state benchmark
│   └── PRD.md                     # PRD khusus pipeline pengambilan data FTSE-100
│
├── README.md                      # Panduan peta folder ini
├── prd.md                         # PRD & Master Context aplikasi web presentasi
├── revisi.md                      # Antrean rencana revisi (ZettBOT workflow)
└── ZettBOT.md                     # Sakelar aktivasi ZettBOT workspace
```

## Pintasan Presentasi (`Presentasi-ICMA-MU.html`)
- `←` / `→` / `Space` : Navigasi slide (`01 / 31` s.d. `31 / 31`)
- `G` : Slide Overview Grid (lompat cepat ke slide mana saja)
- `E` : Live WYSIWYG Slide Editor (edit teks/rumus/box langsung di layar + **Save HTML**)
- `P` : Pause / Play animasi kanvas (Slides 03–17)
- `T` : Tampilkan / sembunyikan Timer presentasi
- `L` : Aktifkan / matikan Virtual Laser Pointer
- `F` : Mode Layar Penuh (Fullscreen)
