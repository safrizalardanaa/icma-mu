# Rencana Migrasi: Next.js + Neon PostgreSQL + GitHub + Vercel (`revisi.md`)

## 1. Ringkasan Target & Status Ketersediaan
- **Mode Eksekusi:** Mode A — Full Otomatis oleh Antigravity
- **Repository GitHub:** `safrizalardanaa/icma-mu` (**Public**) — *Tersedia* (`gh auth` sudah login sebagai `safrizalardanaa`)
- **Domain Vercel:** `https://icma-mu.vercel.app` — *Cek HTTP mengembalikan `404 DEPLOYMENT_NOT_FOUND` (belum ada deployment aktif)*
- **Database Neon:** `icma-mu-db` di region **Singapore (`aws-ap-southeast-1`)**
- **Keamanan Backup:** Folder `01-Presentasi-ICMA-MU/` (`v1.0`–`v1.4`) tidak diubah atau dihapus; Next.js dipasang di root workspace dengan menyalin aset ke `public/assets/`.

## 2. Arsitektur & Skema Database Neon (Drizzle ORM)
File skema `src/db/schema.ts`:
1. **`slideEdits` (`slide_edits`)**
   - `id`: `serial` (primary key)
   - `deckKey`: `text` unik (`"icma-mu-v1.4"`)
   - `payloadJson`: `text` (JSON `texts`, `boxes`, `images` dari Mode Edit)
   - `updatedAt`: `timestamp`
2. **`presenterNotes` (`presenter_notes`)**
   - `id`: `serial` (primary key)
   - `slideIndex`: `integer` unik (`0..32`)
   - `noteText`: `text`
   - `updatedAt`: `timestamp`

## 3. Rencana Migrasi Aplikasi
- **Frontend Presentasi (`src/app/page.tsx` + `public/assets/`)**:
  - Memigrasikan seluruh 33 slide `Presentasi-ICMA-MU v1.4.html` (Particle Network, Linear Magic Border, KaTeX overlay, animasi kanvas matematis, dan grafik interaktif `results-charts.js`) ke Next.js App Router.
- **API & Cloud Sync (`src/app/api/edits/route.ts` & `src/app/api/notes/route.ts`)**:
  - `GET / POST / DELETE /api/edits` untuk sinkronisasi otomatis Mode Edit ke Neon PostgreSQL.
  - `GET / POST /api/notes` untuk menyimpan catatan presenter per slide ke Neon PostgreSQL.
- **Integrasi `slide-editor.js` & Catatan Presenter**:
  - `slide-editor.js` tetap menyimpan ke `localStorage` + auto-sync ke `/api/edits` dengan indikator status sinkronisasi.
  - Menambahkan tombol/panel ringan **Notes** di HUD presentasi untuk catatan presenter per slide yang tersimpan di Neon.

## 4. Urutan Eksekusi Mode A (Setelah Disetujui)
1. Install Node.js LTS via `winget` (karena `node` belum terdeteksi di sistem — mohon klik *Yes* jika muncul popup Windows) lalu cek login `vercel` & `neonctl` (jika belum login, Anda akan diberi link/kode untuk klik *Authorize*).
2. Inisialisasi Next.js App Router di root workspace (mengamankan file `.md` sementara agar tidak bentrok).
3. Buat database Neon `icma-mu-db` (`aws-ap-southeast-1`), tulis `.env.local`, setup Drizzle ORM (`drizzle.config.ts`, `src/db/index.ts`, `src/db/schema.ts`), dan `drizzle-kit push`.
4. Bangun halaman presentasi, API routes, dan sinkronisasi cloud, lalu jalankan `npm run build` untuk memastikan nol error.
5. Push ke GitHub (`safrizalardanaa/icma-mu`, Public), link ke Vercel (`icma-mu`), inject `DATABASE_URL`, dan deploy produksi ke `https://icma-mu.vercel.app`.
