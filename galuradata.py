
import streamlit as st
import pandas as pd
import requests
import json
import re
import time
from io import BytesIO
from datetime import datetime

# =========================================================
# KONFIGURASI APLIKASI
# =========================================================

st.set_page_config(
    page_title="GALURA Statistical Data Classifier",
    page_icon="📊",
    layout="wide"
)

API_URL = "https://galura.jabarprov.go.id/api/search"

DEFAULT_PER_PAGE = 100

# =========================================================
# CSS
# =========================================================

st.markdown("""
<style>
.main {
    background-color: #f7f9fc;
}
.metric-card {
    background: white;
    padding: 18px;
    border-radius: 12px;
    border: 1px solid #e5e7eb;
}
.stButton button {
    border-radius: 8px;
    font-weight: 600;
}
</style>
""", unsafe_allow_html=True)

# =========================================================
# JUDUL
# =========================================================

st.title("📊 GALURA Statistical Data Classifier")

st.markdown("""
Aplikasi klasifikasi dataset Open Data Jawa Barat
berdasarkan konsep statistik resmi BPS.

**Kategori klasifikasi:**
- 🟢 Statistik
- 🔴 Bukan Statistik
- 🟡 Perlu Verifikasi
""")

st.divider()

# =========================================================
# FUNGSI PENCARIAN DATA DALAM RESPONSE API
# =========================================================

def find_dataset_list(obj):
    """
    Mencari daftar dataset dalam berbagai bentuk
    struktur JSON API.
    """

    candidates = []

    def recursive_search(x):

        if isinstance(x, list):
            if x and all(isinstance(i, dict) for i in x):
                if any(
                    any(k in i for k in [
                        "name", "title", "dataset_name"
                    ])
                    for i in x
                ):
                    candidates.append(x)

            for item in x:
                recursive_search(item)

        elif isinstance(x, dict):
            for value in x.values():
                recursive_search(value)

    recursive_search(obj)

    if candidates:
        return max(candidates, key=len)

    return []


def find_total(obj):
    """
    Membaca total data dari metadata pagination API.
    """

    keys = [
        "total_data",
        "total",
        "total_records",
        "total_items",
        "total_count"
    ]

    def recursive_search(x):

        if isinstance(x, dict):
            for key in keys:
                value = x.get(key)

                if isinstance(value, (int, float)):
                    return int(value)

            for value in x.values():
                result = recursive_search(value)

                if result is not None:
                    return result

        return None

    return recursive_search(obj)


def get_field(item, fields, default=""):

    for field in fields:
        value = item.get(field)

        if value is not None:
            if isinstance(value, (str, int, float)):
                return str(value)

            if isinstance(value, list):
                return ", ".join(map(str, value))

    return default


# =========================================================
# MENGAMBIL DATA API
# =========================================================

def fetch_galura(per_page=100, max_pages=1000):

    all_data = []
    page = 1
    total_data = None

    progress = st.progress(0)
    status = st.empty()

    session = requests.Session()

    session.headers.update({
        "User-Agent": "Mozilla/5.0 GALURA-Data-Classifier",
        "Accept": "application/json"
    })

    while page <= max_pages:

        params = {
            "q": "",
            "sort": "mdate:desc",
            "page": page,
            "per_page": per_page,
            "where": json.dumps({
                "category": [
                    "dataset",
                    "dataset_kabkot"
                ],
                "kode_wilayah": ["32"]
            }, separators=(",", ":"))
        }

        status.info(f"Mengambil halaman {page}...")

        try:
            response = session.get(
                API_URL,
                params=params,
                timeout=60
            )

            response.raise_for_status()

            result = response.json()

            if page == 1:
                total_data = find_total(result)

            records = find_dataset_list(result)

            if not records:
                break

            all_data.extend(records)

            if total_data:
                progress.progress(
                    min(len(all_data) / total_data, 1.0)
                )

                if len(all_data) >= total_data:
                    break

            elif len(records) < per_page:
                break

            page += 1

            # Mengurangi beban permintaan ke server
            time.sleep(0.15)

        except requests.exceptions.RequestException as e:
            st.error(
                f"Gagal mengambil halaman {page}: {e}"
            )
            break

        except (ValueError, TypeError) as e:
            st.error(f"Format respons API tidak valid: {e}")
            break

    progress.empty()
    status.empty()

    # Menghilangkan duplikasi berdasarkan ID atau URL
    unique = {}

    for item in all_data:
        key = (
            str(item.get("id"))
            if item.get("id") is not None
            else str(item.get("slug") or item.get("name"))
        )

        unique[key] = item

    return list(unique.values()), total_data


