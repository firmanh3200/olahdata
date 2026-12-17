
import streamlit as st
import pandas as pd
import json
import io
import re
from datetime import datetime

# ============================================================
# 1. KONFIGURASI APLIKASI
# ============================================================

st.set_page_config(
    page_title="Klasifikasi Data GALURA",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

API_URL = "https://galura.jabarprov.go.id/api/search"

PER_PAGE = 100
MAX_PAGES = 1000

KATEGORI = [
    "Statistik",
    "Bukan Statistik",
    "Perlu Verifikasi"
]

# ============================================================
# 2. KOMPONEN JAVASCRIPT UNTUK MENGAMBIL DATA GALURA
# ============================================================
# Pengambilan data dilakukan dari browser pengguna.
# Dengan demikian, permintaan tidak berasal dari IP server
# Streamlit Community Cloud.
# ============================================================

HTML = """
<div id="galura-container">
    <button id="galura-fetch-button">
        Ambil Data dari GALURA
    </button>

    <div id="galura-progress">
        Siap mengambil data.
    </div>

    <div id="galura-progress-bar">
        <div id="galura-progress-fill"></div>
    </div>
</div>
"""

CSS = """
#galura-container {
    padding: 10px 0 15px 0;
    font-family: sans-serif;
}

#galura-fetch-button {
    background: #087e69;
    color: white;
    border: none;
    border-radius: 8px;
    padding: 12px 22px;
    font-size: 15px;
    font-weight: 600;
    cursor: pointer;
}

#galura-fetch-button:hover {
    background: #066653;
}

#galura-fetch-button:disabled {
    opacity: 0.6;
    cursor: wait;
}

#galura-progress {
    margin-top: 14px;
    font-size: 13px;
    color: var(--text-color);
}

#galura-progress-bar {
    margin-top: 8px;
    height: 8px;
    width: 100%;
    background: var(--secondary-background-color);
    border-radius: 10px;
    overflow: hidden;
}

#galura-progress-fill {
    height: 100%;
    width: 0%;
    background: #087e69;
    transition: width 0.2s ease;
}
"""

JS = r"""
export default function(component) {

    const {
        parentElement,
        setStateValue
    } = component;

    const button = parentElement.querySelector(
        "#galura-fetch-button"
    );

    const status = parentElement.querySelector(
        "#galura-progress"
    );

    const progressFill = parentElement.querySelector(
        "#galura-progress-fill"
    );

    if (!button || !status || !progressFill) {
        return;
    }

    const API_URL =
        "https://galura.jabarprov.go.id/api/search";

    const PER_PAGE = 100;
    const MAX_PAGES = 1000;

    function showProgress(message, percent) {
        status.textContent = message;

        progressFill.style.width =
            Math.min(100, Math.max(0, percent)) + "%";
    }

    // --------------------------------------------------------
    // Mencari daftar dataset di dalam respons JSON
    // --------------------------------------------------------

    function findDatasetList(obj, depth = 0) {

        if (!obj || depth > 10) {
            return null;
        }

        if (Array.isArray(obj)) {

            const valid = obj.some(item =>
                item &&
                typeof item === "object" &&
                (
                    "name" in item ||
                    "title" in item ||
                    "dataset_name" in item
                )
            );

            if (valid) {
                return obj;
            }

            return null;
        }

        if (typeof obj !== "object") {
            return null;
        }

        const preferredKeys = [
            "data",
            "results",
            "items",
            "records",
            "datasets",
            "list"
        ];

        for (const key of preferredKeys) {

            if (key in obj) {

                const found = findDatasetList(
                    obj[key],
                    depth + 1
                );

                if (found) {
                    return found;
                }
            }
        }

        for (const [key, value] of Object.entries(obj)) {

            if (preferredKeys.includes(key)) {
                continue;
            }

            const found = findDatasetList(
                value,
                depth + 1
            );

            if (found) {
                return found;
            }
        }

        return null;
    }

    // --------------------------------------------------------
    // Mencari informasi jumlah halaman dari respons API
    // --------------------------------------------------------

    function findTotalPages(obj, depth = 0) {

        if (!obj || typeof obj !== "object" || depth > 8) {
            return null;
        }

        const keys = [
            "total_pages",
            "totalPages",
            "last_page",
            "lastPage",
            "pages"
        ];

        for (const key of keys) {

            const value = obj[key];

            if (
                keys.includes(key) &&
                Number.isFinite(Number(value)) &&
                Number(value) >= 1
            ) {
                return Number(value);
            }
        }

        for (const value of Object.values(obj)) {

            if (value && typeof value === "object") {

                const result = findTotalPages(
                    value,
                    depth + 1
                );

                if (result) {
                    return result;
                }
            }
        }

        return null;
    }

    // --------------------------------------------------------
    // Mengambil satu halaman API
    // --------------------------------------------------------

    async function fetchPage(page) {

        const where = {
            category: [
                "dataset",
                "dataset_kabkot"
            ],
            kode_wilayah: [
                "32"
            ]
        };

        const params = new URLSearchParams({
            q: "",
            sort: "mdate:desc",
            page: String(page),
            per_page: String(PER_PAGE),
            where: JSON.stringify(where)
        });

        const response = await fetch(
            API_URL + "?" + params.toString(),
            {
                method: "GET",
                headers: {
                    "Accept": "application/json"
                },
                credentials: "omit"
            }
        );

        if (!response.ok) {

            const body = await response.text();

            throw new Error(
                "HTTP " + response.status +
                " - " + body.substring(0, 300)
            );
        }

        return await response.json();
    }

    // --------------------------------------------------------
    // Proses pengambilan seluruh halaman
    // --------------------------------------------------------

    async function fetchAllData() {

        button.disabled = true;

        showProgress(
            "Menghubungi API GALURA...",
            0
        );

        try {

            let allRows = [];
            let totalPages = null;

            for (
                let page = 1;
                page <= MAX_PAGES;
                page++
            ) {

                const payload = await fetchPage(page);

                const rows = findDatasetList(payload);

                if (!rows) {

                    if (page === 1) {
                        throw new Error(
                            "Struktur respons API tidak dikenali. " +
                            "Daftar dataset tidak ditemukan."
                        );
                    }

                    break;
                }

                if (rows.length === 0) {
                    break;
                }

                allRows.push(...rows);

                if (totalPages === null) {
                    totalPages = findTotalPages(payload);
                }

                let percent = 0;

                if (totalPages) {
                    percent = page / totalPages * 100;
                } else {
                    percent = Math.min(
                        95,
                        page / MAX_PAGES * 100
                    );
                }

                showProgress(
                    "Mengambil halaman " + page +
                    (totalPages
                        ? " dari " + totalPages
                        : "") +
                    " | Dataset terkumpul: " +
                    allRows.length.toLocaleString("id-ID"),
                    percent
                );

                if (totalPages && page >= totalPages) {
                    break;
                }

                if (!totalPages && rows.length < PER_PAGE) {
                    break;
                }

                await new Promise(
                    resolve => setTimeout(resolve, 100)
                );
            }

            if (allRows.length === 0) {
                throw new Error(
                    "Tidak ada dataset yang berhasil diambil."
                );
            }

            showProgress(
                "Pengambilan selesai. " +
                allRows.length.toLocaleString("id-ID") +
                " dataset berhasil diperoleh.",
                100
            );

            // Kirim hasil ke Python Streamlit
            setStateValue("datasets", allRows);
            setStateValue("fetch_error", "");
            setStateValue("fetch_count", allRows.length);
            setStateValue(
                "fetch_timestamp",
                new Date().toISOString()
            );

        } catch (error) {

            const message =
                error && error.message
                    ? error.message
                    : String(error);

            showProgress(
                "GAGAL: " + message,
                0
            );

            setStateValue("fetch_error", message);

        } finally {

            button.disabled = false;
        }
    }

    button.onclick = fetchAllData;

    return () => {
        button.onclick = null;
    };
}
"""

galura_component = st.components.v2.component(
    "galura_browser_fetcher",
    html=HTML,
    css=CSS,
    js=JS
)

# ============================================================
# 3. KAMUS KLASIFIKASI
# ============================================================

STATISTIC_WORDS = [
    "jumlah",
    "persentase",
    "prosentase",
    "proporsi",
    "rasio",
    "indeks",
    "rata-rata",
    "rerata",
    "tingkat",
    "distribusi",
    "prevalensi",
    "pertumbuhan",
    "produktivitas",
    "perbandingan",
    "persentase penduduk",
    "angka kemiskinan",
    "angka pengangguran",
    "laju pertumbuhan",
    "tingkat pendidikan",
    "tingkat partisipasi"
]

AGGREGATE_WORDS = [
    "berdasarkan kecamatan",
    "berdasarkan kabupaten",
    "berdasarkan kota",
    "menurut kecamatan",
    "menurut kabupaten",
    "menurut kota",
    "per kecamatan",
    "per kabupaten",
    "per kota",
    "per tahun",
    "per bulan",
    "menurut jenis kelamin",
    "menurut kelompok umur",
    "menurut golongan",
    "menurut kategori",
    "rekapitulasi",
    "agregat",
    "tabulasi",
    "series",
    "time series"
]

RAW_WORDS = [
    "data individu",
    "data perorangan",
    "data mentah",
    "record individual",
    "catatan transaksi",
    "register administrasi",
    "daftar individual",
    "data mikro",
    "microdata",
    "identitas individu",
    "data nominatif"
]

ADMIN_WORDS = [
    "nik",
    "nomor induk kependudukan",
    "nip",
    "nama lengkap",
    "alamat lengkap",
    "nomor telepon pribadi",
    "nomor identitas",
    "nomor kartu keluarga",
    "tanggal lahir individu",
    "nomor dokumen",
    "daftar nama pegawai",
    "daftar nama penduduk",
    "daftar nama siswa",
    "daftar nama pasien"
]

# ============================================================
# 4. FUNGSI NORMALISASI DATA
# ============================================================

def clean_text(value):

    if value is None:
        return ""

    if isinstance(value, list):

        return ", ".join(
            clean_text(x)
            for x in value
        )

    if isinstance(value, dict):

        return json.dumps(
            value,
            ensure_ascii=False
        )

    return str(value).strip()


def get_field(row, possible_names):

    if not isinstance(row, dict):
        return ""

    for name in possible_names:

        if name in row:
            return clean_text(row.get(name))

    return ""


def normalize_data(raw_data):

    hasil = []

    for item in raw_data:

        if not isinstance(item, dict):
            continue

        nama = get_field(
            item,
            [
                "name",
                "title",
                "dataset_name",
                "nama_dataset",
                "judul"
            ]
        )

        deskripsi = get_field(
            item,
            [
                "description",
                "deskripsi",
                "abstract",
                "summary",
                "keterangan"
            ]
        )

        topik = get_field(
            item,
            [
                "topic_name",
                "topic",
                "topik",
                "tema"
            ]
        )

        instansi = get_field(
            item,
            [
                "organization_name",
                "organization",
                "organisasi",
                "nama_instansi",
                "opd"
            ]
        )

        kategori_api = get_field(
            item,
            [
                "category",
                "kategori"
            ]
        )

        kode_wilayah = get_field(
            item,
            [
                "kode_wilayah",
                "region_code"
            ]
        )

        tags = get_field(
            item,
            [
                "tags",
                "tag"
            ]
        )

        tanggal = get_field(
            item,
            [
                "mdate",
                "updated_at",
                "modified",
                "created_at"
            ]
        )

        status = get_field(
            item,
            [
                "status"
            ]
        )

        if not nama:
            nama = "(Nama dataset tidak tersedia)"

        hasil.append({
            "Nama Dataset": nama,
            "Deskripsi": deskripsi,
            "Topik": topik,
            "Instansi": instansi,
            "Kategori API": kategori_api,
            "Kode Wilayah": kode_wilayah,
            "Tags": tags,
            "Tanggal Pembaruan": tanggal,
            "Status API": status
        })

    return pd.DataFrame(hasil)


# ============================================================
# 5. FUNGSI KLASIFIKASI DATA STATISTIK
# ============================================================

def classify_dataset(row):

    nama = clean_text(
        row.get("Nama Dataset", "")
    ).lower()

    deskripsi = clean_text(
        row.get("Deskripsi", "")
    ).lower()

    topik = clean_text(
        row.get("Topik", "")
    ).lower()

    tags = clean_text(
        row.get("Tags", "")
    ).lower()

    teks = " ".join([
        nama,
        deskripsi,
        topik,
        tags
    ])

    skor = 0
    alasan = []

    # -----------------------------------------
    # Indikasi statistik
    # -----------------------------------------

    statistik = [
        kata for kata in STATISTIC_WORDS
        if kata in teks
    ]

    if statistik:
        skor += 2
        alasan.append(
            "Memuat indikator statistik: " +
            ", ".join(statistik[:5])
        )

    # -----------------------------------------
    # Indikasi data agregat
    # -----------------------------------------

    agregat = [
        kata for kata in AGGREGATE_WORDS
        if kata in teks
    ]

    if agregat:
        skor += 3
        alasan.append(
            "Mengandung karakteristik agregasi atau tabulasi"
        )

    # -----------------------------------------
    # Indikasi data mentah/mikro
    # -----------------------------------------

    mentah = [
        kata for kata in RAW_WORDS
        if kata in teks
    ]

    if mentah:
        skor -= 4
        alasan.append(
            "Terindikasi data mentah atau data individual"
        )

    # -----------------------------------------
    # Indikasi administrasi individual
    # -----------------------------------------

    administrasi = [
        kata for kata in ADMIN_WORDS
        if kata in teks
    ]

    if administrasi:
        skor -= 4
        alasan.append(
            "Terindikasi memuat identitas atau catatan administrasi individual"
        )

    # -----------------------------------------
    # Pengambilan keputusan
    # -----------------------------------------

    if mentah or administrasi:

        klasifikasi = "Perlu Verifikasi"

    elif skor >= 3:

        klasifikasi = "Statistik"

    elif skor <= -2:

        klasifikasi = "Bukan Statistik"

    else:

        klasifikasi = "Perlu Verifikasi"

    if not alasan:
        alasan.append(
            "Informasi belum cukup untuk menentukan klasifikasi"
        )

    return pd.Series({
        "Klasifikasi Otomatis": klasifikasi,
        "Skor Klasifikasi": skor,
        "Alasan Klasifikasi": "; ".join(alasan)
    })


def run_classification(df):

    if df.empty:
        return df

    hasil = df.apply(
        classify_dataset,
        axis=1
    )

    return pd.concat(
        [
            df.reset_index(drop=True),
            hasil.reset_index(drop=True)
        ],
        axis=1
    )


# ============================================================
# 6. FUNGSI EKSPOR EXCEL
# ============================================================

def create_excel(data):

    output = io.BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        data.to_excel(
            writer,
            index=False,
            sheet_name="Seluruh Dataset"
        )

        statistik = data[
            data["Klasifikasi Final"] == "Statistik"
        ]

        bukan = data[
            data["Klasifikasi Final"] == "Bukan Statistik"
        ]

        verifikasi = data[
            data["Klasifikasi Final"] == "Perlu Verifikasi"
        ]

        statistik.to_excel(
            writer,
            index=False,
            sheet_name="Data Statistik"
        )

        bukan.to_excel(
            writer,
            index=False,
            sheet_name="Bukan Statistik"
        )

        verifikasi.to_excel(
            writer,
            index=False,
            sheet_name="Perlu Verifikasi"
        )

        ringkasan = (
            data["Klasifikasi Final"]
            .value_counts()
            .rename_axis("Klasifikasi")
            .reset_index(name="Jumlah Dataset")
        )

        ringkasan.to_excel(
            writer,
            index=False,
            sheet_name="Ringkasan"
        )

        # Pengaturan lebar kolom
        for worksheet in writer.sheets.values():

            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = (
                worksheet.dimensions
            )

            for column_cells in worksheet.columns:

                max_length = 0

                column_letter = (
                    column_cells[0].column_letter
                )

                for cell in column_cells:

                    try:
                        max_length = max(
                            max_length,
                            len(str(cell.value or ""))
                        )
                    except Exception:
                        pass

                worksheet.column_dimensions[
                    column_letter
                ].width = min(
                    max(max_length + 2, 12),
                    50
                )

    output.seek(0)

    return output


# ============================================================
# 7. HEADER APLIKASI
# ============================================================

st.title("📊 Klasifikasi Dataset GALURA")

st.caption(
    "Identifikasi awal data statistik dan bukan statistik "
    "pada Open Data Jawa Barat."
)

st.markdown(
    """
    Aplikasi ini membantu mengidentifikasi karakteristik
    dataset berdasarkan nama, deskripsi, topik, dan tag.

    Hasil klasifikasi otomatis merupakan rekomendasi awal
    yang tetap memerlukan verifikasi substantif.
    """
)

st.divider()


# ============================================================
# 8. SIDEBAR
# ============================================================

with st.sidebar:

    st.header("Pengaturan")

    st.markdown(
        """
        **Sumber data**

        GALURA Open Data Jawa Barat

        **Wilayah**

        Provinsi Jawa Barat (32)

        **Kategori API**

        - dataset
        - dataset_kabkot
        """
    )

    st.divider()

    st.markdown(
        """
        **Kategori klasifikasi**

        - Statistik
        - Bukan Statistik
        - Perlu Verifikasi
        """
    )

    st.caption(
        "Klasifikasi otomatis menggunakan pendekatan "
        "berbasis kata kunci dan karakteristik dataset."
    )


# ============================================================
# 9. PENGAMBILAN DATA DARI BROWSER
# ============================================================

st.subheader("1. Pengambilan Data")

st.info(
    "Klik tombol berikut untuk mengambil data langsung "
    "dari API GALURA melalui browser Anda."
)

# Pastikan komponen memiliki atribut state yang tersedia
hasil_browser = galura_component(
    key="galura_browser_fetch",
    default={
        "datasets": [],
        "fetch_error": "",
        "fetch_count": 0,
        "fetch_timestamp": ""
    },
    on_datasets_change=lambda: None,
    on_fetch_error_change=lambda: None,
    on_fetch_count_change=lambda: None,
    on_fetch_timestamp_change=lambda: None
)

# Simpan data yang diterima dari browser
if getattr(hasil_browser, "datasets", None):

    data_baru = hasil_browser.datasets

    if isinstance(data_baru, list) and len(data_baru) > 0:

        st.session_state["galura_raw_data"] = data_baru

        st.session_state["galura_fetch_timestamp"] = (
            getattr(
                hasil_browser,
                "fetch_timestamp",
                ""
            )
        )

        st.session_state["galura_fetch_count"] = len(
            data_baru
        )

# Tampilkan error
error_browser = getattr(
    hasil_browser,
    "fetch_error",
    ""
)

if error_browser:

    st.error(
        "Gagal mengambil data GALURA: " +
        str(error_browser)
    )

# Informasi data
if "galura_raw_data" in st.session_state:

    jumlah_raw = len(
        st.session_state["galura_raw_data"]
    )

    st.success(
        f"{jumlah_raw:,} dataset telah tersedia "
        "di sesi aplikasi."
    )

    waktu_ambil = st.session_state.get(
        "galura_fetch_timestamp",
        ""
    )

    if waktu_ambil:
        st.caption(
            "Waktu pengambilan: " + waktu_ambil
        )

else:

    st.warning(
        "Belum ada data. Silakan klik tombol "
        "'Ambil Data dari GALURA'."
    )

st.divider()


# ============================================================
# 10. NORMALISASI DAN KLASIFIKASI
# ============================================================

if "galura_raw_data" not in st.session_state:

    st.stop()

raw_data = st.session_state["galura_raw_data"]

if not raw_data:

    st.warning("Data GALURA kosong.")

    st.stop()

# Hindari klasifikasi ulang apabila data sumber tidak berubah
if (
    "galura_processed_data" not in st.session_state
    or st.session_state.get("galura_processed_source_count")
    != len(raw_data)
):

    with st.spinner(
        "Menormalisasi dan mengklasifikasikan dataset..."
    ):

        df_normal = normalize_data(raw_data)

        df_hasil = run_classification(df_normal)

        df_hasil["Klasifikasi Final"] = (
            df_hasil["Klasifikasi Otomatis"]
        )

        st.session_state["galura_processed_data"] = (
            df_hasil
        )

        st.session_state[
            "galura_processed_source_count"
        ] = len(raw_data)


df = st.session_state["galura_processed_data"].copy()


# ============================================================
# 11. DASHBOARD RINGKASAN
# ============================================================

st.subheader("2. Ringkasan Hasil Klasifikasi")

jumlah_total = len(df)

jumlah_statistik = (
    df["Klasifikasi Final"] == "Statistik"
).sum()

jumlah_bukan = (
    df["Klasifikasi Final"] == "Bukan Statistik"
).sum()

jumlah_verifikasi = (
    df["Klasifikasi Final"] == "Perlu Verifikasi"
).sum()

persentase_statistik = (
    jumlah_statistik / jumlah_total * 100
    if jumlah_total else 0
)

persentase_bukan = (
    jumlah_bukan / jumlah_total * 100
    if jumlah_total else 0
)

persentase_verifikasi = (
    jumlah_verifikasi / jumlah_total * 100
    if jumlah_total else 0
)

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Total Dataset",
    f"{jumlah_total:,}"
)

