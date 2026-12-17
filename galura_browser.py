
import streamlit as st

HTML = """
<div id="galura-fetcher">
    <button id="fetch-button">
        Ambil Data dari GALURA
    </button>
    <p id="fetch-status">
        Klik tombol untuk mengambil data melalui browser.
    </p>
</div>
"""

CSS = """
#galura-fetcher {
    font-family: sans-serif;
    padding: 8px 0;
}
#fetch-button {
    background: #087e69;
    color: white;
    border: none;
    padding: 12px 20px;
    border-radius: 8px;
    font-size: 15px;
    cursor: pointer;
}
#fetch-button:disabled {
    opacity: .6;
    cursor: wait;
}
#fetch-status {
    font-size: 14px;
    margin-top: 12px;
}
"""

JS = r"""
export default function(component) {
    const { parentElement, setStateValue } = component;

    const button = parentElement.querySelector("#fetch-button");
    const status = parentElement.querySelector("#fetch-status");

    if (!button || !status) return;

    const API_URL = "https://galura.jabarprov.go.id/api/search";
    const PER_PAGE = 100;
    const MAX_PAGES = 1000;

    function findRows(obj, depth = 0) {
        if (!obj || depth > 8) return null;

        if (Array.isArray(obj)) {
            if (
                obj.length > 0 &&
                obj.some(x =>
                    x && typeof x === "object" &&
                    (
                        "name" in x ||
                        "title" in x ||
                        "dataset_name" in x
                    )
                )
            ) {
                return obj;
            }

            for (const item of obj) {
                const found = findRows(item, depth + 1);
                if (found) return found;
            }
        }

        if (typeof obj === "object") {
            for (const value of Object.values(obj)) {
                const found = findRows(value, depth + 1);
                if (found) return found;
            }
        }

        return null;
    }

    async function fetchPage(page) {
        const where = {
            category: ["dataset", "dataset_kabkot"],
            kode_wilayah: ["32"]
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
            const message = await response.text();
            throw new Error(
                "HTTP " + response.status + ": " +
                message.substring(0, 300)
            );
        }

        return await response.json();
    }

    button.onclick = async function() {
        button.disabled = true;
        status.textContent = "Menghubungi API GALURA...";

        try {
            let allRows = [];

            for (let page = 1; page <= MAX_PAGES; page++) {
                status.textContent =
                    "Mengambil halaman " + page +
                    " — total data sementara: " + allRows.length;

                const payload = await fetchPage(page);
                const rows = findRows(payload);

                if (!rows || rows.length === 0) {
                    break;
                }

                allRows.push(...rows);

                if (rows.length < PER_PAGE) {
                    break;
                }

                // Memberi jeda agar tidak membebani API.
                await new Promise(resolve => setTimeout(resolve, 100));
            }

            if (allRows.length === 0) {
                throw new Error(
                    "API berhasil merespons, tetapi daftar dataset kosong."
                );
            }

            setStateValue("datasets", allRows);
            setStateValue("fetch_error", null);
            setStateValue("fetch_count", allRows.length);

            status.textContent =
                "Berhasil mengambil " + allRows.length + " dataset. " +
                "Mengirim data ke aplikasi Streamlit...";

        } catch (error) {
            const message = error.message || String(error);

            setStateValue("fetch_error", message);
            status.textContent = "Gagal: " + message;

        } finally {
            button.disabled = false;
        }
    };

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