# =========================================================
# NORMALISASI DATASET
# =========================================================

def normalize_data(raw_data):

    rows = []

    for item in raw_data:

        name = get_field(
            item,
            ["name", "title", "dataset_name"]
        )

        description = get_field(
            item,
            ["description", "notes", "abstract"]
        )

        organization = get_field(
            item,
            [
                "organization_name",
                "organization",
                "publisher_name"
            ]
        )

        topic = get_field(
            item,
            ["topic_name", "topic", "category_name"]
        )

        tags = get_field(
            item,
            ["tags", "tag"]
        )

        dimension = get_field(
            item,
            ["dimension", "temporal", "tahun"]
        )

        category = get_field(
            item,
            ["category"]
        )

        wilayah = get_field(
            item,
            ["kode_wilayah", "wilayah"]
        )

        dataset_id = get_field(
            item,
            ["id", "slug"]
        )

        rows.append({
            "ID": dataset_id,
            "Nama Dataset": name,
            "Deskripsi": description,
            "Produsen Data": organization,
            "Urusan/Topik": topic,
            "Tags": tags,
            "Periode": dimension,
            "Kategori API": category,
            "Kode Wilayah": wilayah
        })

    return pd.DataFrame(rows)


# =========================================================
# MESIN KLASIFIKASI
# =========================================================

STATISTIC_WORDS = [
    "jumlah",
    "persentase",
    "proporsi",
    "rasio",
    "indeks",
    "rata-rata",
    "tingkat",
    "distribusi",
    "prevalensi",
    "pertumbuhan",
    "produktivitas",
    "persentase penduduk",
    "angka harapan"
]

ADMIN_WORDS = [
    "daftar nama",
    "nama lengkap",
    "nomor induk",
    "nik",
    "nip",
    "register",
    "log aktivitas",
    "nomor surat",
    "daftar surat",
    "alamat lengkap",
    "identitas pribadi",
    "daftar penerima",
    "nomor dokumen"
]

AGGREGATE_WORDS = [
    "berdasarkan kecamatan",
    "berdasarkan kabupaten",
    "berdasarkan kabupaten/kota",
    "menurut kecamatan",
    "menurut kabupaten",
    "per kecamatan",
    "per kabupaten",
    "per kabupaten/kota",
    "per tahun",
    "menurut jenis kelamin",
    "menurut kelompok umur",
    "menurut golongan",
    "menurut kategori",
    "agregat",
    "rekapitulasi"
]

RAW_WORDS = [
    "data individu",
    "data perorangan",
    "data mentah",
    "record individual",
    "catatan transaksi",
    "register administrasi",
    "daftar individual"
]


def classify_dataset(row):

    title = str(row["Nama Dataset"]).lower()
    description = str(row["Deskripsi"]).lower()
    tags = str(row["Tags"]).lower()

    text = f"{title} {description} {tags}"

    score = 0
    reasons = []

    # 1. Identifikasi indikator kuantitatif

    statistical_hits = [
        word for word in STATISTIC_WORDS
        if re.search(r"\b" + re.escape(word) + r"\b", title)
    ]

    if statistical_hits:
        score += 3
        reasons.append(
            "Judul mengandung karakteristik/indikator kuantitatif: "
            + ", ".join(statistical_hits)
        )

    # 2. Identifikasi agregasi

    aggregate_hits = [
        word for word in AGGREGATE_WORDS
        if word in text
    ]

    if aggregate_hits:
        score += 3
        reasons.append(
            "Terdapat indikasi pengelompokan atau agregasi data."
        )

    # 3. Identifikasi satuan pengukuran

    units = [
        "orang",
        "jiwa",
        "unit",
        "persen",
        "%",
        "dokumen",
        "rupiah",
        "kilometer",
        "hektar",
        "ton",
        "kasus",
        "rumah tangga",
        "usaha"
    ]

    unit_hits = [
        unit for unit in units
        if unit in text
    ]

    if unit_hits:
        score += 1
        reasons.append(
            "Ditemukan indikasi satuan pengukuran."
        )

    # 4. Identifikasi catatan individual

    admin_hits = [
        word for word in ADMIN_WORDS
        if word in text
    ]

    raw_hits = [
        word for word in RAW_WORDS
        if word in text
    ]

    if admin_hits:
        score -= 4
        reasons.append(
            "Terdapat indikasi data identitas atau register administrasi."
        )

    if raw_hits:
        score -= 4
        reasons.append(
            "Terdapat indikasi data mentah atau catatan individual."
        )

    # 5. Evaluasi deskripsi

    if len(description.strip()) < 30:
        reasons.append(
            "Deskripsi terlalu singkat untuk memastikan konsep data."
        )

    if not reasons:
        reasons.append(
            "Belum ditemukan informasi yang cukup untuk klasifikasi."
        )

    # KEPUTUSAN

    if admin_hits or raw_hits:
        classification = "Bukan Statistik"
        confidence = "Sedang"

    elif score >= 5:
        classification = "Statistik"
        confidence = "Sedang"

    elif score <= -3:
        classification = "Bukan Statistik"
        confidence = "Sedang"

    else:
        classification = "Perlu Verifikasi"
        confidence = "Rendah"

    return pd.Series({
        "Klasifikasi Otomatis": classification,
        "Skor": score,
        "Keyakinan": confidence,
        "Alasan Klasifikasi": "; ".join(reasons),
        "Klasifikasi Final": classification,
        "Status Verifikasi": "Belum Diverifikasi"
    })