col2.metric(
    "Data Statistik",
    f"{jumlah_statistik:,}",
    f"{persentase_statistik:.1f}%"
)

col3.metric(
    "Bukan Statistik",
    f"{jumlah_bukan:,}",
    f"{persentase_bukan:.1f}%"
)

col4.metric(
    "Perlu Verifikasi",
    f"{jumlah_verifikasi:,}",
    f"{persentase_verifikasi:.1f}%"
)

st.divider()


# ============================================================
# 12. GRAFIK KLASIFIKASI
# ============================================================

st.subheader("3. Komposisi Klasifikasi")

ringkasan = pd.DataFrame({
    "Klasifikasi": [
        "Statistik",
        "Bukan Statistik",
        "Perlu Verifikasi"
    ],
    "Jumlah": [
        jumlah_statistik,
        jumlah_bukan,
        jumlah_verifikasi
    ]
})

col_chart1, col_chart2 = st.columns(2)

with col_chart1:

    st.markdown("**Jumlah berdasarkan klasifikasi**")

    st.bar_chart(
        ringkasan.set_index("Klasifikasi"),
        y="Jumlah"
    )

with col_chart2:

    st.markdown("**Persentase klasifikasi**")

    st.dataframe(
        pd.DataFrame({
            "Klasifikasi": [
                "Statistik",
                "Bukan Statistik",
                "Perlu Verifikasi"
            ],
            "Jumlah": [
                jumlah_statistik,
                jumlah_bukan,
                jumlah_verifikasi
            ],
            "Persentase": [
                f"{persentase_statistik:.2f}%",
                f"{persentase_bukan:.2f}%",
                f"{persentase_verifikasi:.2f}%"
            ]
        }),
        hide_index=True,
        use_container_width=True
    )

