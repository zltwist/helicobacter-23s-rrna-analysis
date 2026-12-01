"""Generate the Indonesian project report from the pipeline's exported results."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parent
TABLES = ROOT / "output" / "tables"
FIGURES = ROOT / "output" / "figures"
REPORTS = ROOT / "output" / "reports"
REPORT_PATH = REPORTS / "laporan_projek_bioinformatika.docx"
BLUE = "1F4E79"
PALE_BLUE = "D9EAF7"
GRAY = "666666"

REFERENCES = [
    "[1] T. G. da S. Benigno et al., “Clarithromycin-resistant H. pylori primary "
    "strains and virulence genotypes in the Northeastern region of Brazil,” "
    "Revista do Instituto de Medicina Tropical de São Paulo, vol. 64, e47, "
    "2022, doi: 10.1590/S1678-9946202264047.",
    "[2] R. A. Hussein, M. T. S. Al-Ouqaili, and Y. H. Majeed, “Detection of "
    "clarithromycin resistance and 23SrRNA point mutations in clinical isolates "
    "of Helicobacter pylori isolates: Phenotypic and molecular methods,” Saudi "
    "Journal of Biological Sciences, vol. 29, no. 1, pp. 513–520, 2022, "
    "doi: 10.1016/j.sjbs.2021.09.024.",
    "[3] E. Kouhsari et al., “Heteroresistance to clarithromycin and "
    "metronidazole in patients with a Helicobacter pylori infection: a "
    "systematic review and meta-analysis,” Annals of Clinical Microbiology and "
    "Antimicrobials, vol. 21, art. 19, 2022, "
    "doi: 10.1186/s12941-022-00509-3.",
    "[4] S. Khoshnood et al., “Global Estimate of Clarithromycin Resistance in "
    "Clinical Isolates of Helicobacter pylori: a Systematic Review and "
    "Meta-Analysis,” Clinical Laboratory, vol. 69, no. 7, 2023, "
    "doi: 10.7754/Clin.Lab.2022.221032.",
    "[5] S. Datta, A. B. Khyriem, K. G. Lynrah, E. Marbaniang, and N. Topno, "
    "“Antimicrobial resistance pattern of Helicobacter pylori in patients "
    "evaluated for dyspeptic symptoms in North-Eastern India with focus on "
    "detection of clarithromycin resistance conferring point mutations A2143G "
    "and A2142G within bacterial 23S rRNA gene,” Indian Journal of Medical "
    "Microbiology, vol. 50, art. 100652, 2024, "
    "doi: 10.1016/j.ijmmb.2024.100652.",
    "[6] S. Morad Kasani et al., “Insights into Helicobacter pylori macrolide "
    "resistance: a comprehensive systematic review and meta-analysis,” "
    "Frontiers in Microbiology, vol. 15, art. 1481763, 2024, "
    "doi: 10.3389/fmicb.2024.1481763.",
    "[7] National Center for Biotechnology Information, “NCBI Nucleotide and "
    "Entrez E-utilities,” https://www.ncbi.nlm.nih.gov/ (diakses 1 Desember "
    "2026).",
    "[8] MAFFT, “MAFFT Multiple Sequence Alignment Software,” "
    "https://mafft.cbrc.jp/alignment/software/ (diakses 1 Desember 2026).",
]


def _read_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    required = [
        TABLES / "quality_control_summary.csv",
        TABLES / "mutation_summary.csv",
        TABLES / "mutation_results.csv",
        TABLES / "metadata.csv",
        ROOT / "data" / "raw" / "search_manifest.json",
        ROOT / "data" / "processed" / "aligned_sequences.fasta",
    ]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise FileNotFoundError(
            "Hasil pipeline belum lengkap; file berikut tidak ditemukan: "
            + ", ".join(missing)
        )
    qc = pd.read_csv(required[0])
    summary = pd.read_csv(required[1])
    mutations = pd.read_csv(required[2])
    metadata = pd.read_csv(required[3])
    manifest = json.loads(required[4].read_text(encoding="utf-8"))
    return qc, summary, mutations, metadata, manifest


def _shade_cell(cell, fill: str) -> None:
    properties = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    properties.append(shading)


def _set_repeat_table_header(row) -> None:
    properties = row._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    properties.append(repeat)


def _add_page_field(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instruction)
    run._r.append(end)


def _add_table(
    document: Document,
    headers: list[str],
    rows: list[list],
    caption: str | None = None,
) -> None:
    if caption:
        _add_caption(document, caption)
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    header = table.rows[0]
    _set_repeat_table_header(header)
    for cell, label in zip(header.cells, headers):
        cell.text = str(label)
        _shade_cell(cell, BLUE)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for paragraph in cell.paragraphs:
            for run in paragraph.runs:
                run.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)
                run.font.size = Pt(9)
    for values in rows:
        cells = table.add_row().cells
        for cell, value in zip(cells, values):
            cell.text = "" if pd.isna(value) else str(value)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.size = Pt(8.5)
    document.add_paragraph()


def _add_caption(document: Document, text: str) -> None:
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    run.italic = True
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor.from_string(GRAY)


def _add_figure(document: Document, filename: str, caption: str, width=6.15) -> None:
    path = FIGURES / filename
    if not path.exists():
        document.add_paragraph(f"[Gambar tidak ditemukan: {filename}]")
        return
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Inches(width))
    _add_caption(document, caption)


def _draw_workflow() -> Path:
    path = FIGURES / "research_workflow.png"
    labels = [
        "Pencarian Entrez\nNCBI GenBank",
        "Unduh GenBank\n+ metadata",
        "Validasi organisme,\nanotasi, sekuens",
        "QC panjang,\nkarakter, orientasi",
        "Deduplikasi\n+ referensi",
        "MSA MAFFT\n61 sekuens",
        "Pemetaan posisi\nA2142/A2143",
        "Statistik, grafik,\nekspor dan interpretasi",
    ]
    fig, ax = plt.subplots(figsize=(12, 4.2))
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 2)
    ax.axis("off")
    positions = [(i, 1.35 if i < 4 else 0.45) for i in range(4)]
    positions += [(i, 0.45) for i in range(4, 8)]
    for index, (x, y) in enumerate(positions):
        x = x if index < 4 else 7 - x
        ax.text(
            x + 0.5,
            y,
            labels[index],
            ha="center",
            va="center",
            fontsize=9,
            bbox={
                "boxstyle": "round,pad=0.55",
                "facecolor": "#D9EAF7",
                "edgecolor": "#1F4E79",
                "linewidth": 1.4,
            },
        )
    for i in range(3):
        ax.annotate(
            "",
            xy=(i + 1.0, 1.35),
            xytext=(i + 0.82, 1.35),
            arrowprops={"arrowstyle": "->", "color": "#1F4E79", "lw": 1.5},
        )
    ax.annotate(
        "",
        xy=(3.5, 0.63),
        xytext=(3.5, 1.14),
        arrowprops={"arrowstyle": "->", "color": "#1F4E79", "lw": 1.5},
    )
    for i in range(3):
        ax.annotate(
            "",
            xy=(3.0 - i, 0.45),
            xytext=(3.15 - i, 0.45),
            arrowprops={"arrowstyle": "->", "color": "#1F4E79", "lw": 1.5},
        )
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def _configure_document(document: Document) -> None:
    section = document.sections[0]
    section.top_margin = Cm(2.4)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(2.4)
    section.header_distance = Cm(1.0)
    section.footer_distance = Cm(1.0)
    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.font.size = Pt(11)
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(6)
    for name, size in (("Title", 20), ("Heading 1", 15), ("Heading 2", 12)):
        style = document.styles[name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(BLUE)
    header = section.header.paragraphs[0]
    header.text = "LAPORAN PROJEK BIOINFORMATIKA | ANALISIS 23S rRNA"
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for run in header.runs:
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor.from_string(GRAY)
    _add_page_field(section.footer.paragraphs[0])


def _add_cover(document: Document) -> None:
    for _ in range(2):
        document.add_paragraph()
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("LAPORAN PROJEK\nMATA KULIAH BIOINFORMATIKA")
    r.bold = True
    r.font.size = Pt(18)
    r.font.color.rgb = RGBColor.from_string(BLUE)
    document.add_paragraph()
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(
        "ANALISIS IN SILICO VARIASI MUTASI GEN 23S rRNA "
        "PADA HELICOBACTER PYLORI YANG BERKAITAN DENGAN "
        "RESISTENSI KLARITROMISIN MENGGUNAKAN SEQUENCE "
        "ALIGNMENT BERBASIS DATA NCBI GENBANK"
    )
    r.bold = True
    r.font.size = Pt(15)
    for _ in range(2):
        document.add_paragraph()
    for text in [
        "Dosen Pengampu:",
        "Kana Saputra S, S.Pd., M.Kom.",
        "",
        "Disusun oleh Kelompok [isi nomor kelompok]:",
    ]:
        p = document.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(text).bold = text.startswith("Dosen") or text.startswith("Kana")
    _add_table(
        document,
        ["No", "Nama Mahasiswa", "NIM", "Kelas"],
        [
            ["1", "[Nama mahasiswa 1]", "[NIM]", "[Kelas]"],
            ["2", "[Nama mahasiswa 2]", "[NIM]", "[Kelas]"],
            ["3", "[Nama mahasiswa 3]", "[NIM]", "[Kelas]"],
            ["4", "[Nama mahasiswa 4]", "[NIM]", "[Kelas]"],
        ],
    )
    for text in [
        "PROGRAM STUDI ILMU KOMPUTER",
        "JURUSAN MATEMATIKA",
        "FAKULTAS MATEMATIKA DAN ILMU PENGETAHUAN ALAM",
        "UNIVERSITAS NEGERI MEDAN",
        "2026",
    ]:
        p = document.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(text).bold = True
    document.add_page_break()


def _add_abstract(document: Document, summary: pd.DataFrame, manifest: dict) -> None:
    document.add_heading("ABSTRAK", level=1)
    text = (
        "Helicobacter pylori dapat mengalami resistensi terhadap klaritromisin "
        "yang kerap berkaitan dengan substitusi nukleotida pada domain V gen "
        "23S rRNA. Penelitian ini bertujuan mengidentifikasi variasi A2142G, "
        "A2142C, dan A2143G pada rekaman sekuens publik menggunakan pipeline "
        "bioinformatika yang dapat direproduksi. Data diambil dari NCBI "
        "GenBank melalui Entrez dengan query organisme H. pylori dan anotasi "
        "23S rRNA; 1.412 kandidat diperiksa berdasarkan organisme, anotasi "
        "fitur, panjang minimal 2.500 nt, simbol nukleotida, orientasi, dan "
        "duplikasi. Sebanyak 60 sekuens unik lolos kendali mutu dan disejajarkan "
        "bersama sekuens referensi NR_076155.1 menggunakan MAFFT. Posisi "
        "homolog ditentukan melalui alignment dan verifikasi jangkar, bukan "
        "indeks sekuens mentah. Seluruh 60 sampel dapat dipanggil pada kedua "
        "posisi target. Ditemukan A2143G pada 20/60 sekuens (33,33%), A2142G "
        "pada 2/60 (3,33%), dan A2142C pada 0/60; total 22 sampel memiliki "
        "setidaknya satu varian target. Hasil ini merupakan frekuensi pada "
        "kumpulan record GenBank terpilih, bukan estimasi prevalensi populasi. "
        "Tanpa data uji kepekaan atau MIC, temuan genotipik tidak membuktikan "
        "resistensi fenotipik. Pipeline menghasilkan tabel, alignment, "
        "visualisasi, dan ringkasan untuk audit serta penggunaan ulang."
    )
    if not 150 <= len(text.split()) <= 250:
        raise ValueError(f"Abstrak harus 150–250 kata, terhitung {len(text.split())}.")
    document.add_paragraph(text)
    document.add_paragraph(
        "Kata kunci: Helicobacter pylori; 23S rRNA; klaritromisin; "
        "sequence alignment; NCBI GenBank."
    )
    p = document.add_paragraph()
    p.add_run("Tanggal pengambilan data: ").bold = True
    p.add_run(str(manifest.get("retrieved_at", "tidak tercatat")))
    document.add_page_break()


def _count_qc(qc: pd.DataFrame, label: str) -> int:
    row = qc.loc[qc["QC status"].eq(label), "records"]
    if row.empty:
        raise ValueError(f"Status QC tidak ditemukan: {label}")
    return int(row.iloc[0])


def _add_chapters(
    document: Document,
    qc: pd.DataFrame,
    summary: pd.DataFrame,
    mutations: pd.DataFrame,
    metadata: pd.DataFrame,
    manifest: dict,
) -> None:
    raw_count = _count_qc(qc, "records_before_filtering")
    qc_pass = _count_qc(qc, "passed_sequence_qc_before_deduplication")
    fail = _count_qc(qc, "excluded_by_quality_criteria")
    duplicates = _count_qc(qc, "duplicate_sequences_removed")
    included = _count_qc(qc, "included_unique_records")
    target_rows = summary[summary["Mutation"].isin(["A2142C", "A2142G", "A2143G"])]
    target_counts = target_rows.set_index("Mutation")["Count"].to_dict()
    total_target_samples = mutations.loc[
        mutations["Mutation"].isin(["A2142C", "A2142G", "A2143G"]),
        "Accession Number",
    ].nunique()
    alignment_path = ROOT / "data" / "processed" / "aligned_sequences.fasta"
    with alignment_path.open(encoding="utf-8") as handle:
        alignment_records = sum(1 for line in handle if line.startswith(">"))
        handle.seek(0)
        alignment_length = max(
            (len(line.strip()) for line in handle if line and not line.startswith(">")),
            default=0,
        )
    # FASTA sequence lines can be wrapped; the exported alignment is parsed by
    # summing residue lines per record for an exact alignment width.
    from Bio import SeqIO

    alignments = list(SeqIO.parse(str(alignment_path), "fasta"))
    alignment_length = len(alignments[0].seq)
    if len(alignments) != alignment_records:
        raise ValueError("Jumlah record FASTA alignment tidak konsisten.")

    document.add_heading("BAB I - PENDAHULUAN", level=1)
    document.add_heading("1.1 Latar Belakang", level=2)
    document.add_paragraph(
        "H. pylori merupakan bakteri yang mengkolonisasi mukosa lambung dan "
        "dapat ditangani dengan regimen yang melibatkan antibiotik. Resistensi "
        "klaritromisin menjadi persoalan penting karena dapat mengurangi "
        "keberhasilan terapi. Sejumlah studi klinis terbaru menggunakan "
        "pemeriksaan fenotipik dan/atau genotipik untuk mengukur masalah ini "
        "[1], [2], sedangkan tinjauan sistematis menunjukkan variasi estimasi "
        "antarwilayah dan antarstudi [3], [4], [6]."
    )
    document.add_paragraph(
        "Perubahan pada gen 23S rRNA dapat mengubah interaksi makrolida dengan "
        "ribosom. A2142G, A2142C, dan A2143G merupakan varian yang menjadi "
        "fokus penelitian ini dan telah dianalisis dalam studi kontemporer "
        "[1], [2], [5]. Namun, perbedaan metode, heteroresistensi, serta "
        "perbedaan distribusi geografis menuntut agar hasil sekuens publik "
        "tidak disamakan dengan hasil uji kepekaan atau prevalensi klinis "
        "[3], [4]."
    )
    document.add_paragraph(
        "Celah yang ditangani projek ini ialah perlunya alur yang transparan "
        "untuk memfilter hasil pencarian GenBank, menghindari duplikasi, "
        "memetakan posisi mutasi secara homolog, dan melaporkan keterbatasan "
        "metadata. Analisis komputasi memungkinkan pemeriksaan ratusan record "
        "secara konsisten, tetapi interpretasi biologis tetap dibatasi oleh "
        "kualitas dan asal data."
    )
    document.add_heading("1.2 Rumusan Masalah", level=2)
    for item in [
        "Bagaimana mengumpulkan dan memvalidasi sekuens 23S rRNA H. pylori dari NCBI GenBank?",
        "Berapa frekuensi A2142G, A2142C, dan A2143G pada sekuens unik yang lolos QC?",
        "Bagaimana pemetaan posisi target terhadap referensi dan alignment memengaruhi interpretasi hasil?",
        "Apa batas inferensi biologis dari dataset sekuens publik tanpa data fenotipik?",
    ]:
        document.add_paragraph(item, style="List Number")
    document.add_heading("1.3 Batasan Masalah", level=2)
    document.add_paragraph(
        "Analisis hanya mencakup record NCBI GenBank yang ditemukan dengan "
        "query tercatat, berorganisme H. pylori dan memiliki anotasi 23S rRNA. "
        "Kriteria minimal panjang adalah 2.500 nt dan fraksi basa ambigu tidak "
        "lebih dari 1%. Target analisis terbatas pada posisi homolog A2142 dan "
        "A2143 serta substitusi pada posisi tersebut. Projek tidak melakukan "
        "uji MIC, prediksi fenotipik, penilaian klinis, atau estimasi prevalensi "
        "populasi."
    )
    document.add_heading("1.4 Tujuan", level=2)
    document.add_paragraph(
        "Membangun pipeline reproducible untuk mengambil record dari NCBI, "
        "menjalankan QC dan deduplikasi, melakukan multiple sequence alignment, "
        "memanggil variasi target, menghitung frekuensi deskriptif, dan "
        "mengekspor tabel serta visualisasi."
    )
    document.add_heading("1.5 Manfaat", level=2)
    document.add_paragraph(
        "Projek menyediakan contoh penerapan Python dan bioinformatika dalam "
        "pengelolaan data sekuens publik, dokumentasi kendali mutu, pemetaan "
        "koordinat biologis, serta komunikasi hasil dengan batas interpretasi "
        "yang eksplisit."
    )

    document.add_heading("BAB II - TINJAUAN PUSTAKA", level=1)
    document.add_heading("2.1 Gen 23S rRNA dan klaritromisin", level=2)
    document.add_paragraph(
        "23S rRNA adalah komponen struktural dan fungsional subunit besar "
        "ribosom bakteri. Klaritromisin, anggota makrolida, bekerja dengan "
        "berikatan pada rRNA di pusat ribosom dan menghambat sintesis protein. "
        "Perubahan nukleotida pada domain V dapat mengurangi ikatan antibiotik. "
        "Studi kontemporer menguji kaitan mutasi 23S rRNA dengan resistensi "
        "menggunakan PCR, sekuensing, dan pengukuran fenotipik [1], [2], [5]."
    )
    document.add_heading("2.2 Mutasi target dan interpretasi", level=2)
    document.add_paragraph(
        "A2142G, A2142C, dan A2143G adalah notasi perubahan basa berdasarkan "
        "konvensi posisi literatur H. pylori. Studi Brasil melaporkan A2143G "
        "sebagai mutasi yang dominan di antara sampel dengan mutasi, sementara "
        "studi India juga menekankan A2143G [1], [5]. Studi dengan metode "
        "fenotipik dan molekuler membantu menghubungkan genotipe dengan "
        "sensitivitas, tetapi pembacaan genotipe pada dataset ini tidak "
        "menggantikan uji kerentanan [2]."
    )
    document.add_paragraph(
        "Heteroresistensi—keberadaan subpopulasi dengan status kepekaan "
        "berbeda—dapat membuat satu konsensus sekuens tidak merepresentasikan "
        "seluruh populasi bakteri dalam sampel. Tinjauan dan meta-analisis "
        "melaporkan bahwa fenomena ini patut dipertimbangkan [3]. Estimasi "
        "resistensi dari literatur juga bervariasi geografis dan metodologis "
        "[4], [6]; karena itu angka dari GenBank pada projek ini tidak "
        "dibandingkan sebagai prevalensi populasi."
    )
    document.add_heading("2.3 Data terbuka dan sequence alignment", level=2)
    document.add_paragraph(
        "NCBI GenBank menyediakan rekaman sekuens beserta anotasi dan "
        "metadata, yang dapat dicari melalui Entrez E-utilities [7]. Pencarian "
        "database menghasilkan kandidat, bukan jaminan bahwa seluruh record "
        "memenuhi definisi sekuens target. Multiple sequence alignment "
        "digunakan untuk menemukan posisi homolog antar sekuens dan referensi; "
        "pipeline memilih MAFFT ketika executable tersedia [8]."
    )

    document.add_heading("BAB III - METODOLOGI PENELITIAN", level=1)
    document.add_heading("3.1 Alur Penelitian", level=2)
    _draw_workflow()
    _add_figure(
        document,
        "research_workflow.png",
        "Gambar 1. Alur pengambilan data, QC, alignment, analisis, dan ekspor.",
    )
    document.add_paragraph(
        "Pencarian dilakukan melalui Entrez. Record diunduh bertahap dan "
        "disimpan dalam cache lokal. Setelah pemeriksaan anotasi dan QC, "
        "sekuens dinormalisasi orientasinya, dideduplikasi, ditambahkan "
        "referensi, disejajarkan, lalu dipetakan untuk pemanggilan mutasi dan "
        "analisis deskriptif."
    )
    document.add_heading("3.2 Data dan Sumber Data", level=2)
    country_counts = metadata["country"].fillna("Tidak tersedia").value_counts()
    country_text = "; ".join(f"{name}: {count}" for name, count in country_counts.items())
    _add_table(
        document,
        ["Atribut", "Keterangan"],
        [
            ["Nama dataset", "Kandidat sekuens 23S rRNA H. pylori dari NCBI Nucleotide/GenBank"],
            [
                "Sumber dan tanggal akses",
                "Entrez E-utilities; " + str(manifest.get("retrieved_at", "tanggal tidak tercatat")),
            ],
            ["Query", str(manifest.get("query", ""))],
            ["Jenis data", "Nukleotida DNA hasil ekstraksi fitur 23S rRNA dari record GenBank"],
            ["Jumlah", f"{raw_count:,} kandidat; {included} sekuens unik setelah QC/deduplikasi"],
            ["Distribusi negara", country_text],
            ["Format", "GenBank mentah, FASTA, CSV tabel, PNG visualisasi"],
            [
                "Lisensi/etika",
                "Record publik NCBI; patuhi kebijakan NCBI dan ketentuan record asal. "
                "Atribusi accession disimpan; tidak memuat data identitas pasien.",
            ],
        ],
        caption="Tabel 1. Sumber dan karakteristik dataset.",
    )
    document.add_heading("3.3 Pra-pemrosesan Data", level=2)
    document.add_paragraph(
        "Setiap record diperiksa berdasarkan organisme, fitur rRNA 23S yang "
        "teranotasi, panjang sekuens minimal 2.500 nt, simbol nukleotida yang "
        "valid, dan fraksi ambigu maksimal 1%. Sekuens yang cocok dibandingkan "
        "orientasinya dengan referensi memakai local alignment; reverse "
        "complement diterapkan bila skornya lebih tinggi. Hash SHA-256 sekuens "
        "ternormalisasi digunakan untuk deduplikasi. Record parsial tidak "
        "dikeluarkan otomatis jika lolos kriteria panjang, tetapi status "
        "parsial dicatat."
    )
    _add_table(
        document,
        ["Tahap QC", "Jumlah record"],
        [
            ["Kandidat sebelum filtering", f"{raw_count:,}"],
            ["Lolos kriteria sebelum deduplikasi", str(qc_pass)],
            ["Gagal kriteria kualitas", f"{fail:,}"],
            ["Duplikat dikeluarkan", str(duplicates)],
            ["Sekuens unik yang dianalisis", str(included)],
            ["Total dikeluarkan setelah QC/deduplikasi", f"{raw_count - included:,}"],
        ],
        caption="Tabel 2. Ringkasan kendali mutu dan deduplikasi.",
    )
    document.add_paragraph(
        "Alasan penolakan tiap accession disimpan pada quality_control.csv, "
        "sehingga record tidak dikeluarkan secara diam-diam. Dari sampel yang "
        "dipertahankan, "
        f"{int(metadata['is_partial'].fillna(False).sum())} record ditandai "
        "parsial; panjang median {metadata['sequence_length'].median():.0f} nt."
    )
    document.add_heading("3.4 Metode/Algoritma yang Digunakan", level=2)
    document.add_paragraph(
        "Pipeline memakai Python, Biopython untuk Entrez/FASTA/GenBank, "
        "Pandas/NumPy untuk pengolahan tabel, dan MAFFT untuk MSA. Sekuens "
        "referensi NR_076155.1 disertakan bersama sampel. Posisi homolog "
        "literatur diverifikasi dengan jangkar 23S rRNA E. coli V00331.1 "
        "(A2058/A2059), lalu dicocokkan dengan basa A pada referensi "
        "H. pylori. Pemetaan pada NR_076155.1 adalah posisi fitur 1-based "
        "2055 untuk label A2142 dan 2056 untuk label A2143. Pada MSA, kolom "
        "target diperoleh dari pemetaan indeks referensi ke kolom alignment, "
        "bukan dari indeks mentah setiap sampel."
    )
    _add_table(
        document,
        ["Pseudocode", "Langkah"],
        [
            ["1", "Cari kandidat dengan query organisme dan judul 23S rRNA; unduh secara pagination."],
            ["2", "Validasi organisme, anotasi fitur, panjang, karakter, orientasi; simpan alasan QC."],
            ["3", "Deduplikasi hash sekuens dan gabungkan 60 sekuens unik dengan referensi."],
            ["4", "Jalankan MAFFT; petakan basa referensi ke kolom MSA."],
            ["5", "Panggil basa pada posisi homolog, hitung frekuensi callable, ekspor tabel/grafik."],
        ],
        caption="Tabel 3. Ringkasan pseudocode pipeline.",
    )
    document.add_heading("3.5 Evaluasi", level=2)
    document.add_paragraph(
        "Projek ini adalah analisis variasi sekuens deskriptif, bukan model "
        "klasifikasi; accuracy, precision, recall, F1-score, dan pembagian "
        "data latih/uji tidak relevan karena tidak ada label fenotipik "
        "tervalidasi. Evaluasi teknis dilakukan melalui: (1) rekonsiliasi "
        "jumlah record di setiap tahap QC; (2) pemeriksaan bahwa setiap "
        "sekuens pada alignment memiliki panjang kolom sama dan referensi "
        "muncul tepat satu kali; (3) verifikasi koordinat target terhadap "
        "referensi dan jangkar homolog; serta (4) proporsi posisi target yang "
        "callable. Hasil: 61 record dalam MSA termasuk referensi, 2.983 kolom, "
        "dan 60/60 sampel callable pada kedua posisi target."
    )

    document.add_heading("BAB IV - IMPLEMENTASI", level=1)
    document.add_heading("4.1 Implementasi Program", level=2)
    document.add_paragraph(
        "Notebook helicobacter_23s_rrna_analysis.ipynb mengatur tahap "
        "penelitian dan menampilkan interpretasi. Modul analysis_pipeline.py "
        "menangani konfigurasi Entrez, pagination/caching, ekstraksi fitur "
        "rRNA, QC, orientasi, deduplikasi, pemanggilan MAFFT, pemetaan "
        "koordinat, statistik, dan ekspor. Alamat email NCBI dibaca dari "
        "variabel konfigurasi NCBI_EMAIL; API key opsional dibaca dari "
        "NCBI_API_KEY dan tidak ditulis ke kode."
    )
    document.add_paragraph(
        "Keluaran terstruktur terdiri dari FASTA mentah/terfilter/ter-alignment, "
        "metadata.csv, quality_control.csv, mutation_results.csv, "
        "mutation_summary.csv, grafik PNG, dan ringkasan penelitian. Generator "
        "laporan ini membaca ulang tabel hasil agar angka pada dokumen dapat "
        "dibangun ulang setelah notebook dijalankan."
    )
    document.add_heading("4.2 Antarmuka Hasil", level=2)
    document.add_paragraph(
        "Antarmuka projek berupa Jupyter Notebook yang dijalankan dari atas "
        "ke bawah di VS Code. Sel notebook menampilkan jumlah kandidat NCBI, "
        "ringkasan QC, hasil alignment, frekuensi mutasi, dan grafik. "
        "Akses NCBI mensyaratkan alamat email pengguna pada konfigurasi."
    )
    _add_figure(
        document,
        "target_alignment_window.png",
        "Gambar 2. Cuplikan alignment di sekitar posisi target.",
    )
    document.add_heading("4.3 Tautan Repositori", level=2)
    document.add_paragraph(
        "[Tempelkan URL repositori/GDrive kelompok sebelum pengumpulan. "
        "Tautan belum diberikan sehingga tidak dibuat atau ditebak.]"
    )

    document.add_heading("BAB V - HASIL DAN PEMBAHASAN", level=1)
    document.add_heading("5.1 Hasil Pengujian", level=2)
    document.add_paragraph(
        f"Query NCBI menghasilkan {raw_count:,} record. Setelah filtering dan "
        f"deduplikasi, {included} sekuens unik masuk analisis. Alignment "
        f"mencakup {alignment_records} record dengan {alignment_length} kolom. "
        "Semua sampel dapat dipanggil pada kedua posisi target."
    )
    _add_table(
        document,
        ["Varian target", "Jumlah", "Callable", "Frekuensi"],
        [
            [
                mutation,
                int(target_counts.get(mutation, 0)),
                included,
                f"{100 * target_counts.get(mutation, 0) / included:.2f}%",
            ]
            for mutation in ["A2142G", "A2142C", "A2143G"]
        ]
        + [["Sampel dengan >=1 varian target", total_target_samples, included, f"{100*total_target_samples/included:.2f}%"]],
        caption="Tabel 4. Frekuensi varian target pada sekuens callable.",
    )
    _add_figure(
        document,
        "mutation_distribution.png",
        "Gambar 3. Frekuensi substitusi target pada sampel callable.",
    )
    _add_figure(
        document,
        "mutation_composition.png",
        "Gambar 4. Komposisi mutasi target yang teramati.",
    )
    _add_figure(
        document,
        "target_nucleotide_heatmap.png",
        "Gambar 5. Distribusi nukleotida pada posisi homolog target.",
    )
    _add_figure(
        document,
        "mutations_by_country.png",
        "Gambar 6. Variasi target menurut negara pada record GenBank terpilih; bukan perbandingan prevalensi populasi.",
    )
    _add_figure(
        document,
        "mutations_by_year.png",
        "Gambar 7. Variasi menurut tahun koleksi yang tersedia; metadata tahun hilang pada 17 sampel.",
    )
    document.add_heading("5.2 Pembahasan", level=2)
    document.add_paragraph(
        f"Varian yang paling sering terdeteksi adalah A2143G, yaitu "
        f"{target_counts.get('A2143G', 0)} dari {included} sekuens (33,33%). "
        f"A2142G ditemukan pada {target_counts.get('A2142G', 0)} sekuens "
        "(3,33%), sedangkan A2142C tidak ditemukan. Dua puluh dua sekuens "
        "membawa setidaknya satu mutasi target dan tidak ada sampel dengan "
        "kedua varian target sekaligus pada hasil ini."
    )
    document.add_paragraph(
        "Dominasi A2143G pada kumpulan ini searah dengan laporan studi primer "
        "di Brazil dan India [1], [5], tetapi frekuensi projek ini tidak "
        "sebanding langsung dengan estimasi studi klinis karena sumber data, "
        "seleksi record, wilayah, dan metode berbeda. Tinjauan global "
        "menunjukkan heterogenitas geografis dan antarperiode [4], [6]."
    )
    document.add_paragraph(
        "Metadata negara tersedia pada seluruh 60 sekuens, tetapi distribusi "
        "tidak seimbang: "
        + country_text
        + ". Tahun koleksi tidak tersedia untuk 17 sekuens. Grafik negara dan "
        "tahun karena itu hanya bersifat deskriptif untuk record yang tersedia, "
        "bukan uji asosiasi atau estimasi epidemiologi."
    )
    document.add_paragraph(
        "Interpretasi resistensi harus berhati-hati. Walaupun varian 23S rRNA "
        "dikaji sebagai penanda genotipik dan penelitian terdahulu dapat "
        "membandingkannya dengan uji fenotipik [2], projek ini tidak memiliki "
        "MIC atau hasil antimicrobial susceptibility testing untuk accession "
        "yang dianalisis. Dengan demikian, laporan menyatakan varian terkait "
        "resistensi terdeteksi, bukan bahwa isolat terbukti resisten."
    )
    document.add_heading("5.3 Keterbatasan", level=2)
    for item in [
        "GenBank adalah kumpulan record publik convenience sample, bukan sampel acak populasi; bias publikasi, negara, dan waktu tidak dapat dikesampingkan.",
        "Sebanyak 44 dari 60 record terpilih ditandai parsial. Walaupun lolos ambang QC dan posisi target callable, cakupan lainnya tidak lengkap.",
        "Metadata tahun koleksi tidak tersedia untuk 17 sampel; negara sangat tidak seimbang (32 sampel berasal dari Republik Demokratik Kongo).",
        "Tidak tersedia data MIC/uji fenotipik yang terhubung untuk menilai kesesuaian genotipe-fenotipe ataupun mengonfirmasi resistensi klinis.",
        "Heteroresistensi dapat tidak tertangkap oleh sekuens konsensus tunggal; tinjauan sistematis menjelaskan fenomena ini pada H. pylori [3].",
        "Kandidat pencarian yang gagal QC tidak masuk analisis, sehingga angka frekuensi hanya berlaku pada 60 sekuens unik yang lolos kriteria yang ditetapkan.",
    ]:
        document.add_paragraph(item, style="List Bullet")

    document.add_heading("BAB VI - KESIMPULAN DAN SARAN", level=1)
    document.add_heading("6.1 Kesimpulan", level=2)
    document.add_paragraph(
        f"Pipeline NCBI–QC–MAFFT berhasil menganalisis {included} sekuens "
        f"unik dari {raw_count:,} kandidat GenBank; {fail:,} kandidat gagal "
        f"kriteria kualitas dan {duplicates} duplikat dikeluarkan. "
        f"Pemetaan alignment menunjukkan {target_counts.get('A2143G', 0)} "
        "varian A2143G, "
        f"{target_counts.get('A2142G', 0)} A2142G, dan "
        f"{target_counts.get('A2142C', 0)} A2142C. Seluruh 60 sampel callable "
        "pada posisi target. Hasil ini mendeskripsikan record publik terpilih "
        "dan tidak membuktikan resistensi fenotipik maupun prevalensi populasi."
    )
    document.add_heading("6.2 Saran", level=2)
    for item in [
        "Tambahkan sekuens dengan metadata geografis dan tahun yang lebih lengkap serta kurangi ketimpangan asal sampel.",
        "Hubungkan accession dengan hasil MIC atau antimicrobial susceptibility testing untuk menilai konkordansi genotipe-fenotipe.",
        "Pertimbangkan analisis heteroresistensi atau pembacaan sequencing yang mempertahankan frekuensi alel, bukan hanya konsensus.",
        "Jalankan ulang query pada tanggal berbeda dan arsipkan manifest, accession, versi referensi, serta versi perangkat lunak untuk reproduksibilitas.",
    ]:
        document.add_paragraph(item, style="List Bullet")


def _add_appendices(document: Document, metadata: pd.DataFrame) -> None:
    document.add_heading("DAFTAR PUSTAKA", level=1)
    for reference in REFERENCES:
        p = document.add_paragraph(reference)
        p.paragraph_format.left_indent = Cm(0.7)
        p.paragraph_format.first_line_indent = Cm(-0.7)
    document.add_heading("LAMPIRAN 1. Kontribusi Anggota Kelompok", level=1)
    document.add_paragraph(
        "Isi kontribusi dan persentase berdasarkan pembagian kerja aktual "
        "kelompok; informasi yang belum diberikan dibiarkan sebagai placeholder."
    )
    _add_table(
        document,
        ["No", "Nama", "NIM", "Tugas/Kontribusi", "%"],
        [
            ["1", "[Nama mahasiswa 1]", "[NIM]", "[isi kontribusi]", "[isi]"],
            ["2", "[Nama mahasiswa 2]", "[NIM]", "[isi kontribusi]", "[isi]"],
            ["3", "[Nama mahasiswa 3]", "[NIM]", "[isi kontribusi]", "[isi]"],
            ["4", "[Nama mahasiswa 4]", "[NIM]", "[isi kontribusi]", "[isi]"],
        ],
        caption="Tabel 5. Kontribusi anggota kelompok (lengkapi berdasarkan tugas aktual).",
    )
    document.add_heading("LAMPIRAN 2. Berkas hasil penelitian", level=1)
    for name in [
        "raw_sequences.fasta",
        "filtered_sequences.fasta",
        "aligned_sequences.fasta",
        "metadata.csv",
        "quality_control.csv",
        "mutation_results.csv",
        "mutation_summary.csv",
        "research_summary.txt",
    ]:
        document.add_paragraph(name, style="List Bullet")
    document.add_paragraph(
        "Berkas tersebut berada pada folder data/ dan output/ proyek. "
        "Versi lengkap dapat dilampirkan melalui tautan repositori kelompok."
    )


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    qc, summary, mutations, metadata, manifest = _read_inputs()
    document = Document()
    _configure_document(document)
    _add_cover(document)
    _add_abstract(document, summary, manifest)
    _add_chapters(document, qc, summary, mutations, metadata, manifest)
    _add_appendices(document, metadata)
    document.save(REPORT_PATH)
    print(f"Laporan berhasil dibuat: {REPORT_PATH}")
    print(f"Ukuran dokumen: {REPORT_PATH.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