# =========================================================
# SIDEBAR
# =========================================================

st.sidebar.title("⚙️ Pengaturan")

per_page = st.sidebar.selectbox(
    "Jumlah data per halaman API",
    [20, 50, 100],
    index=2
)

st.sidebar.markdown("---")

st.sidebar.info("""
**Sumber data**

GALURA Open Data Jawa Barat

Kategori:
- dataset
- dataset_kabkot

Kode wilayah:
32 (Jawa Barat)
""")

# =========================================================
# SINKRONISASI API
# =========================================================

if "df" not in st.session_state:
    st.session_state.df = pd.DataFrame()

if st.sidebar.button(
    "🔄 Sinkronisasi Data GALURA",
    type="primary",
    use_container_width=True
):

    with st.spinner("Mengambil seluruh dataset GALURA..."):

        raw, total = fetch_galura(per_page)

        if raw:

            df = normalize_data(raw)

            result = df.apply(
                classify_dataset,
                axis=1
            )

            df = pd.concat(
                [df, result],
                axis=1
            )

            st.session_state.df = df

            st.session_state.sync_time = datetime.now()

            st.session_state.api_total = total

            st.sidebar.success(
                f"{len(df):,} dataset berhasil dibaca."
            )

        else:
            st.sidebar.error(
                "Tidak ada dataset yang berhasil dibaca."
            )


# =========================================================
# DASHBOARD
# =========================================================

df = st.session_state.df

if df.empty:

    st.info(
        "Klik tombol Sinkronisasi Data GALURA "
        "untuk mulai mengambil dataset."
    )

    st.stop()

total = len(df)

stat = (
    df["Klasifikasi Final"] == "Statistik"
).sum()

nonstat = (
    df["Klasifikasi Final"] == "Bukan Statistik"
).sum()

verify = (
    df["Klasifikasi Final"] == "Perlu Verifikasi"
).sum()

st.subheader("Ringkasan Hasil Klasifikasi")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Dataset", f"{total:,}")
c2.metric("Statistik", f"{stat:,}")
c3.metric("Bukan Statistik", f"{nonstat:,}")
c4.metric("Perlu Verifikasi", f"{verify:,}")

# =========================================================
# GRAFIK
# =========================================================

st.divider()

left, right = st.columns(2)

with left:

    st.subheader("Komposisi Klasifikasi")

    chart = (
        df["Klasifikasi Final"]
        .value_counts()
        .rename_axis("Kategori")
        .reset_index(name="Jumlah")
    )

    st.bar_chart(
        chart.set_index("Kategori")
    )

with right:

    st.subheader("Klasifikasi Berdasarkan Produsen")

    produsen = (
        df.groupby(
            ["Produsen Data", "Klasifikasi Final"]
        )
        .size()
        .unstack(fill_value=0)
    )

    st.dataframe(
        produsen,
        use_container_width=True
    )

# =========================================================
# FILTER
# =========================================================

st.divider()

st.subheader("Eksplorasi Dataset")

f1, f2, f3 = st.columns(3)

with f1:

    pilihan = st.multiselect(
        "Klasifikasi",
        [
            "Statistik",
            "Bukan Statistik",
            "Perlu Verifikasi"
        ],
        default=[
            "Statistik",
            "Bukan Statistik",
            "Perlu Verifikasi"
        ]
    )

