# 🚀 Official Playbook: Setup Next.js + Neon PostgreSQL + GitHub + Vercel
> **By Zettbos — Ekosistem `/zettbot` & Antigravity IDE (v2.2)**  
> Panduan lengkap khusus **Member Zettbos** dengan dukungan **Mode Full Otomatis (Zero-Terminal untuk User)** maupun **Mode Manual**, terintegrasi penuh dengan **`/zettbot`**.

---

> [!IMPORTANT]  
> 📸 **ATURAN EMAS ZETTBOS: BINGUNG ATAU ERROR? LANGSUNG SCREENSHOT!**  
> Kamu tidak perlu hafal istilah teknis apa pun. Jika di tengah jalan muncul error, popup Windows, atau tampilan browser yang membingungkan:  
> **Ambil screenshot layar/terminalmu, lalu kirimkan langsung ke chat Antigravity.** AI akan langsung membaca gambarmu dan memandu langkah berikutnya!

---

> [!CAUTION]
> 🤖 **PROTOKOL WAJIB UNTUK AI ASSISTANT (`/zettbot` & ANTIGRAVITY):**  
> Saat user memasukkan file ini ke workspace dan memulai sesi, AI **WAJIB** mematuhi 5 aturan mutlak berikut sebelum menyentuh kode atau terminal:
>
> ### 1. Wajib Tanya Mode Eksekusi di Awal Sesi (Gunakan Pilihan Ganda Interaktif)
> Di balasan pertama, AI wajib menanyakan pilihan mode kepada user:
> - **Opsi A — Full Otomatis oleh Antigravity (Rekomendasi):** AI menjalankan seluruh perintah instalasi, pembuatan database, push GitHub, hingga deploy Vercel secara otomatis di latar belakang. User hanya perlu klik *Yes* jika ada popup Admin Windows dan klik *Authorize* di browser saat login akun pertama kali.
> - **Opsi B — Manual Sendiri di Terminal:** User mengetik/copy-paste perintah sendiri di terminal, AI memandu langkah demi langkah.
> *(Sekalian tanyakan juga di awal jika belum ada: nama aplikasi/projek yang diinginkan dan apakah repo GitHub ingin `Public` atau `Private`).*
>
> ### 2. Aturan Anti-Ambigu di Chat (Wajib!)
> - **Jika User Memilih Mode A (Full Otomatis):** **DILARANG KERAS** menuliskan ulang blok kode perintah terminal di chat untuk langkah yang sudah atau sedang dijalankan oleh AI! Hal ini membingungkan pemula (dikira harus copy-paste lagi). Cukup laporkan status hasil nyatanya dengan ringkas dan jelas (contoh: `✅ Database Neon 'kasir-berkah-db' berhasil dibuat dan .env.local sudah terisi otomatis.`).
> - **Jika User Memilih Mode B (Manual):** Tampilkan blok kode terminal siap pakai, dan pastikan semua nama projek/placeholder sudah diisi otomatis oleh AI sesuai nama projek user.
>
> ### 3. Zero-Placeholder & Auto-Inject ID (Khusus Mode A)
> Di Mode Full Otomatis, AI **DILARANG** menyuruh user mengisi placeholder (`nama-projek-kamu`, `PASTE_DISINI`) atau menyuruh user copy-paste ID Neon / Connection String secara manual:
> - **Auto-Slug Database:** Generate otomatis `<slug>` huruf kecil tanpa spasi dari nama folder/judul aplikasi untuk nama database Neon (`<slug>-db`). *(Catatan: Khusus nama repo GitHub dan domain `.vercel.app` WAJIB ikut Aturan #4 di bawah, jangan asal bikin sepihak!)*.
> - **Auto-Extract & Auto-Inject:** Jalankan `neonctl` dengan `--output json`, ekstrak langsung `project.id` dan `connection_uri` dari outputnya, tulis langsung ke `.env.local` (UTF-8), dan injeksikan langsung ke Vercel Environment Variable via piping/stdin tanpa interaksi manual user.
> - **Wajib Server Neon Singapore (`aws-ap-southeast-1`):** Saat membuat project database Neon, AI **WAJIB** menyertakan flag `--region-id aws-ap-southeast-1` agar server berada di **Singapore** (tercepat untuk Indonesia) dan tidak nyasar ke server US/Eropa!
>
> ### 4. Wajib Tanya, Cek Ketersediaan, & Beri Pilihan Nama GitHub + Domain Vercel!
> Sebelum membuat repo GitHub (`gh repo create`) atau proyek Vercel (`vercel link` / `vercel --prod`), AI **WAJIB berhenti sejenak** dan mengikuti alur ini:
> 1. **Tanyakan Nama yang Diinginkan User:** Tanya user mau menamai apa **repository GitHub** dan **domain website (`https://<nama>.vercel.app`)** mereka (boleh sama, boleh beda).
> 2. **Cek Ketersediaan Otomatis di Belakang Layar:** Dari nama yang diajukan user (atau variasi nama aplikasinya), AI wajib mengecek:
>    - **GitHub User:** `gh repo view <nama>` (apakah sudah ada di akun GitHub user).
>    - **Vercel User:** `npx --yes vercel project ls` (apakah nama proyek sudah ada di akun Vercel user).
>    - **Domain Global `*.vercel.app`:** Jalankan cek HTTP (`curl -I -s https://<nama>.vercel.app`) untuk mendeteksi apakah subdomain tersebut sudah aktif dipakai orang lain di seluruh dunia.
> 3. **Berikan Pilihan Tersedia ke User (Pilihan Ganda):**
>    - Jika nama yang diminta tersedia, konfirmasi langsung ke user lalu lanjut eksekusi.
>    - Jika nama tersebut **sudah dipakai orang lain**, AI otomatis mengecek **3–5 variasi alternatif yang bersih & tersedia** (misal: `<nama>-app`, `<nama>-id`, `<nama>-web`, `app-<nama>`), lalu menawarkannya ke user dalam bentuk **pilihan ganda** (+ opsi ketik nama lain).
> 4. **Pengaman Akhiran Acak Vercel:** Karena di Vercel kadang ada subdomain yang di-booking proyek kosong (`404 DEPLOYMENT_NOT_FOUND`), jika setelah `vercel --prod` Vercel otomatis menambahkan kode acak (contoh: `namamu-x7y8.vercel.app`), AI **WAJIB langsung melapor ke user** dan membantu mengganti nama/domain proyek ke alternatif bersih pilihan user—jangan dibiarkan memakai link acak!
>
> ### 5. Checklist Eksekusi Teknis Khusus AI (Mode A Reference)
> 1. **Cek & Install Alat Dasar:** Cek `node -v`, `git -v`, `gh --version`. Jika belum ada di Windows, install via `winget install --accept-package-agreements --accept-source-agreements ...` (ingatkan user klik *Yes* jika muncul popup UAC Windows). Setelah install, langsung refresh PATH PowerShell di command berikutnya:  
>    `$env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")`
> 2. **PowerShell Policy & Git Identity:** Jika ExecutionPolicy memblokir script, set `RemoteSigned` untuk `CurrentUser` (atau gunakan `.cmd`). Cek `git config user.name` & `user.email`; jika kosong, tanyakan nama & email GitHub user sekali lalu set otomatis.
> 3. **Cek Login CLI & Browser OAuth:** Cek `gh auth status`, `npx --yes vercel whoami`, dan `npx --yes neonctl me`. Yang belum login, jalankan perintah loginnya (`gh auth login --hostname github.com --git-protocol https --web`, `npx --yes neonctl auth`, `npx --yes vercel login`). Jika CLI menampilkan kode one-time atau link browser, tampilkan kode/link itu secara jelas di chat dan minta user klik *Authorize* di browser, lalu lanjutkan setelah user konfirmasi selesai.
> 4. **Anti-Nested & Anti-Conflict `.md`:** Cek `pwd` & `ls`. Jika folder proyek sudah berisi file `.md` (seperti panduan ini atau `ZettBOT.md`), pindahkan sementara file `.md` tersebut ke folder temp/parent sebelum menjalankan `npx --yes create-next-app@latest . --typescript --tailwind --eslint --app --src-dir --import-alias "@/*" --use-npm --yes`, lalu kembalikan lagi ke root folder proyek!
> 5. **Database & Drizzle:** Buat project Neon di region Singapore (`npx --yes neonctl projects create --name <slug>-db --region-id aws-ap-southeast-1 --output json`), ambil connection string, tulis `.env.local`, pastikan `.env*` ada di `.gitignore`, install Drizzle (`drizzle-orm`, `@neondatabase/serverless`, `-D drizzle-kit dotenv`), tulis `drizzle.config.ts`, `src/db/index.ts`, `src/db/schema.ts`, lalu jalankan `npx --yes drizzle-kit push --force`.
> 6. **Integrasi `/zettbot`:** Jika user ingin membuat aplikasi beneran, ikuti alur `prd.md` ZettBOT (wawancara -> persetujuan `OKE TERAPKAN` -> tulis kode & skema asli -> push skema -> Desain Anti-AI & Mobile-Friendly -> **jangan buka localhost test sepihak tanpa izin user**).
> 7. **Build, Cek Nama/Domain, GitHub, & Auto-Deploy Vercel:** Wajib jalankan `npm run build` dan perbaiki jika ada error. **Jalankan Aturan #4 (tanya & cek ketersediaan nama repo GitHub + domain `.vercel.app` ke user)**! Setelah user pilih nama final, eksekusi: `git init` -> `git add .` -> `git commit` -> `gh repo create <nama_github> --public/--private --source=. --remote=origin --push` -> `npx --yes vercel link --yes --project <nama_vercel>` -> pipe nilai `DATABASE_URL` ke `npx --yes vercel env add DATABASE_URL production` (dan `preview`) -> `npx --yes vercel --prod --yes`. Cek apakah domain live bersih sesuai pilihan user, lalu berikan link `.vercel.app` ke user!

---

## 📋 Daftar Isi (Referensi Alur Kerja & Mode Manual)
1. [Cara Pakai Playbook Ini (Khusus Member Zettbos)](#1-cara-pakai-playbook-ini-khusus-member-zettbos)
2. [Fase Persiapan: Akun & Alat Dasar](#2-fase-persiapan-akun--alat-dasar)
3. [Fase 0: Cek & Login Akun (GitHub, Vercel, Neon)](#3-fase-0-cek--login-akun-github-vercel-neon)
4. [Fase 1: Cek Folder Kerja & Inisialisasi Next.js](#4-fase-1-cek-folder-kerja--inisialisasi-nextjs)
5. [Fase 2: Bikin Database Neon & `.env.local`](#5-fase-2-bikin-database-neon--envlocal)
6. [Fase 3: Setup Drizzle ORM & Auto-Push Skema](#6-fase-3-setup-drizzle-orm--auto-push-skema)
7. [Fase 4: Bangun Aplikasi (`/zettbot` Mode vs Tes Koneksi)](#7-fase-4-bangun-aplikasi-zettbot-mode-vs-tes-koneksi)
8. [Fase 5: Cek Build & Push ke GitHub](#8-fase-5-cek-build--push-ke-github)
9. [Fase 6: Deploy ke Vercel](#9-fase-6-deploy-ke-vercel)
10. [Fase 7: Trik Otomasi "Auto-Migrate Saat Git Push"](#10-fase-7-trik-otomasi-auto-migrate-saat-git-push)
11. [Troubleshooting Pemula & Solusi Error Umum](#11-troubleshooting-pemula--solusi-error-umum)

---

## 1. Cara Pakai Playbook Ini (Khusus Member Zettbos)

1. Buat satu folder baru di komputermu untuk proyek ini (contoh: `aplikasi-kasir-gw`).
2. Buka folder tersebut di **Antigravity IDE**.
3. Masukkan file `.md` panduan ini ke dalam folder tersebut.
4. Buka chat Antigravity, ketik **`/zettbot`**, lalu bilang:  
   > *"Pandu gw setup projek dari awal pake file panduan ini."*
5. Pilih apakah mau **Mode Full Otomatis** (tinggal duduk manis & klik konfirmasi browser) atau **Mode Manual** (ketik terminal sendiri).

---

## 2. Fase Persiapan: Akun & Alat Dasar

> 🤖 **Mode Otomatis:** AI akan mengecek dan menginstall Node.js, Git, serta mengatur PowerShell secara otomatis. Kamu hanya perlu memastikan **sudah punya 3 akun gratis** di bawah ini dan klik **Yes** jika Windows memunculkan popup izin instalasi.

### A. Daftar Akun Gratis (Tanpa Kartu Kredit)
- [GitHub](https://github.com)
- [Vercel](https://vercel.com) *(Pilih "Continue with GitHub" agar praktis)*
- [Neon.tech](https://neon.tech) *(Pilih "Continue with GitHub" agar praktis)*

### B. Langkah Terminal (Khusus Mode Manual)
1. Buka terminal di Antigravity: **`Ctrl` + `` ` ``** (atau menu **Terminal → New Terminal**).
2. Cek Node.js & Git:
   ```bash
   node -v
   git -v
   ```
   *(Jika error/belum ada, install via Windows PowerShell: `winget install OpenJS.NodeJS.LTS` dan `winget install Git.Git`, lalu restart Antigravity).*
3. Setting Identitas Git (jika belum pernah pakai Git):
   ```bash
   git config --global user.name "Nama Kamu"
   git config --global user.email "emailgithubkamu@gmail.com"
   ```
4. Jika PowerShell memblokir `npm`/`npx` dengan pesan merah `running scripts is disabled`:
   ```powershell
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
   ```

---

## 3. Fase 0: Cek & Login Akun (GitHub, Vercel, Neon)

> 🤖 **Mode Otomatis:** AI otomatis mengecek akun mana yang sudah login dan mana yang belum. Jika ada yang belum login, AI akan memicu login dan memberimu link/kode di chat agar kamu tinggal klik **Authorize** di browser.

### Langkah Terminal (Khusus Mode Manual)

#### A. GitHub CLI (`gh`)
1. Cek status: `gh --version` (jika belum ada: `winget install --id GitHub.cli`) dan cek login: `gh auth status`.
2. Jika belum login, jalankan:
   ```bash
   gh auth login
   ```
   Pilih: **GitHub.com** → **HTTPS** → **Y** → **Login with a web browser** → Tekan Enter, masukkan kode 8-digit di browser, klik **Authorize**.

#### B. Vercel CLI
1. Cek login: `npx vercel whoami`
2. Jika belum login, jalankan:
   ```bash
   npx vercel login
   ```
   Pilih **Continue with GitHub** lalu konfirmasi di browser.

#### C. Neon CLI (`neonctl`)
1. Cek login: `npx neonctl me`
2. Jika belum login, jalankan:
   ```bash
   npx neonctl auth
   ```
   Klik **Authorize / Grant Access** di halaman Neon yang terbuka di browser.

> 📸 *Macet saat login browser/CLI? **Screenshot layarmu dan kirim ke chat Antigravity!***

---

## 4. Fase 1: Cek Folder Kerja & Inisialisasi Next.js

> 🤖 **Mode Otomatis:** AI mengecek isi folder aktif (`pwd` & `ls`), mengamankan sementara file `.md` / `ZettBOT.md` agar tidak bentrok, lalu menginstall Next.js secara penuh tanpa campur tanganmu.

### Langkah Terminal (Khusus Mode Manual)
1. Cek posisi dan isi folder:
   ```bash
   pwd
   ls
   ```
2. Pilih kondisi:
   - **Folder kosong & sudah di dalam folder projek:**
     ```bash
     npx create-next-app@latest . --typescript --tailwind --eslint --app --src-dir --import-alias "@/*" --use-npm
     ```
   - **Sudah ada file `.md` ini / `ZettBOT.md` di dalam folder:** Pindahkan dulu file `.md` ke folder luar sementara sebelum menjalankan perintah di atas, lalu kembalikan setelah selesai.
   - **Belum bikin folder sama sekali:**
     ```bash
     mkdir nama-projek-kamu
     cd nama-projek-kamu
     npx create-next-app@latest . --typescript --tailwind --eslint --app --src-dir --import-alias "@/*" --use-npm
     ```

---

## 5. Fase 2: Bikin Database Neon & `.env.local`

> 🤖 **Mode Otomatis:** AI otomatis membuat project database di Neon (wajib di **Server Singapore `aws-ap-southeast-1`**) dengan nama sesuai projekmu, mengambil `connection_string`-nya di belakang layar, menuliskannya langsung ke `.env.local` (format UTF-8 aman), dan memastikan `.gitignore` melindungi file rahasia tersebut. Kamu tidak perlu copy-paste ID apa pun!

### Langkah Terminal (Khusus Mode Manual)
1. Buat project database di Neon **(Wajib region Singapore `aws-ap-southeast-1`)**:
   ```bash
   npx neonctl projects create --name nama-db-kamu --region-id aws-ap-southeast-1
   ```
2. Ambil connection string:
   ```bash
   npx neonctl connection-string
   ```
3. Simpan ke `.env.local` (gunakan `Set-Content` UTF-8 di Windows PowerShell agar tidak rusak encoding-nya):
   ```powershell
   'DATABASE_URL="PASTE_CONNECTION_STRING_NEON_DISINI"' | Set-Content -Path .env.local -Encoding utf8
   ```
4. Pastikan `.env*` tercantum di dalam file `.gitignore`.

---

## 6. Fase 3: Setup Drizzle ORM & Auto-Push Skema

> 🤖 **Mode Otomatis:** AI menginstall paket Drizzle, membuat file `drizzle.config.ts`, `src/db/index.ts`, dan `src/db/schema.ts`, lalu langsung menjalankan push skema ke Neon Cloud.

### Langkah Terminal (Khusus Mode Manual)
1. Install paket:
   ```bash
   npm install drizzle-orm @neondatabase/serverless
   npm install -D drizzle-kit dotenv
   ```
2. Buat 3 file berikut:
   - **`drizzle.config.ts`**:
     ```typescript
     import { defineConfig } from "drizzle-kit";
     import * as dotenv from "dotenv";

     dotenv.config({ path: ".env.local" });

     export default defineConfig({
       schema: "./src/db/schema.ts",
       out: "./drizzle",
       dialect: "postgresql",
       dbCredentials: { url: process.env.DATABASE_URL! },
     });
     ```
   - **`src/db/index.ts`**:
     ```typescript
     import { neon } from "@neondatabase/serverless";
     import { drizzle } from "drizzle-orm/neon-http";
     import * as schema from "./schema";

     const sql = neon(process.env.DATABASE_URL!);
     export const db = drizzle(sql, { schema });
     ```
   - **`src/db/schema.ts`**:
     ```typescript
     import { pgTable, serial, text, timestamp } from "drizzle-orm/pg-core";

     export const notesTable = pgTable("notes", {
       id: serial("id").primaryKey(),
       title: text("title").notNull(),
       content: text("content").notNull(),
       createdAt: timestamp("created_at").defaultNow().notNull(),
     });
     ```
3. Push skema ke Neon Cloud:
   ```bash
   npx drizzle-kit push
   ```

---

## 7. Fase 4: Bangun Aplikasi (`/zettbot` Mode vs Tes Koneksi)

### 🎯 Jalur Utama (Bikin Aplikasi Beneran Bareng `/zettbot`)
1. Pastikan **`/zettbot`** aktif.
2. Ikuti wawancara `prd.md` hingga kamu menyetujui blueprint dengan mengetik **`OKE TERAPKAN`**.
3. ZettBOT akan merancang skema tabel asli sesuai aplikasimu, mendorongnya otomatis ke Neon, dan membangun seluruh UI + backend sesuai standar Zettbos.

### 🧪 Jalur Latihan (Hanya Ingin Tes Koneksi Jalan)
Jika hanya ingin mengetes apakah Next.js bisa menyimpan data ke Neon, gunakan kode ini di `src/app/page.tsx`:
```tsx
import { db } from "@/db";
import { notesTable } from "@/db/schema";
import { revalidatePath } from "next/cache";

export const dynamic = "force-dynamic"; // Wajib agar data selalu fresh & aman saat build

export default async function Home() {
  const notes = await db.select().from(notesTable);

  async function createNote(formData: FormData) {
    "use server";
    const title = formData.get("title") as string;
    const content = formData.get("content") as string;

    if (!title || !content) return;

    await db.insert(notesTable).values({ title, content });
    revalidatePath("/");
  }

  return (
    <main className="max-w-xl mx-auto p-6 space-y-6">
      <h1 className="text-2xl font-bold">Catatan Neon Postgres (Zettbos Test)</h1>

      <form action={createNote} className="flex flex-col gap-3 border p-4 rounded-lg">
        <input name="title" placeholder="Judul..." className="border p-2 rounded" required />
        <textarea name="content" placeholder="Isi catatan..." className="border p-2 rounded" required />
        <button type="submit" className="bg-slate-900 text-white py-2 rounded hover:bg-slate-700">
          Simpan ke Neon
        </button>
      </form>

      <div className="space-y-3">
        <h2 className="font-semibold text-lg">Daftar Catatan dari DB:</h2>
        {notes.length === 0 && <p className="text-gray-500">Belum ada data.</p>}
        {notes.map((n) => (
          <div key={n.id} className="border p-3 rounded bg-gray-50">
            <h3 className="font-bold">{n.title}</h3>
            <p className="text-sm text-gray-700">{n.content}</p>
            <span className="text-xs text-gray-400">{new Date(n.createdAt).toLocaleString()}</span>
          </div>
        ))}
      </div>
    </main>
  );
}
```
*(Untuk test lokal: jalankan `npm run dev`, buka `http://localhost:3000`, lalu hentikan dengan `Ctrl + C`).*

---

## 8. Fase 5: Cek Build, Pilih Nama Repo, & Push ke GitHub

> 🤖 **Mode Otomatis:** AI menjalankan `npm run build` untuk memastikan nol error TypeScript, **menanyakan & mengecek ketersediaan nama repository GitHub** pilihanmu (plus memberi opsi alternatif jika sudah terpakai), lalu membuat repo GitHub dan meng-upload seluruh kode tanpa perlu kamu mengetik perintah Git apa pun.

### Langkah Terminal (Khusus Mode Manual)
1. Wajib tes build lokal sebelum deploy:
   ```bash
   npm run build
   ```
2. Cek apakah nama repo sudah ada di akunmu (`gh repo view nama-repo-kamu`), lalu simpan dan upload ke GitHub (ganti `--public` jadi `--private` jika ingin tertutup):
   ```bash
   git init
   git add .
   git commit -m "feat: initial setup nextjs neon drizzle"
   gh repo create nama-repo-kamu --public --source=. --remote=origin --push
   ```

---

## 9. Fase 6: Cek Domain & Deploy ke Vercel

> 🤖 **Mode Otomatis:** Sebelum men-deploy, AI **bertanya dulu link domain `*.vercel.app` yang kamu mau**, mengecek ketersediaannya secara global + memberikan pilihan nama yang bersih jika sudah dipakai orang lain, menyuntikkan `DATABASE_URL` ke Vercel, lalu men-deploy hingga kamu menerima link live sesuai keinginanmu!

### Langkah Terminal (Khusus Mode Manual)
1. Hubungkan project:
   ```bash
   npx vercel
   ```
   Jawab: **Y** → pilih akun → **N** → Enter → Enter → **N**.
2. Daftarkan `DATABASE_URL` ke Vercel:
   ```bash
   npx vercel env add DATABASE_URL production
   ```
   *(Paste connection string Neon lalu Enter. Ulangi untuk `preview` jika diperlukan).*
3. Deploy ke Production:
   ```bash
   npx vercel --prod
   ```
   Buka URL `.vercel.app` yang muncul di terminal! 🎉

---

## 10. Fase 7: Trik Otomasi "Auto-Migrate Saat Git Push"

Agar setiap perubahan tabel database otomatis tersinkron ke Neon saat `git push` ke Vercel, ubah script `"build"` di `package.json`:
```json
"scripts": {
  "dev": "next dev",
  "build": "drizzle-kit push --force && next build",
  "start": "next start",
  "lint": "next lint"
}
```
> [!CAUTION]
> **Aturan ZettBOT (Non-Destruktif):**  
> Jangan pernah menghapus kolom atau tabel berisi data riil pengguna secara langsung tanpa migrasi bertahap dan backup.

---

## 11. Troubleshooting Pemula & Solusi Error Umum

| Masalah / Error | Penyebab Umum | Solusi Cepat |
| :--- | :--- | :--- |
| **`running scripts is disabled` (Merah di PowerShell)** | Kebijakan keamanan Windows memblokir `npm`/`npx` | Jalankan `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser` lalu pilih `Y`. |
| **`Author identity unknown` saat `git commit`** | Git belum kenal nama & email kamu | Jalankan `git config --global user.name "Nama"` dan `git config --global user.email "email@gmail.com"`. |
| **`The directory contains files that could conflict`** | Ada file `.md` / `ZettBOT.md` di dalam folder sebelum install Next.js | Minta AI memindahkan file `.md` sementara saat `create-next-app .` berjalan. |
| **`DATABASE_URL is undefined` padahal `.env.local` ada** | File `.env.local` tersimpan dengan format UTF-16 PowerShell | Hapus `.env.local`, lalu biarkan AI menulis `.env.local` dengan encoding UTF-8. |
| **Data tidak berubah di website Vercel yang sudah live** | Halaman Next.js ter-cache secara statis saat build | Pastikan ada `export const dynamic = "force-dynamic";` di halaman Server Component yang membaca DB. |

---

> [!TIP]  
> 📷 **Masih Terkendala atau Bingung?**  
> Jangan buang waktu menebak-nebak! **Screenshot terminal atau layar browser yang error**, lalu kirimkan ke chat Antigravity. ZettBOT siap membantumu langsung!

---
**Official Playbook by Zettbos** — *Dibuat khusus untuk Ekosistem Member Zettbos & `/zettbot`.*