st.divider()


# ============================================================
# 13. DISTRIBUSI DATA BERDASARKAN INSTANSI
# ============================================================

st.subheader("4. Distribusi Dataset per Instansi")

if "Instansi" in df.columns:

    distribusi = (
        df["Instansi"]
        .replace("", "Instansi tidak diketahui")
        .value_counts()
        .head(20)
        .rename_axis("Instansi")
        .reset_index(name="Jumlah Dataset")
    )

    st.dataframe(
        distribusi,
        use_container_width=True,
        hide_index=True
    )


st.divider()


# ============================================================
# 14. FILTER DATASET
# ============================================================

st.subheader("5. Daftar Dataset")

col_filter1, col_filter2 = st.columns(2)

with col_filter1:

    pilihan_klasifikasi = st.multiselect(
        "Filter klasifikasi",
        options=KATEGORI,
        default=KATEGORI
    )

with col_filter2:

    daftar_instansi = sorted(
        [
            x for x in df["Instansi"].dropna().unique()
            if str(x).strip()
        ]
    )

    pilihan_instansi = st.multiselect(
        "Filter instansi",
        options=daftar_instansi,
        default=[]
    )

kata_kunci = st.text_input(
    "Cari nama dataset, deskripsi, topik, atau tag"
)

df_filter = df.copy()

