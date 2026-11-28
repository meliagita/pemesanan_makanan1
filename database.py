import os
from contextlib import closing
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import pandas as pd
import requests
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError


class DatabaseError(RuntimeError):
    """Kesalahan koneksi, konfigurasi, atau kueri Supabase."""


class DataDuplikatError(DatabaseError):
    """Data melanggar constraint UNIQUE / PRIMARY KEY."""


_KOLOM_PESANAN = ["kode_pesanan", "nama_pelanggan", "menu", "jumlah", "status"]
_PARAM_URL_TIDAK_DIDUKUNG = {"pgbouncer", "connection_limit", "pool_timeout", "schema"}
_PLACEHOLDER_PREFIXES = (
    "postgresql://postgres:KATA_SANDI@HOST:PORT",
    "https://PROJECT_REF.supabase.co",
    "ISI_",
)


def _bersihkan_nilai(nilai: Any) -> str | None:
    if not isinstance(nilai, str):
        return None
    bersih = nilai.strip()
    return bersih or None


def _adalah_placeholder(nilai: str) -> bool:
    return any(nilai.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)


def _baca_secret(*jalur: str) -> str | None:
    try:
        node: Any = st.secrets
        for kunci in jalur:
            if kunci not in node:
                return None
            node = node[kunci]
        return _bersihkan_nilai(node)
    except (KeyError, OSError, StreamlitSecretNotFoundError, AttributeError, RuntimeError):
        return None


def _ambil_konfigurasi() -> dict[str, str]:
    supabase_url = (
        _bersihkan_nilai(os.getenv("SUPABASE_URL"))
        or _baca_secret("supabase", "url")
        or _baca_secret("SUPABASE_URL")
    )
    supabase_key = (
        _bersihkan_nilai(os.getenv("SUPABASE_SERVICE_ROLE_KEY"))
        or _bersihkan_nilai(os.getenv("SUPABASE_KEY"))
        or _baca_secret("supabase", "service_role_key")
        or _baca_secret("supabase", "key")
        or _baca_secret("SUPABASE_SERVICE_ROLE_KEY")
        or _baca_secret("SUPABASE_KEY")
    )

    for label, nilai in (("SUPABASE_URL", supabase_url), ("SUPABASE_KEY", supabase_key)):
        if nilai and _adalah_placeholder(nilai):
            raise DatabaseError(
                f"Konfigurasi {label} masih berisi nilai contoh/placeholder. "
                "Ganti dengan kredensial proyek Supabase Anda yang asli."
            )

    if supabase_url and supabase_key:
        if not supabase_url.startswith(("https://", "http://")):
            raise DatabaseError(
                "SUPABASE_URL harus diawali dengan https:// (contoh: https://xxxx.supabase.co)."
            )
        return {
            "mode": "rest",
            "url": supabase_url.rstrip("/"),
            "key": supabase_key,
        }

    database_url = (
        _bersihkan_nilai(os.getenv("SUPABASE_DB_URL"))
        or _bersihkan_nilai(os.getenv("DATABASE_URL"))
        or _baca_secret("supabase", "database_url")
        or _baca_secret("connections", "supabase", "url")
        or _baca_secret("SUPABASE_DB_URL")
        or _baca_secret("DATABASE_URL")
    )

    if database_url and _adalah_placeholder(database_url):
        raise DatabaseError(
            "Konfigurasi SUPABASE_DB_URL masih berisi nilai contoh/placeholder. "
            "Ganti dengan kredensial proyek Supabase Anda yang asli."
        )

    if database_url:
        return {
            "mode": "postgres",
            "database_url": database_url,
        }

    raise DatabaseError(
        "Konfigurasi Supabase belum diatur. Pilih salah satu cara di .streamlit/secrets.toml "
        "atau environment variable:\n"
        "1) REST API: [supabase].url dan [supabase].key (service_role key)\n"
        "2) PostgreSQL: [supabase].database_url (connection string Session Pooler Supabase)"
    )


