# FoodOrder

## Menyiapkan Supabase

1. Buat proyek di Supabase.
2. Buka **SQL Editor**, lalu jalankan seluruh isi `supabase_schema.sql`.
3. Pilih salah satu metode koneksi server-side di bawah ini, lalu simpan di `.streamlit/secrets.toml` (contoh tersedia di `.streamlit/secrets.toml.example`):

   **Cara A — Supabase REST API (Direkomendasikan, tidak perlu driver C / aman dari kendala IPv6):**
   Ambil `Project URL` dan `service_role` key dari **Project Settings → API** (jangan gunakan `anon`/`publishable` key karena RLS aktif pada tabel).

   ```toml
   [supabase]
   url = "https://PROJECT_REF.supabase.co"
   key = "ISI_SERVICE_ROLE_KEY"
   ```

   Alternatif environment variable: `SUPABASE_URL` dan `SUPABASE_SERVICE_ROLE_KEY` (atau `SUPABASE_KEY`).

   **Cara B — PostgreSQL Connection String:**
   Ambil URI **Session Pooler** (`*.pooler.supabase.com`) dari **Connect → Connection String**.

   ```toml
   [supabase]
   database_url = "postgresql://postgres.PROJECT_REF:KATA_SANDI@aws-0-REGION.pooler.supabase.com:5432/postgres"
   ```

   Alternatif environment variable: `SUPABASE_DB_URL` atau `DATABASE_URL`.

4. Pasang dependensi dan jalankan aplikasi secara lokal:

   ```powershell
   pip install -r requirements.txt
   streamlit run streamlit_app.py
   ```

## Deploy ke Streamlit Community Cloud

1. Push proyek ini ke repository GitHub (pastikan `.streamlit/secrets.toml` tidak ikut ter-commit).
2. Buka [share.streamlit.io](https://share.streamlit.io/), klik **New app**, lalu pilih repository Anda.
3. Set **Main file path** ke `streamlit_app.py` (atau `login.py`).
4. Buka **Advanced settings → Secrets** (atau **App settings → Secrets** setelah deploy), lalu isi konfigurasi Supabase:

   ```toml
   [supabase]
   url = "https://PROJECT_REF.supabase.co"
   key = "ISI_SERVICE_ROLE_KEY"
   ```

5. Klik **Deploy!** / **Save**.

> Jangan commit `.streamlit/secrets.toml` atau membagikan `service_role` key / `database_url`. Aplikasi mengakses Supabase dari sisi server Python, bukan dari browser client.