if pilihan_klasifikasi:

    df_filter = df_filter[
        df_filter["Klasifikasi Final"].isin(
            pilihan_klasifikasi
        )
    ]

if pilihan_instansi:

    df_filter = df_filter[
        df_filter["Instansi"].isin(
            pilihan_instansi
        )
    ]

if kata_kunci:

    kolom_pencarian = [
        "Nama Dataset",
        "Deskripsi",
        "Topik",
        "Instansi",
        "Tags"
    ]

    mask = pd.Series(
        False,
        index=df_filter.index
    )

    for kolom in kolom_pencarian:

        mask |= (
            df_filter[kolom]
            .fillna("")
            .astype(str)
            .str.contains(
                kata_kunci,
                case=False,
                regex=False
            )
        )

    df_filter = df_filter[mask]

st.caption(
    f"Menampilkan {len(df_filter):,} dari "
    f"{jumlah_total:,} dataset."
)

kolom_tampil = [
    "Nama Dataset",
    "Instansi",
    "Topik",
    "Kategori API",
    "Klasifikasi Otomatis",
    "Klasifikasi Final",
    "Alasan Klasifikasi"
]

st.dataframe(
    df_filter[
        [
            kolom for kolom in kolom_tampil
            if kolom in df_filter.columns
        ]
    ],
    use_container_width=True,
    hide_index=True,
    height=450
)