def _siapkan_dsn_postgres(raw_url: str) -> str:
    dsn = raw_url.strip()
    if dsn.startswith("postgres://"):
        dsn = "postgresql://" + dsn[len("postgres://") :]

    parsed = urlsplit(dsn)
    params = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in _PARAM_URL_TIDAK_DIDUKUNG
    ]

    sudah_ada_ssl = any(k.lower() == "sslmode" for k, _ in params)
    host_lokal = parsed.hostname in {"localhost", "127.0.0.1", "::1", None}
    if not sudah_ada_ssl and not host_lokal:
        params.append(("sslmode", "require"))

    return urlunsplit(
        (
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            urlencode(params),
            parsed.fragment,
        )
    )


def _impor_psycopg2():
    try:
        import psycopg2
        from psycopg2.errors import UniqueViolation

        return psycopg2, UniqueViolation
    except ImportError as exc:
        raise DatabaseError(
            "Paket 'psycopg2-binary' belum terpasang untuk koneksi PostgreSQL langsung. "
            "Jalankan 'pip install -r requirements.txt' atau gunakan konfigurasi "
            "REST API Supabase ([supabase].url dan [supabase].key)."
        ) from exc


def koneksi(database_url: str | None = None):
    if database_url is None:
        konfig = _ambil_konfigurasi()
        if konfig["mode"] != "postgres":
            raise DatabaseError("Konfigurasi saat ini memakai mode REST API, bukan PostgreSQL.")
        database_url = konfig["database_url"]

    psycopg2, _ = _impor_psycopg2()
    dsn = _siapkan_dsn_postgres(database_url)
    try:
        return psycopg2.connect(dsn, connect_timeout=10)
    except psycopg2.OperationalError as exc:
        pesan = str(exc)
        petunjuk = ""
        if any(
            kata in pesan.lower()
            for kata in ("could not translate host name", "network is unreachable", "timed out")
        ):
            petunjuk = (
                "\nPetunjuk: Jika memakai host langsung db.*.supabase.co (IPv6-only), "
                "ganti dengan URI Session Pooler dari Supabase Dashboard -> Connect "
                "(*.pooler.supabase.com) atau gunakan [supabase].url + [supabase].key."
            )
        raise DatabaseError(f"Gagal terhubung ke PostgreSQL Supabase: {pesan}{petunjuk}") from exc
    except psycopg2.Error as exc:
        raise DatabaseError(f"Kesalahan PostgreSQL Supabase: {exc}") from exc


def ambil_koneksi():
    return closing(koneksi())


@st.cache_resource
def _http_session() -> requests.Session:
    return requests.Session()


def _request_supabase(
    konfig: dict[str, str],
    method: str,
    tabel: str,
    *,
    params: dict[str, str] | None = None,
    json_body: dict[str, Any] | None = None,
    prefer: str | None = None,
) -> Any:
    endpoint = f"{konfig['url']}/rest/v1/{tabel}"
    headers = {
        "apikey": konfig["key"],
        "Content-Type": "application/json",
    }
    if konfig["key"].count(".") == 2:
        headers["Authorization"] = f"Bearer {konfig['key']}"
    if prefer:
        headers["Prefer"] = prefer

    try:
        response = _http_session().request(
            method=method,
            url=endpoint,
            headers=headers,
            params=params,
            json=json_body,
            timeout=(5, 15),
        )
    except requests.RequestException as exc:
        raise DatabaseError(f"Gagal menghubungi Supabase REST API: {exc}") from exc

    if response.ok:
        if not response.text.strip():
            return None
        return response.json()

    kode_err = ""
    pesan_err = response.text
    try:
        payload = response.json()
        if isinstance(payload, dict):
            kode_err = str(payload.get("code") or "")
            pesan_err = str(payload.get("message") or payload.get("hint") or response.text)
    except ValueError:
        pass

    if response.status_code == 409 or kode_err == "23505":
        raise DataDuplikatError(pesan_err)

    if response.status_code == 404 or kode_err in {"PGRST205", "42P01"}:
        raise DatabaseError(
            "Tabel belum ditemukan di Supabase. Jalankan isi file supabase_schema.sql "
            "di SQL Editor Supabase terlebih dahulu."
        )

    if response.status_code in {401, 403} or kode_err == "42501":
        raise DatabaseError(
            "Akses ditolak oleh Supabase (API key tidak valid atau terblokir RLS). "
            "Gunakan service_role key pada [supabase].key (jangan pakai anon/publishable key), "
            f"atau gunakan PostgreSQL connection string. Detail: {pesan_err}"
        )

    raise DatabaseError(f"Error Supabase ({response.status_code}): {pesan_err}")


