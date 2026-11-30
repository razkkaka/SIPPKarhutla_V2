# SIPP Karhutla — SMART Patrol Information System v3.0 (Realtime & Database)

Aplikasi web interaktif dan REST API berbasis **FastAPI + SQLAlchemy ORM** untuk prediksi skor risiko titik kebakaran hutan dan lahan (*Calibrated Ensemble Random Forest + Gradient Boosting*) dengan integrasi **data cuaca & titik panas realtime** serta **database relasional** (SQLite default lokal, siap pindah 1 baris ke PostgreSQL/Supabase).

## Fitur Baru Versi 3.0 (Revisi Konsultasi Dosen)
1. **Integrasi Data Realtime (`realtime_service.py`):**
   - Menarik suhu aktual, kelembapan relatif, curah hujan harian, serta hitungan **hari tanpa hujan (`days_without_rain`) 30 hari terakhir** secara langsung dari **Open-Meteo Weather API** (gratis tanpa API key).
   - Menarik aktivitas titik panas 7 hari terakhir (`hotspots_7d`) dari **NASA EONET Wildfires API** (gratis tanpa key) atau **NASA FIRMS VIIRS NRT** apabila `NASA_FIRMS_MAP_KEY` diisi di `.env`.
   - Mendukung tombol **Sinkron Data Realtime** manual dan **Auto-Sync setiap 5 menit**, lengkap dengan *fallback* otomatis ke database saat offline.
2. **Database Relasional 5 Tabel (`database.py`, `models.py`, `schema.sql`):**
   - `regions` — Master data 5 sektor poligon Riau (Sungai Apit, Teluk Lanus, Pelalawan, Siak Kecil, Bunga Raya).
   - `realtime_observations` — Riwayat tarikan data cuaca & hotspot realtime per sektor.
   - `prediction_logs` — Riwayat seluruh skor probabilitas AI, status siaga, 3 faktor pendorong, dan sumber data.
   - `audit_logs` — Rekam jejak verifikasi lapangan manusia (HITL) dan eskalasi peringatan BPBD.
   - `patrol_logs` — Catatan temuan patroli lapangan termasuk hasil sinkronisasi *Offline Queue*.
   - **Default Lokal:** otomatis membuat database `sipp_karhutla.db` (SQLite) yang bisa langsung dibuka di DBeaver / VS Code.
   - **Koneksi PostgreSQL / Supabase:** salin `.env.example` menjadi `.env`, instal `pip install psycopg2-binary`, lalu isi `DATABASE_URL=postgresql://user:pass@host:5432/postgres`.
3. **Peta OpenStreetMap Bersih:** Tanpa watermark API key.

## Cara Menjalankan di MacBook (`zsh`)

```bash
cd SIPP_Karhutla_App_v2
chmod +x run_mac.sh
./run_mac.sh
```

Atau manual:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python train_model.py
uvicorn app:app --reload --port 8000
```

Buka browser:
- **Aplikasi Web (Sesuai Figma):** `http://127.0.0.1:8000`
- **Swagger UI / Dokumentasi API:** `http://127.0.0.1:8000/docs`