st.divider()


# ============================================================
# 15. VERIFIKASI DAN KOREKSI MANUAL
# ============================================================

st.subheader("6. Verifikasi dan Koreksi Klasifikasi")

st.markdown(
    """
    Hasil klasifikasi otomatis dapat dikoreksi oleh petugas.
    Gunakan kolom **Klasifikasi Final** untuk menetapkan
    klasifikasi yang telah diverifikasi.
    """
)

st.warning(
    "Klasifikasi otomatis bukan keputusan final. "
    "Pastikan substansi dataset diperiksa sebelum "
    "menetapkan klasifikasi."
)

df_edit = df.copy()

# Tambahkan nomor urut agar identitas baris tetap tersedia
df_edit.insert(
    0,
    "Nomor",
    range(1, len(df_edit) + 1)
)

kolom_edit = [
    "Nomor",
    "Nama Dataset",
    "Instansi",
    "Klasifikasi Otomatis",
    "Klasifikasi Final",
    "Alasan Klasifikasi"
]

df_edit = df_edit[kolom_edit]

hasil_edit = st.data_editor(
    df_edit,
    use_container_width=True,
    hide_index=True,
    height=500,
    disabled=[
        "Nomor",
        "Nama Dataset",
        "Instansi",
        "Klasifikasi Otomatis",
        "Alasan Klasifikasi"
    ],
    column_config={
        "Klasifikasi Final": st.column_config.SelectboxColumn(
            "Klasifikasi Final",
            options=KATEGORI,
            required=True
        )
    },
    key="editor_klasifikasi_galura"
)