def cek_koneksi_dan_skema() -> str:
    konfig = _ambil_konfigurasi()
    if konfig["mode"] == "rest":
        _request_supabase(konfig, "GET", "pengguna", params={"select": "id", "limit": "0"})
        _request_supabase(konfig, "GET", "pesanan", params={"select": "kode_pesanan", "limit": "0"})
        return "Supabase REST API"

    psycopg2, _ = _impor_psycopg2()
    try:
        with closing(koneksi(konfig["database_url"])) as db:
            with db.cursor() as cursor:
                cursor.execute("SELECT 1 FROM public.pengguna LIMIT 0")
                cursor.execute("SELECT 1 FROM public.pesanan LIMIT 0")
        return "Supabase PostgreSQL"
    except psycopg2.Error as exc:
        raise DatabaseError(
            "Skema tabel belum tersedia atau tidak dapat diakses di Supabase PostgreSQL. "
            f"Pastikan supabase_schema.sql sudah dijalankan. Detail: {exc}"
        ) from exc


def ambil_pengguna(username: str) -> tuple[int, str] | None:
    konfig = _ambil_konfigurasi()
    if konfig["mode"] == "rest":
        hasil = _request_supabase(
            konfig,
            "GET",
            "pengguna",
            params={
                "select": "id,password_hash",
                "username": f"eq.{username}",
                "limit": "1",
            },
        )
        if not hasil:
            return None
        baris = hasil[0]
        return int(baris["id"]), str(baris["password_hash"])

    psycopg2, _ = _impor_psycopg2()
    try:
        with closing(koneksi(konfig["database_url"])) as db:
            with db.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, password_hash
                    FROM public.pengguna
                    WHERE username = %s
                    """,
                    (username,),
                )
                data = cursor.fetchone()
                return (int(data[0]), str(data[1])) if data else None
    except psycopg2.Error as exc:
        raise DatabaseError(f"Gagal memeriksa akun: {exc}") from exc


def perbarui_password_hash(user_id: int, password_hash: str) -> None:
    konfig = _ambil_konfigurasi()
    if konfig["mode"] == "rest":
        _request_supabase(
            konfig,
            "PATCH",
            "pengguna",
            params={"id": f"eq.{user_id}"},
            json_body={"password_hash": password_hash},
            prefer="return=minimal",
        )
        return

    psycopg2, _ = _impor_psycopg2()
    try:
        with closing(koneksi(konfig["database_url"])) as db:
            with db.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE public.pengguna
                    SET password_hash = %s
                    WHERE id = %s
                    """,
                    (password_hash, user_id),
                )
            db.commit()
    except psycopg2.Error as exc:
        raise DatabaseError(f"Gagal memperbarui password akun: {exc}") from exc


