import hashlib
import hmac
import os
import re

import streamlit as st

from database import (
    DatabaseError,
    DataDuplikatError,
    ambil_pengguna,
    cek_koneksi_dan_skema,
    daftar_pengguna,
    perbarui_password_hash,
)
import menu


# ==================================
# HASH PASSWORD
# ==================================

def hash_password(password: str) -> str:
    salt = os.urandom(16)
    iterations = 600_000
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    )
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verifikasi_password(password: str, password_hash: str) -> bool:
    if password_hash.startswith("pbkdf2_sha256$"):
        try:
            algorithm, iterations, salt, expected = password_hash.split("$")
            if algorithm != "pbkdf2_sha256":
                return False
            actual = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                bytes.fromhex(salt),
                int(iterations),
            ).hex()
            return hmac.compare_digest(actual, expected)
        except (ValueError, TypeError):
            return False

    # Menerima hash SHA-256 dari instalasi lama agar akun tetap bisa dipakai.
    if re.fullmatch(r"[0-9a-fA-F]{64}", password_hash):
        legacy_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
        return hmac.compare_digest(legacy_hash, password_hash.lower())
    return False


# ==================================
# MEMASTIKAN DATABASE DAPAT DIAKSES
# ==================================

@st.cache_data(ttl=60, show_spinner="Memeriksa koneksi Supabase...")
def pastikan_database_siap() -> str:
    return cek_koneksi_dan_skema()


def main() -> None:
    if "login" not in st.session_state:
        st.session_state.login = False

    if "username" not in st.session_state:
        st.session_state.username = ""

    st.set_page_config(
        page_title="FoodOrder" if st.session_state.login else "FoodOrder Login",
        page_icon="🍽️",
        layout="wide" if st.session_state.login else "centered",
    )

    try:
        pastikan_database_siap()
    except DatabaseError as e:
        st.error("Database Supabase tidak dapat diakses atau skema belum diimpor.")
        st.code(str(e))
        st.stop()

    if st.session_state.login:
        menu.tampilkan_menu()
        return

    st.markdown(
        """
        <style>
            .stApp {
                background: linear-gradient(135deg, #0D1117 0%, #161B22 100%);
                color: #E6EDF3;
            }

            h1, h2, h3 {
                color: #7EE787;
                font-weight: 700;
            }

            .stApp p,
            .stApp label,
            [data-testid="stWidgetLabel"] p,
            button[data-baseweb="tab"] {
                color: #E6EDF3 !important;
            }

            div.stButton > button,
            div[data-testid="stFormSubmitButton"] > button {
                background-color: #238636;
                color: #FFFFFF;
                border-radius: 10px;
                border: 1px solid rgba(255, 255, 255, 0.1);
                height: 45px;
                font-weight: 600;
                transition: all 0.3s ease;
            }

            div.stButton > button:hover,
            div[data-testid="stFormSubmitButton"] > button:hover {
                background-color: #2EA043;
                color: #FFFFFF;
                box-shadow: 0 4px 15px rgba(46, 160, 67, 0.4);
                transform: translateY(-2px);
            }

            [data-testid="stForm"] {
                background-color: #161B22;
                padding: 25px;
                border-radius: 14px;
                border: 1px solid #30363D;
                box-shadow: 0 8px 24px rgba(0, 0, 0, 0.5);
            }

            [data-testid="stForm"] input {
                background-color: #0D1117 !important;
                color: #E6EDF3 !important;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        "<h1 style='text-align:center;'>🍽️ FoodOrder</h1>",
        unsafe_allow_html=True,
    )

    st.markdown(
        "<p style='text-align:center;'>Food Ordering Management System</p>",
        unsafe_allow_html=True,
    )

    tab1, tab2 = st.tabs(["🔐 Login", "📝 Register"])

    # ==================================
    # LOGIN
    # ==================================

    with tab1:
        st.subheader("Selamat Datang!")

        with st.form("form_login"):
            username = st.text_input(
                "Username",
                max_chars=50,
                key="login_user",
            )
            password = st.text_input(
                "Password",
                type="password",
                key="login_pass",
            )
            login_submit = st.form_submit_button(
                "Login",
                width="stretch",
                key="login_submit",
            )

        if login_submit:
            username_bersih = username.strip()
            if username_bersih and password:
                authenticated = False
                query_failed = False
                try:
                    data = ambil_pengguna(username_bersih)
                    if data and verifikasi_password(password, data[1]):
                        if not data[1].startswith("pbkdf2_sha256$"):
                            perbarui_password_hash(data[0], hash_password(password))
                        authenticated = True
                except DatabaseError as e:
                    st.error(f"Gagal memeriksa akun: {e}")
                    query_failed = True

                if authenticated:
                    st.session_state.login = True
                    st.session_state.username = username_bersih
                    st.success("Login berhasil!")
                    st.rerun()
                elif not query_failed:
                    st.error("Username atau password salah!")
            else:
                st.warning("Isi username dan password!")

    # ==================================
    # REGISTER
    # ==================================

    with tab2:
        st.subheader("Buat Akun Baru")

        with st.form("form_register"):
            username_baru = st.text_input(
                "Buat Username",
                max_chars=50,
                key="reg_user",
            )
            password_baru = st.text_input(
                "Buat Password",
                type="password",
                key="reg_pass",
            )
            konfirmasi = st.text_input(
                "Konfirmasi Password",
                type="password",
                key="reg_confirm",
            )
            reg_submit = st.form_submit_button(
                "Register",
                width="stretch",
                key="reg_submit",
            )

        if reg_submit:
            username_baru_bersih = username_baru.strip()
            if not username_baru_bersih or not password_baru:
                st.warning("Semua data harus diisi!")
            elif len(password_baru) < 6:
                st.warning("Password minimal 6 karakter!")
            elif password_baru != konfirmasi:
                st.error("Konfirmasi password tidak cocok!")
            else:
                try:
                    daftar_pengguna(username_baru_bersih, hash_password(password_baru))
                    st.success("Registrasi berhasil! Silakan login.")
                except DataDuplikatError:
                    st.error("Username sudah digunakan!")
                except DatabaseError as e:
                    st.error(f"Gagal mendaftarkan akun: {e}")


if __name__ == "__main__":
    main()