if st.button(
    "💾 Simpan Hasil Verifikasi",
    type="primary"
):

    for index, row in hasil_edit.iterrows():

        nomor = int(row["Nomor"]) - 1

        if 0 <= nomor < len(df):

            df.at[
                nomor,
                "Klasifikasi Final"
            ] = row["Klasifikasi Final"]

    st.session_state["galura_processed_data"] = df

    st.success(
        "Hasil verifikasi berhasil disimpan "
        "dalam sesi aplikasi."
    )

    st.rerun()


st.divider()


# ============================================================
# 16. EKSPOR EXCEL
# ============================================================

st.subheader("7. Unduh Hasil Klasifikasi")

st.markdown(
    """
    File Excel berisi:

    1. Seluruh Dataset
    2. Data Statistik
    3. Bukan Statistik
    4. Perlu Verifikasi
    5. Ringkasan
    """
)

excel_file = create_excel(df)

st.download_button(
    label="📥 Unduh Hasil Klasifikasi Excel",
    data=excel_file,
    file_name=(
        "Hasil_Klasifikasi_GALURA_"
        + datetime.now().strftime("%Y%m%d_%H%M%S")
        + ".xlsx"
    ),
    mime=(
        "application/vnd.openxmlformats-officedocument."
        "spreadsheetml.sheet"
    ),
    type="primary"
)