with f2:

    opd_list = sorted(
        df["Produsen Data"].dropna().unique()
    )

    opd = st.selectbox(
        "Produsen Data",
        ["Semua"] + list(opd_list)
    )

with f3:

    search = st.text_input(
        "Cari nama dataset"
    )

filtered = df[
    df["Klasifikasi Final"].isin(pilihan)
].copy()

if opd != "Semua":
    filtered = filtered[
        filtered["Produsen Data"] == opd
    ]

if search:
    filtered = filtered[
        filtered["Nama Dataset"].str.contains(
            search,
            case=False,
            na=False
        )
    ]

# =========================================================
# TABEL DATASET
# =========================================================

st.write(
    f"Menampilkan **{len(filtered):,} dataset**"
)

display_columns = [
    "ID",
    "Nama Dataset",
    "Produsen Data",
    "Urusan/Topik",
    "Klasifikasi Otomatis",
    "Klasifikasi Final",
    "Keyakinan",
    "Alasan Klasifikasi"
]

st.dataframe(
    filtered[display_columns],
    use_container_width=True,
    hide_index=True,
    height=500
)

# =========================================================
# VERIFIKASI MANUAL
# =========================================================

st.divider()

st.subheader("✍️ Verifikasi Klasifikasi Manual")

st.caption("""
Petugas dapat mengoreksi hasil klasifikasi otomatis.
Gunakan hasil pemeriksaan konsep, metode pengumpulan,
dan proses pengolahan data sebagai dasar keputusan.
""")

verify_df = df[
    df["Klasifikasi Final"] == "Perlu Verifikasi"
].copy()

if not verify_df.empty:

    st.write(
        f"Terdapat {len(verify_df)} dataset yang memerlukan verifikasi."
    )

    edited = st.data_editor(
        verify_df[
            [
                "ID",
                "Nama Dataset",
                "Produsen Data",
                "Klasifikasi Final",
                "Status Verifikasi"
            ]
        ],
        use_container_width=True,
        hide_index=True,
        disabled=[
            "ID",
            "Nama Dataset",
            "Produsen Data"
        ],
        column_config={
            "Klasifikasi Final": st.column_config.SelectboxColumn(
                "Klasifikasi Final",
                options=[
                    "Statistik",
                    "Bukan Statistik",
                    "Perlu Verifikasi"
                ]
            ),
            "Status Verifikasi": st.column_config.SelectboxColumn(
                "Status Verifikasi",
                options=[
                    "Belum Diverifikasi",
                    "Sudah Diverifikasi"
                ]
            )
        }
    )

    if st.button("💾 Simpan Hasil Verifikasi"):

        for _, row in edited.iterrows():

            mask = (
                df["ID"].astype(str)
                == str(row["ID"])
            )

            df.loc[
                mask,
                "Klasifikasi Final"
            ] = row["Klasifikasi Final"]

            df.loc[
                mask,
                "Status Verifikasi"
            ] = row["Status Verifikasi"]

        st.session_state.df = df

        st.success("Hasil verifikasi berhasil disimpan.")

        st.rerun()

else:
    st.success(
        "Tidak ada dataset berstatus Perlu Verifikasi "
        "berdasarkan klasifikasi saat ini."
    )

# =========================================================
# EKSPOR EXCEL
# =========================================================

st.divider()

st.subheader("📥 Ekspor Hasil Klasifikasi")

def to_excel(data):

    output = BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        data.to_excel(
            writer,
            index=False,
            sheet_name="Seluruh Dataset"
        )

        for category in [
            "Statistik",
            "Bukan Statistik",
            "Perlu Verifikasi"
        ]:

            subset = data[
                data["Klasifikasi Final"] == category
            ]

            subset.to_excel(
                writer,
                index=False,
                sheet_name=category[:31]
            )

        summary = (
            data["Klasifikasi Final"]
            .value_counts()
            .rename_axis("Klasifikasi")
            .reset_index(name="Jumlah Dataset")
        )

        summary.to_excel(
            writer,
            index=False,
            sheet_name="Rekapitulasi"
        )

    output.seek(0)

    return output.getvalue()


excel_data = to_excel(df)

st.download_button(
    label="⬇️ Download Hasil Klasifikasi Excel",
    data=excel_data,
    file_name="hasil_klasifikasi_galura.xlsx",
    mime=(
        "application/vnd.openxmlformats-officedocument."
        "spreadsheetml.sheet"
    ),
    type="primary"
)

st.caption(
    f"Terakhir diperbarui: "
    f"{st.session_state.get('sync_time', 'Belum tersedia')}"
)
