# Analisis 23S rRNA *Helicobacter pylori*

Notebook penelitian reproducible untuk mengambil record dari NCBI GenBank,
melakukan kendali mutu, alignment, pemetaan posisi target, analisis variasi,
visualisasi, dan ekspor hasil.

## Isi proyek

- `notebooks/helicobacter_23s_rrna_analysis.ipynb`: alur penelitian dan interpretasi.
- `analysis_pipeline.py`: fungsi pipeline yang dipanggil dari notebook.
- `generate_report.py`: membangun laporan Word dari tabel/grafik hasil aktual.
- `data/raw/`: record GenBank dan FASTA mentah dari NCBI.
- `data/processed/`: sekuens yang lolos QC, alignment, dan tabel antara.
- `output/figures/`, `output/tables/`, `output/reports/`: hasil yang diekspor.
- `references/primary_references.md`: referensi primer dan metodologis.

Dokumen DOCX laporan tidak disertakan pada repositori publik karena salinan
lokal dapat memuat identitas kelompok. Buat dokumen lokal dengan `generate_report.py`
dan isi identitas pada salinan yang dikumpulkan ke dosen.

## Persiapan di VS Code (Windows)

1. Pasang Python 3.10+ dan ekstensi **Python** serta **Jupyter** di VS Code.
2. Buka folder `helicobacter_bioinformatics`, pilih interpreter Python, lalu di
   terminal jalankan:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

3. Pasang MAFFT (disarankan) atau MUSCLE dan pastikan perintah `mafft` atau
   `muscle` tersedia di `PATH`. Instalasi conda yang umum:

   ```powershell
   conda install -c bioconda mafft
   ```

   Notebook menghentikan tahap alignment dengan pesan eksplisit bila kedua
   executable tidak tersedia; pipeline tidak mengganti MSA dengan alignment
   pairwise secara diam-diam.

4. Isi alamat email milik pengguna pada variabel `NCBI_EMAIL` di sel konfigurasi
   notebook, atau set variabel lingkungan `NCBI_EMAIL`. API key bersifat opsional
   dan dapat diberikan melalui variabel lingkungan `NCBI_API_KEY`. Jangan
   menyimpan API key di notebook atau repo. Jika pemasangan MAFFT Windows
   diekstrak di `%LOCALAPPDATA%\Programs\MAFFT\mafft-win`, tambahkan folder
   tersebut ke PATH pada sesi PowerShell yang sama sebelum membuka notebook:

   ```powershell
   $env:PATH = "$env:LOCALAPPDATA\Programs\MAFFT\mafft-win;$env:PATH"
   ```
5. Jalankan notebook dari atas ke bawah. Pengambilan data penuh dapat memerlukan
   waktu dan dibatasi oleh kebijakan penggunaan NCBI. Gunakan `MAX_RECORDS`
   hanya untuk uji coba; nilai `None` mengambil seluruh hasil query.
6. Setelah output pipeline tersedia, buat laporan Word dengan:

   ```powershell
   python generate_report.py
   ```

   Dokumen dibuat di `output/reports/laporan_projek_bioinformatika.docx`.
   Lengkapi placeholder NIM/kelas, nomor kelompok, URL repositori, dan
   kontribusi anggota berdasarkan informasi kelompok yang sebenarnya.

## Metode dan batas interpretasi

Query dibatasi pada judul record yang menyebut 23S rRNA; setiap record tetap
diperiksa ulang berdasarkan organisme, anotasi fitur, sekuens, panjang, dan
kelengkapan. Record yang dikeluarkan beserta alasannya tetap masuk ke tabel QC.
Data GenBank dapat berupa amplicon parsial, duplikat, atau memiliki metadata
yang tidak lengkap.

Koordinat A2142/A2143 adalah sistem penomoran yang digunakan dalam literatur,
bukan jaminan bahwa indeks 0-based pada setiap record/refseq sama. Notebook
memetakan homolog target dengan alignment sekuens 23S *E. coli* rrnB
(V00331.1; posisi A2058/A2059) ke referensi *H. pylori* (NR_076155.1), lalu
mensyaratkan basa referensi A sebelum memanggil substitusi. Jika verifikasi
gagal, analisis target dihentikan dengan alasan; jangan memaksakan koordinat.
Pada referensi terverifikasi, posisi homolog berada pada posisi fitur 1-based
2055 dan 2056. Bukti pemetaan diekspor sebagai
`reference_coordinate_validation.json`; label A2142/A2143 tetap merujuk
homolog literatur, bukan indeks mentah sampel.

Adanya varian terkait resistensi pada sekuens **bukan** bukti resistensi
fenotipik. GenBank tidak otomatis menyediakan hasil MIC/uji kepekaan.
Frekuensi pada kumpulan record publik bukan prevalensi populasi dunia karena
data bersifat convenience sample dan bias publikasi/negara/tahun.

## Sumber data dan reproducibility

Sumber primer sekuens adalah NCBI Nucleotide/GenBank melalui Entrez E-utilities.
Query, tanggal pengambilan, accession, sekuens yang dianalisis, referensi, dan
pengaturan analisis disimpan. Batch GenBank mentah selain record referensi
tidak disertakan pada repository; pipeline dapat mengambil ulang data melalui
Entrez. Cache lokal mencegah pengunduhan ulang kecuali `REFRESH_NCBI = True`.

Lihat `references/primary_references.md` untuk sumber ilmiah, DOI, serta
tautan rekaman NCBI yang digunakan.
