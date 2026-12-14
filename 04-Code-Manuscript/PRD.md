# Product Requirements Document (PRD) — FTSE 100 Options & Implied Volatility Research

**Status:** Final v1.0  
**Workspace:** `Project Conference Thailand 2026`  
**Tanggal:** 2026-11-26  

---

## 1. Ringkasan Eksekutif
Project ini bertujuan membangun pipeline Python untuk mengumpulkan daftar konstituen saham **FTSE 100 (UK)**, mengambil data **option chain** (Call/Put) dari API broker/penyedia data pasar Eropa yang mendukung instrumen London/Eropa, serta menghasilkan **ringkasan dan tabel Implied Volatility (IV) per saham** untuk mendukung riset / paper akademik pada **Conference Thailand 2026**.

---

## 2. Latar Belakang & Temuan Teknis
- Daftar 100 konstituen FTSE 100 berhasil diambil otomatis dari Wikipedia (`ftse100_constituents.csv`).
- Pengujian terhadap 100 ticker `.L` menggunakan `yfinance` (Yahoo Finance) menunjukkan **0 dari 100 ticker** memiliki data option chain gratis di Yahoo Finance.
- Sebagai solusi *100% open-access* tanpa API key maupun biaya lisensi, sumber data opsi ditetapkan menggunakan **ticker ADR (American Depositary Receipt) di bursa US via `yfinance`** untuk emiten-emiten FTSE 100 yang tercatat di NYSE/NASDAQ. *(Catatan metodologi untuk paper: data opsi mencerminkan kontrak opsi pasar US atas saham konstituen FTSE 100).*

---

## 3. Tujuan & Ruang Lingkup
### Tujuan Utama
1. Mengumpulkan dan memperbarui daftar 100 saham konstituen **FTSE 100**.
2. Mengambil data kontrak opsi (Call & Put) saham-saham FTSE 100 melalui API broker/data pasar.
3. Menghasilkan **ringkasan & tabel Implied Volatility (IV) per saham** (mis. rata-rata, minimum, maksimum, dan jumlah kontrak per tipe `CALL`/`PUT` atau per jatuh tempo).
4. Menyimpan dataset bersih dalam format CSV agar siap diolah untuk analisis statistik dan penulisan paper akademik.

### Ruang Lingkup
- **In-Scope:**
  - Cakupan saham: **Hanya konstituen FTSE 100 (UK)**.
  - Pengambilan daftar konstituen FTSE 100 (`ftse100_constituents.csv`).
  - Integrasi sumber data opsi Eropa melalui API broker/data (adapter modular, mis. Interactive Brokers `ib_insync` atau sumber institusional lain).
  - Ekstraksi & pencetakan tabel ringkasan **Implied Volatility (IV) per saham**.
  - Ekspor data mentah kontrak opsi dan tabel ringkasan IV ke CSV.
- **Out-of-Scope:**
  - Indeks Eropa selain FTSE 100 (DAX, CAC 40, EURO STOXX 50).
  - Dashboard interaktif, eksekusi order, atau live trading.
  - Perhitungan Greeks / Volatility Surface lanjutan (kecuali ditambahkan di iterasi berikutnya).

---

## 4. Kebutuhan Fungsional (Functional Requirements)

| ID | Kebutuhan | Status | Keterangan |
| --- | --- | --- | --- |
| FR-01 | Mengambil & menyimpan daftar 100 konstituen FTSE 100 | Selesai | Output ke `ftse100_constituents.csv` |
| FR-02 | Pemetaan konstituen FTSE 100 ke ticker ADR US & pengambilan option chain via `yfinance` | Selesai (v1) | Menggunakan daftar mapping `.L` -> ADR US |
| FR-03 | Menghitung & mencetak ringkasan tabel Implied Volatility per saham | Selesai (v1) | Filter `impliedVolatility > 0` & `openInterest >= 1`; metrik `count`, `mean`, `median`, `min`, `max` IV per `CALL` dan `PUT` |
| FR-04 | Ekspor kontrak opsi & ringkasan IV per saham ke CSV | Selesai (v1) | Output `ftse100_options.csv` & `ftse100_iv_summary.csv` |

---

## 5. Kebutuhan Non-Fungsional
- **Bahasa & Runtime:** Python 3.12 (`pandas`, `requests`, `lxml`, plus library API broker/data seperti `ib_insync`).
- **Reliabilitas & Auditabilitas:** Logging status per ticker (sukses, tidak ada kontrak, atau error koneksi) agar dataset riset dapat direproduksi dan diaudit.
- **Modularitas:** Pemisahan modul pengambilan konstituen, konektor sumber data opsi, dan modul kalkulasi/ringkasan IV.

---

## 6. Aset & Deliverable
- `PRD.md` — Dokumen spesifikasi project ini.
- `download_ftse100_options.py` — Script utama pengambil konstituen FTSE 100 & ringkasan IV.
- `ftse100_constituents.csv` — Dataset 100 konstituen FTSE 100.
- *(Berikutnya)* Konektor API broker/data (mis. `ib_insync`) & ekspor tabel ringkasan IV per saham untuk paper.