def daftar_pengguna(username: str, password_hash: str) -> None:
    konfig = _ambil_konfigurasi()
    if konfig["mode"] == "rest":
        _request_supabase(
            konfig,
            "POST",
            "pengguna",
            json_body={"username": username, "password_hash": password_hash},
            prefer="return=minimal",
        )
        return

    psycopg2, UniqueViolation = _impor_psycopg2()
    try:
        with closing(koneksi(konfig["database_url"])) as db:
            with db.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO public.pengguna (username, password_hash)
                    VALUES (%s, %s)
                    """,
                    (username, password_hash),
                )
            db.commit()
    except UniqueViolation as exc:
        raise DataDuplikatError("Username sudah digunakan!") from exc
    except psycopg2.Error as exc:
        raise DatabaseError(f"Gagal mendaftarkan akun: {exc}") from exc


def ambil_daftar_pesanan() -> pd.DataFrame:
    konfig = _ambil_konfigurasi()
    if konfig["mode"] == "rest":
        rows = _request_supabase(
            konfig,
            "GET",
            "pesanan",
            params={
                "select": ",".join(_KOLOM_PESANAN),
                "order": "kode_pesanan.desc",
            },
        )
        return pd.DataFrame(rows or [], columns=_KOLOM_PESANAN)

    psycopg2, _ = _impor_psycopg2()
    try:
        with closing(koneksi(konfig["database_url"])) as db:
            with db.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT kode_pesanan, nama_pelanggan, menu, jumlah, status
                    FROM public.pesanan
                    ORDER BY kode_pesanan DESC
                    """
                )
                data = cursor.fetchall()
                columns = [column.name for column in cursor.description]
        return pd.DataFrame(data, columns=columns)
    except psycopg2.Error as exc:
        raise DatabaseError(f"Gagal memuat data pesanan: {exc}") from exc


def tambah_pesanan(
    kode_pesanan: str,
    nama_pelanggan: str,
    menu: str,
    jumlah: int,
    status: str,
) -> None:
    konfig = _ambil_konfigurasi()
    if konfig["mode"] == "rest":
        _request_supabase(
            konfig,
            "POST",
            "pesanan",
            json_body={
                "kode_pesanan": kode_pesanan,
                "nama_pelanggan": nama_pelanggan,
                "menu": menu,
                "jumlah": int(jumlah),
                "status": status,
            },
            prefer="return=minimal",
        )
        return

    psycopg2, UniqueViolation = _impor_psycopg2()
    try:
        with closing(koneksi(konfig["database_url"])) as db:
            with db.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO public.pesanan
                        (kode_pesanan, nama_pelanggan, menu, jumlah, status)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (kode_pesanan, nama_pelanggan, menu, int(jumlah), status),
                )
            db.commit()
    except UniqueViolation as exc:
        raise DataDuplikatError("Kode pesanan sudah digunakan!") from exc
    except psycopg2.Error as exc:
        raise DatabaseError(f"Gagal menyimpan pesanan: {exc}") from exc


def perbarui_status_pesanan(kode_pesanan: str, status_baru: str) -> None:
    konfig = _ambil_konfigurasi()
    if konfig["mode"] == "rest":
        _request_supabase(
            konfig,
            "PATCH",
            "pesanan",
            params={"kode_pesanan": f"eq.{kode_pesanan}"},
            json_body={"status": status_baru},
            prefer="return=minimal",
        )
        return

    psycopg2, _ = _impor_psycopg2()
    try:
        with closing(koneksi(konfig["database_url"])) as db:
            with db.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE public.pesanan
                    SET status = %s
                    WHERE kode_pesanan = %s
                    """,
                    (status_baru, kode_pesanan),
                )
            db.commit()
    except psycopg2.Error as exc:
        raise DatabaseError(f"Gagal memperbarui status pesanan: {exc}") from exc


def hapus_pesanan(kode_pesanan: str) -> None:
    konfig = _ambil_konfigurasi()
    if konfig["mode"] == "rest":
        _request_supabase(
            konfig,
            "DELETE",
            "pesanan",
            params={"kode_pesanan": f"eq.{kode_pesanan}"},
            prefer="return=minimal",
        )
        return

    psycopg2, _ = _impor_psycopg2()
    try:
        with closing(koneksi(konfig["database_url"])) as db:
            with db.cursor() as cursor:
                cursor.execute(
                    """
                    DELETE FROM public.pesanan
                    WHERE kode_pesanan = %s
                    """,
                    (kode_pesanan,),
                )
            db.commit()
    except psycopg2.Error as exc:
        raise DatabaseError(f"Gagal menghapus pesanan: {exc}") from exc