# ============================================================
# 17. CATATAN METODOLOGI
# ============================================================

with st.expander("Catatan Metodologi Klasifikasi"):

    st.markdown(
        """
        ### Dasar konseptual

        Klasifikasi perlu mempertimbangkan substansi data,
        bukan sekadar keberadaan angka atau kata tertentu.

        **Data statistik** pada prinsipnya merupakan data
        yang dihasilkan melalui kegiatan statistik untuk
        menggambarkan karakteristik suatu populasi atau
        fenomena, termasuk hasil pengolahan dan penyajian
        data administrasi untuk tujuan statistik.

        **Data bukan statistik** dapat berupa catatan
        administrasi, daftar individu, register, dokumen,
        atau informasi operasional yang belum diolah
        menjadi informasi statistik.

        ### Prinsip penting

        - Data administrasi dapat menjadi sumber data statistik.
        - Data yang memiliki angka belum tentu merupakan data statistik.
        - Data agregat belum otomatis memenuhi seluruh
          persyaratan kegiatan statistik.
        - Dataset perlu diperiksa berdasarkan tujuan,
          unit analisis, metode pengumpulan, pengolahan,
          dan penyajiannya.

        ### Dasar regulasi untuk pemeriksaan lebih lanjut

        - Undang-Undang Nomor 16 Tahun 1997 tentang Statistik.
        - Peraturan BPS Nomor 5 Tahun 2020 tentang Petunjuk
          Teknis Metadata Statistik.
        - Peraturan BPS Nomor 4 Tahun 2020 tentang Petunjuk
          Teknis Standar Data Statistik.
        - Peraturan BPS Nomor 10 Tahun 2023 tentang
          Standar Data Statistik.

        ### Batasan aplikasi

        Klasifikasi dalam aplikasi ini menggunakan
        pendekatan kata kunci dan bukan pemeriksaan
        metodologi statistik secara menyeluruh.

        Hasilnya harus diperlakukan sebagai klasifikasi
        awal dan divalidasi oleh petugas yang berwenang.
        """
    )


st.caption(
    "Aplikasi Klasifikasi Dataset GALURA | "
    "Provinsi Jawa Barat"
)
