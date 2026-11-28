import pandas as pd
import streamlit as st

import database
from database import DatabaseError, DataDuplikatError


# =================================
# FUNGSI MENGAMBIL DATA
# =================================

@st.cache_data(ttl=30, show_spinner="Memuat data pesanan...")
def muat_data_tercache() -> pd.DataFrame:
    return database.ambil_daftar_pesanan()


def muat_data() -> pd.DataFrame:
    try:
        return muat_data_tercache()
    except DatabaseError as e:
        st.error(f"Gagal memuat data pesanan: {e}")
        st.stop()


# =================================
# MENU UTAMA
# =================================

def tampilkan_menu() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #F4F3ED;
            color: #1F2937;
        }

        h1, h2, h3 {
            color: #1F3A2E;
            font-weight: 700;
        }

        [data-testid="stMetricLabel"] p,
        [data-testid="stMetricValue"],
        [data-testid="stWidgetLabel"] p,
        [data-testid="stCaptionContainer"] p {
            color: #1F2937 !important;
        }

        [data-testid="stSidebar"] {
            background-color: #314D40;
        }

        [data-testid="stSidebar"] * {
            color: white !important;
        }

        .hero {
            background-color: #314D40;
            padding: 30px;
            border-radius: 18px;
            color: white;
        }

        .hero h1 {
            color: white;
        }

        div.stButton > button,
        div[data-testid="stFormSubmitButton"] > button,
        div[data-testid="stDownloadButton"] > button {
            background-color: #496D57;
            color: white;
            border-radius: 10px;
            border: none;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # =================================
    # SIDEBAR
    # =================================

    st.sidebar.title("🍽️ FoodOrder")
    st.sidebar.caption("FOOD ORDER MANAGEMENT")
    st.sidebar.success(f"Login sebagai {st.session_state.username}")

    pilihan = st.sidebar.radio(
        "MENU UTAMA",
        [
            "Dashboard",
            "Tambah Pesanan",
            "Lihat Data",
        ],
        key="menu_utama",
    )

    st.sidebar.markdown("---")

    if st.sidebar.button("🚪 Logout", key="logout_btn", width="stretch"):
        muat_data_tercache.clear()
        st.session_state.login = False
        st.session_state.username = ""
        st.rerun()

    # =================================
    # DASHBOARD
    # =================================

    if pilihan == "Dashboard":
        df = muat_data()

        st.title("Dashboard FoodOrder")
        st.caption("Sistem Informasi Manajemen Pemesanan Makanan")

        st.markdown(
            """
<div style="background: linear-gradient(135deg, #162B22 0%, #0D1117 100%); border: 1px solid #2EA043; border-radius: 16px; padding: 30px; margin-bottom: 24px; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);">
<span style="background-color: rgba(126, 231, 135, 0.15); color: #7EE787; padding: 5px 12px; border-radius: 20px; font-size: 12px; font-weight: 700; letter-spacing: 1px;">🍽️ WELCOME TO FOODORDER</span>
<h1 style="color: #FFFFFF; font-size: 32px; font-weight: 800; margin: 14px 0 8px 0; line-height: 1.2;">Kelola Pesanan Lebih Mudah.</h1>
<p style="color: #C9D1D9; font-size: 15px; margin-bottom: 24px; max-width: 650px; line-height: 1.6;">Catat, kelola, dan pantau seluruh transaksi pemesanan makanan pelanggan secara real-time dalam satu dasbor terpadu.</p>
<div style="display: flex; gap: 15px; flex-wrap: wrap;">
<div style="background-color: rgba(255, 255, 255, 0.04); border: 1px solid #30363D; border-radius: 10px; padding: 12px 18px; min-width: 140px;">
<div style="color: #8B949E; font-size: 12px;">Status Sistem</div>
<div style="color: #7EE787; font-size: 15px; font-weight: 700; margin-top: 2px;">● Aktif &amp; Siap</div>
</div>
<div style="background-color: rgba(255, 255, 255, 0.04); border: 1px solid #30363D; border-radius: 10px; padding: 12px 18px; min-width: 140px;">
<div style="color: #8B949E; font-size: 12px;">Layanan</div>
<div style="color: #E6EDF3; font-size: 15px; font-weight: 700; margin-top: 2px;">Dine-In &amp; Takeaway</div>
</div>
<div style="background-color: rgba(255, 255, 255, 0.04); border: 1px solid #30363D; border-radius: 10px; padding: 12px 18px; min-width: 140px;">
<div style="color: #8B949E; font-size: 12px;">Modul</div>
<div style="color: #E6EDF3; font-size: 15px; font-weight: 700; margin-top: 2px;">Manajemen Order</div>
</div>
</div>
</div>
""",
            unsafe_allow_html=True,
        )

        # STATISTIK
        total = len(df)
        total_menu = (
            int(pd.to_numeric(df["jumlah"], errors="coerce").fillna(0).sum())
            if total > 0
            else 0
        )
        pesanan_selesai = (
            int((df["status"] == "Selesai").sum())
            if total > 0
            else 0
        )

        col1, col2, col3 = st.columns(3)
        col1.metric("📋 Total Pesanan", total)
        col2.metric("🍜 Total Makanan", total_menu)
        col3.metric("✅ Pesanan Selesai", pesanan_selesai)

        # PESANAN TERBARU
        st.subheader("📋 Daftar Pesanan Terbaru")

        if not df.empty:
            st.dataframe(df, width="stretch", hide_index=True)
        else:
            st.info("Belum ada data pesanan.")

    # =================================
    # TAMBAH PESANAN
    # =================================

    elif pilihan == "Tambah Pesanan":
        st.title("✨ Tambah Pesanan")
        st.caption("Silakan masukkan data pemesanan makanan.")

        with st.container(border=True):
            with st.form("form_pesanan"):
                kode = st.text_input(
                    "Kode Pesanan",
                    placeholder="Contoh: PSN001",
                    max_chars=20,
                    key="kode_pesanan_input",
                )
                nama = st.text_input(
                    "Nama Pelanggan",
                    placeholder="Masukkan nama pelanggan",
                    max_chars=100,
                    key="nama_pelanggan_input",
                )
                menu_makanan = st.selectbox(
                    "Pilih Menu Makanan",
                    [
                        "Nasi Goreng",
                        "Mie Goreng",
                        "Ayam Geprek",
                        "Soto Ayam",
                        "Bakso",
                        "Mie Ayam",
                        "Ayam Bakar",
                        "Sate Ayam",
                        "Es Teh",
                        "Jus Jeruk",
                    ],
                    key="menu_makanan_input",
                )
                jumlah = st.number_input(
                    "Jumlah Pesanan",
                    min_value=1,
                    step=1,
                    key="jumlah_pesanan_input",
                )
                status = st.selectbox(
                    "Status Pesanan",
                    [
                        "Menunggu",
                        "Diproses",
                        "Selesai",
                        "Dibatalkan",
                    ],
                    key="status_pesanan_input",
                )
                simpan = st.form_submit_button(
                    "💾 Simpan Pesanan",
                    width="stretch",
                    key="simpan_pesanan_btn",
                )

                if simpan:
                    kode_bersih = kode.strip().upper()
                    nama_bersih = nama.strip()
                    if kode_bersih and nama_bersih:
                        try:
                            database.tambah_pesanan(
                                kode_bersih,
                                nama_bersih,
                                menu_makanan,
                                int(jumlah),
                                status,
                            )
                            muat_data_tercache.clear()
                            st.success("Pesanan berhasil disimpan!")
                        except DataDuplikatError:
                            st.error("Kode pesanan sudah digunakan!")
                        except DatabaseError as e:
                            st.error(f"Gagal menyimpan pesanan: {e}")
                    else:
                        st.warning("Lengkapi kode pesanan dan nama pelanggan!")

    # =================================
    # LIHAT DATA PESANAN
    # =================================

    elif pilihan == "Lihat Data":
        st.title("📋 Data Pemesanan Makanan")
        st.caption("Daftar seluruh transaksi pemesanan makanan.")

        df = muat_data()

        if not df.empty:
            cari = st.text_input(
                "🔍 Cari Pesanan",
                placeholder="Cari kode, nama pelanggan, atau menu...",
                key="cari_pesanan_input",
            )

            if cari:
                hasil = df[
                    df.astype(str)
                    .apply(
                        lambda kolom: kolom.str.contains(
                            cari,
                            case=False,
                            na=False,
                            regex=False,
                        )
                    )
                    .any(axis=1)
                ]
            else:
                hasil = df

            st.dataframe(hasil, width="stretch", hide_index=True)
            st.success(f"Total data ditemukan: {len(hasil)}")

            st.download_button(
                "📥 Download Data Pesanan",
                hasil.to_csv(index=False).encode("utf-8"),
                file_name="data_pesanan.csv",
                mime="text/csv",
                key="download_csv_btn",
            )

            st.markdown("---")
            st.subheader("⚙️ Kelola Pesanan")
            daftar_kode = df["kode_pesanan"].tolist()
            status_opsi = ["Menunggu", "Diproses", "Selesai", "Dibatalkan"]

            col_ubah, col_hapus = st.columns(2)
            with col_ubah:
                with st.form("form_ubah_status"):
                    kode_ubah = st.selectbox(
                        "Pilih Kode Pesanan",
                        daftar_kode,
                        key="kode_ubah_status",
                    )
                    status_saat_ini = str(
                        df.loc[df["kode_pesanan"] == kode_ubah, "status"].iloc[0]
                    )
                    indeks_status = (
                        status_opsi.index(status_saat_ini)
                        if status_saat_ini in status_opsi
                        else 0
                    )
                    status_baru = st.selectbox(
                        "Status Baru",
                        status_opsi,
                        index=indeks_status,
                        key="status_baru_input",
                    )
                    if st.form_submit_button(
                        "🔄 Perbarui Status",
                        width="stretch",
                        key="btn_perbarui_status",
                    ):
                        try:
                            database.perbarui_status_pesanan(kode_ubah, status_baru)
                            muat_data_tercache.clear()
                            st.success(f"Status pesanan {kode_ubah} diperbarui ke {status_baru}.")
                            st.rerun()
                        except DatabaseError as e:
                            st.error(f"Gagal memperbarui status: {e}")

            with col_hapus:
                with st.form("form_hapus_pesanan"):
                    kode_hapus = st.selectbox(
                        "Pilih Kode Pesanan untuk Dihapus",
                        daftar_kode,
                        key="kode_hapus_input",
                    )
                    konfirmasi_hapus = st.checkbox(
                        "Saya yakin ingin menghapus pesanan ini",
                        key="konfirmasi_hapus_input",
                    )
                    if st.form_submit_button(
                        "🗑️ Hapus Pesanan",
                        width="stretch",
                        key="btn_hapus_pesanan",
                    ):
                        if not konfirmasi_hapus:
                            st.warning("Centang konfirmasi penghapusan terlebih dahulu.")
                        else:
                            try:
                                database.hapus_pesanan(kode_hapus)
                                muat_data_tercache.clear()
                                st.success(f"Pesanan {kode_hapus} berhasil dihapus.")
                                st.rerun()
                            except DatabaseError as e:
                                st.error(f"Gagal menghapus pesanan: {e}")
        else:
            st.info("Belum ada data pemesanan makanan.")
