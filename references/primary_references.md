# Referensi ilmiah dan dataset

## Sumber sekuens

- NCBI Nucleotide, *Helicobacter pylori* strain 26695 23S ribosomal RNA gene,
  complete sequence, RefSeq **NR_076155.1**.
  https://www.ncbi.nlm.nih.gov/nuccore/NR_076155.1
- NCBI Nucleotide, *Escherichia coli* rrnB 23S ribosomal RNA gene,
  **V00331.1**. Digunakan hanya sebagai jangkar homolog bagi konvensi
  koordinat klasik E. coli A2058/A2059; pemetaan akhir diverifikasi dalam
  notebook terhadap basa referensi A.
  https://www.ncbi.nlm.nih.gov/nuccore/V00331.1
- Pencarian dataset dilakukan pada NCBI Nucleotide dengan Entrez E-utilities.
  Query lengkap dan tanggal pengambilan dicatat oleh notebook; record bukan
  dianggap valid hanya karena muncul dalam hasil pencarian.

## Studi primer dan tinjauan (2022 dan lebih baru)

1. T. G. da S. Benigno *et al*., “Clarithromycin-resistant *H. pylori* primary
   strains and virulence genotypes in the Northeastern region of Brazil,”
   *Revista do Instituto de Medicina Tropical de São Paulo*, vol. 64, e47,
   2022. doi: https://doi.org/10.1590/S1678-9946202264047.
   Studi primer pada 222 sampel melaporkan mutasi A2142G/A2143G dan menemukan
   A2143G sebagai mutasi yang paling sering di antara sampel dengan mutasi.
2. R. A. Hussein, M. T. S. Al-Ouqaili, and Y. H. Majeed, “Detection of
   clarithromycin resistance and 23SrRNA point mutations in clinical isolates
   of *Helicobacter pylori* isolates: Phenotypic and molecular methods,”
   *Saudi Journal of Biological Sciences*, vol. 29, no. 1, pp. 513–520, 2022.
   doi: https://doi.org/10.1016/j.sjbs.2021.09.024.
3. E. Kouhsari *et al*., “Heteroresistance to clarithromycin and metronidazole
   in patients with a *Helicobacter pylori* infection: a systematic review and
   meta-analysis,” *Annals of Clinical Microbiology and Antimicrobials*,
   vol. 21, art. 19, 2022. doi: https://doi.org/10.1186/s12941-022-00509-3.
4. S. Khoshnood *et al*., “Global Estimate of Clarithromycin Resistance in
   Clinical Isolates of *Helicobacter pylori*: a Systematic Review and
   Meta-Analysis,” *Clinical Laboratory*, vol. 69, no. 7, 2023.
   doi: https://doi.org/10.7754/Clin.Lab.2022.221032.
5. S. Datta, A. B. Khyriem, K. G. Lynrah, E. Marbaniang, and N. Topno,
   “Antimicrobial resistance pattern of *Helicobacter pylori* in patients
   evaluated for dyspeptic symptoms in North-Eastern India with focus on
   detection of clarithromycin resistance conferring point mutations A2143G and
   A2142G within bacterial 23S rRNA gene,” *Indian Journal of Medical
   Microbiology*, vol. 50, art. 100652, 2024.
   doi: https://doi.org/10.1016/j.ijmmb.2024.100652.
6. S. Morad Kasani *et al*., “Insights into *Helicobacter pylori* macrolide
   resistance: a comprehensive systematic review and meta-analysis,”
   *Frontiers in Microbiology*, vol. 15, art. 1481763, 2024.
   doi: https://doi.org/10.3389/fmicb.2024.1481763.

## Sumber data dan perangkat lunak

- NCBI Nucleotide/GenBank and Entrez E-utilities, https://www.ncbi.nlm.nih.gov/
  and https://www.ncbi.nlm.nih.gov/books/NBK25501/. Query and retrieval date
  for this analysis are recorded in the notebook and data manifest.
- *H. pylori* 26695 23S ribosomal RNA, RefSeq NR_076155.1:
  https://www.ncbi.nlm.nih.gov/nuccore/NR_076155.1.
- *E. coli* rrnB 23S ribosomal RNA, V00331.1, used only to verify homologous
  literature coordinates: https://www.ncbi.nlm.nih.gov/nuccore/V00331.1.
- MAFFT software: https://mafft.cbrc.jp/alignment/software/ (accessed
  December 1, 2026). The notebook records the alignment program actually
  selected at runtime.

Daftar pustaka penelitian yang mendukung pembahasan laporan ini mengutamakan
publikasi tahun 2022 atau lebih baru. Pemetaan koordinat juga diperiksa
langsung terhadap fitur 23S rRNA referensi dan jangkar homolog; angka A2142
dan A2143 dipakai sebagai label posisi literatur. Deteksi varian pada dataset
ini adalah temuan genotipik dan tidak menggantikan uji kepekaan fenotipik.
