"""Reproducible NCBI/23S rRNA analysis helpers for the companion notebook."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import warnings
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from Bio import Align, AlignIO, Entrez, SeqIO
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord


SEARCH_TERM = (
    '("Helicobacter pylori"[Organism]) AND '
    '("23S ribosomal RNA"[Title] OR "23S rRNA"[Title])'
)
HP_REFERENCE_ACCESSION = "NR_076155.1"
ECOLI_ANCHOR_ACCESSION = "V00331.1"
LITERATURE_ECOLI_POSITIONS = {2142: 2058, 2143: 2059}
TARGET_MUTATIONS = {"A2142G", "A2142C", "A2143G"}
MIN_SEQUENCE_LENGTH = 2500
MAX_AMBIGUOUS_FRACTION = 0.01
RANDOM_SEED = 23


def project_paths(project_root: Path) -> dict[str, Path]:
    """Create and return the project's data and result directories."""
    project_root = project_root.resolve()
    paths = {
        "root": project_root,
        "raw": project_root / "data" / "raw",
        "processed": project_root / "data" / "processed",
        "figures": project_root / "output" / "figures",
        "tables": project_root / "output" / "tables",
        "reports": project_root / "output" / "reports",
    }
    for path in paths.values():
        if path != project_root:
            path.mkdir(parents=True, exist_ok=True)
    return paths


def configure_entrez() -> None:
    """Set Entrez credentials from environment variables, never from literals."""
    Entrez.email = os.getenv("NCBI_EMAIL", "").strip()
    api_key = os.getenv("NCBI_API_KEY", "").strip()
    Entrez.api_key = api_key or None
    Entrez.tool = "helicobacter_23s_rrna_research"
    Entrez.max_tries = 5
    Entrez.sleep_between_tries = 10
    if not Entrez.email:
        warnings.warn(
            "Set NCBI_EMAIL to your own email before bulk retrieval; "
            "NCBI requests may be throttled without it.",
            stacklevel=2,
        )


def _read_manifest(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _parse_cached_records(paths: dict[str, Path], prefix: str) -> list[SeqRecord]:
    records: list[SeqRecord] = []
    for batch_path in sorted(paths["raw"].glob(f"{prefix}_*.gb")):
        records.extend(SeqIO.parse(batch_path, "genbank"))
    return records


def retrieve_ncbi_records(
    project_root: Path,
    max_records: int | None = None,
    batch_size: int = 50,
    refresh: bool = False,
) -> tuple[list[SeqRecord], dict[str, Any]]:
    """Search and page through NCBI GenBank, caching downloaded GenBank batches."""
    if batch_size < 1:
        raise ValueError("batch_size harus lebih besar dari nol.")
    if max_records is not None and max_records < 1:
        raise ValueError("max_records harus None atau bilangan positif.")

    configure_entrez()
    paths = project_paths(project_root)
    manifest_path = paths["raw"] / "search_manifest.json"
    manifest = _read_manifest(manifest_path)
    prefix = hashlib.sha256(SEARCH_TERM.encode("utf-8")).hexdigest()[:12]

    with Entrez.esearch(
        db="nuccore",
        term=SEARCH_TERM,
        usehistory="y",
        retmax=0,
        retmode="xml",
    ) as handle:
        result = Entrez.read(handle)

    total_found = int(result["Count"])
    requested_count = min(total_found, max_records) if max_records else total_found
    cached_count = int(manifest.get("downloaded_count", 0))
    cache_is_usable = (
        not refresh
        and manifest.get("query") == SEARCH_TERM
        and manifest.get("batch_size", 50) == batch_size
        and manifest.get("requested_count") == requested_count
        and cached_count >= requested_count
    )
    if cache_is_usable:
        records = _parse_cached_records(paths, prefix)
        if len(records) >= requested_count:
            print(
                f"NCBI: {total_found:,} record cocok; memakai "
                f"{len(records):,} record dari cache tanggal "
                f"{manifest.get('retrieved_at', 'tidak diketahui')}."
            )
            return records[:requested_count], manifest

    if total_found == 0:
        raise RuntimeError(
            "Query NCBI tidak menemukan record. Periksa koneksi atau gunakan "
            "alternatif query yang lebih luas: "
            '"Helicobacter pylori"[Organism] AND 23S[All Fields].'
        )

    history = {
        "WebEnv": result["WebEnv"],
        "query_key": result["QueryKey"],
    }
    downloaded: list[SeqRecord] = []
    batch_files: list[Path] = []
    for start in range(0, requested_count, batch_size):
        count = min(batch_size, requested_count - start)
        batch_path = paths["raw"] / f"{prefix}_b{batch_size}_{start:07d}.gb"
        legacy_batch_path = paths["raw"] / f"{prefix}_{start:07d}.gb"
        cached_path = batch_path
        if (
            batch_size == 50
            and not batch_path.exists()
            and legacy_batch_path.exists()
        ):
            cached_path = legacy_batch_path
        batch_records = (
            list(SeqIO.parse(cached_path, "genbank"))
            if cached_path.exists() and not refresh
            else []
        )
        if len(batch_records) < count:
            with Entrez.efetch(
                db="nuccore",
                rettype="gb",
                retmode="text",
                retstart=start,
                retmax=count,
                **history,
            ) as handle:
                text = handle.read()
            if not text.strip():
                raise RuntimeError(
                    f"NCBI mengembalikan batch kosong pada retstart={start}."
                )
            batch_path.write_text(text, encoding="utf-8")
            batch_records = list(SeqIO.parse(batch_path, "genbank"))
            cached_path = batch_path
        if len(batch_records) < count:
            raise RuntimeError(
                f"Batch NCBI retstart={start}: diminta {count}, "
                f"tetapi hanya tersedia {len(batch_records)} record."
            )
        downloaded.extend(batch_records[:count])
        batch_files.append(cached_path)
        print(f"Diunduh/dimuat: {len(downloaded):,}/{requested_count:,}")
        time.sleep(0.11 if Entrez.api_key else 0.36)

    retrieved_at = date.today().isoformat()
    manifest = {
        "query": SEARCH_TERM,
        "database": "nuccore",
        "total_found": total_found,
        "requested_count": requested_count,
        "batch_size": batch_size,
        "downloaded_count": len(downloaded),
        "retrieved_at": retrieved_at,
        "accessions": [record.id for record in downloaded],
        "batch_files": [path.name for path in batch_files],
        "reference_accession": HP_REFERENCE_ACCESSION,
        "coordinate_anchor_accession": ECOLI_ANCHOR_ACCESSION,
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"NCBI: {total_found:,} record cocok; {len(downloaded):,} diambil.")
    return downloaded, manifest


def _is_23s_rrna(record: SeqRecord) -> bool:
    for feature in record.features:
        if feature.type not in {"rRNA", "gene"}:
            continue
        annotation = " ".join(
            " ".join(values)
            for key, values in feature.qualifiers.items()
            if key in {"product", "gene", "note"}
        ).lower()
        if "23s" in annotation and ("rrna" in annotation or "ribosomal" in annotation):
            return True
    return False


def _organism(record: SeqRecord) -> str:
    return str(record.annotations.get("organism", "")).strip()


def _country(record: SeqRecord) -> str:
    for feature in record.features:
        if feature.type == "source":
            values = feature.qualifiers.get(
                "country", feature.qualifiers.get("geo_loc_name", [])
            )
            if values:
                return str(values[0]).split(":", maxsplit=1)[0].strip()
    return ""


def _collection_year(record: SeqRecord) -> str:
    for feature in record.features:
        if feature.type == "source":
            for collection_date in feature.qualifiers.get("collection_date", []):
                match = re.search(r"\b(?:19|20)\d{2}\b", str(collection_date))
                if match:
                    return match.group(0)
    return ""


def _record_is_partial(record: SeqRecord) -> bool:
    description = record.description.lower()
    if "partial" in description:
        return True
    for feature in record.features:
        if feature.type == "rRNA":
            if "<" in str(feature.location) or ">" in str(feature.location):
                return True
            for value in feature.qualifiers.get("note", []):
                if "partial" in str(value).lower():
                    return True
    return False


def _sequence_quality(sequence: str) -> tuple[bool, float, list[str]]:
    normalized = sequence.upper().replace("U", "T")
    valid_symbols = set("ACGTRYSWKMBDHVN")
    invalid = sorted(set(normalized) - valid_symbols)
    ambiguity_fraction = (
        sum(base not in "ACGT" for base in normalized) / len(normalized)
        if normalized
        else 1.0
    )
    reasons: list[str] = []
    if len(normalized) < MIN_SEQUENCE_LENGTH:
        reasons.append(f"length_below_{MIN_SEQUENCE_LENGTH}")
    if invalid:
        reasons.append("invalid_characters:" + "".join(invalid))
    if ambiguity_fraction > MAX_AMBIGUOUS_FRACTION:
        reasons.append("ambiguous_fraction_above_threshold")
    return not reasons, ambiguity_fraction, reasons


def _make_local_aligner() -> Align.PairwiseAligner:
    aligner = Align.PairwiseAligner()
    aligner.mode = "local"
    aligner.match_score = 2
    aligner.mismatch_score = -1
    aligner.open_gap_score = -8
    aligner.extend_gap_score = -0.5
    return aligner


def _normalize_orientation(sequence: str, reference: str) -> tuple[str, str, float, float]:
    aligner = _make_local_aligner()
    forward_score = float(aligner.score(reference, sequence))
    reverse = str(Seq(sequence).reverse_complement())
    reverse_score = float(aligner.score(reference, reverse))
    if reverse_score > forward_score:
        return reverse, "reverse_complemented", forward_score, reverse_score
    return sequence, "forward", forward_score, reverse_score


def _extract_annotated_sequence(record: SeqRecord) -> str:
    candidates = [
        feature
        for feature in record.features
        if feature.type == "rRNA"
        and "23s"
        in " ".join(feature.qualifiers.get("product", [])).lower()
    ]
    if len(candidates) != 1:
        raise ValueError(
            f"{record.id}: diharapkan satu fitur rRNA 23S, "
            f"ditemukan {len(candidates)}."
        )
    return str(candidates[0].extract(record.seq)).upper().replace("U", "T")


def quality_control(
    records: list[SeqRecord], project_root: Path
) -> tuple[pd.DataFrame, list[SeqRecord], pd.DataFrame]:
    """Validate metadata/sequences and return QC table and unique accepted records."""
    paths = project_paths(project_root)
    reference_record = fetch_reference_record(
        HP_REFERENCE_ACCESSION, paths["raw"], expected_organism="Helicobacter pylori"
    )
    reference_sequence = _extract_annotated_sequence(reference_record)
    qc_rows: list[dict[str, Any]] = []
    eligible: list[tuple[SeqRecord, str, dict[str, Any]]] = []

    for record in records:
        accession = record.id
        record_sequence = str(record.seq).upper().replace("U", "T")
        organism = _organism(record)
        feature_ok = _is_23s_rrna(record)
        if feature_ok:
            try:
                sequence = _extract_annotated_sequence(record)
            except ValueError:
                sequence = record_sequence
                feature_ok = False
        else:
            sequence = record_sequence
        sequence_ok, ambiguity_fraction, reasons = _sequence_quality(sequence)
        if organism.lower() != "helicobacter pylori":
            reasons.append("organism_not_Helicobacter_pylori")
        if not feature_ok:
            reasons.append("23S_rRNA_feature_not_verified")
        if accession == HP_REFERENCE_ACCESSION:
            reasons.append("designated_reference_not_sample")

        orientation, orientation_status, forward_score, reverse_score = (
            _normalize_orientation(sequence, reference_sequence)
        )
        digest = hashlib.sha256(orientation.encode("ascii", errors="replace")).hexdigest()
        metadata = {
            "accession": accession,
            "organism": organism,
            "sequence_length": len(sequence),
            "ambiguous_fraction": ambiguity_fraction,
            "is_partial": _record_is_partial(record),
            "country": _country(record),
            "collection_year": _collection_year(record),
            "description": record.description,
            "orientation": orientation_status,
            "orientation_forward_score": forward_score,
            "orientation_reverse_score": reverse_score,
            "sequence_sha256": digest,
        }
        qc_rows.append(
            {
                **metadata,
                "status": "candidate" if not reasons else "excluded",
                "exclusion_reasons": "; ".join(dict.fromkeys(reasons)),
            }
        )
        if not reasons and sequence_ok:
            eligible.append((record, orientation, metadata))

    seen_hashes: set[str] = set()
    accepted_records: list[SeqRecord] = []
    duplicate_accessions: set[str] = set()
    metadata_by_accession: dict[str, dict[str, Any]] = {}
    for original, sequence, metadata in eligible:
        digest = metadata["sequence_sha256"]
        if digest in seen_hashes:
            duplicate_accessions.add(original.id)
            continue
        seen_hashes.add(digest)
        normalized_record = SeqRecord(
            Seq(sequence),
            id=original.id,
            name=original.name,
            description=original.description,
            annotations=dict(original.annotations),
        )
        normalized_record.annotations["organism"] = _organism(original)
        accepted_records.append(normalized_record)
        metadata_by_accession[original.id] = metadata

    for row in qc_rows:
        if row["accession"] in duplicate_accessions:
            row["status"] = "excluded"
            row["exclusion_reasons"] = "duplicate_sequence"
        elif row["status"] == "candidate":
            row["status"] = "included"

    qc = pd.DataFrame(qc_rows)
    qc_path = paths["tables"] / "quality_control.csv"
    qc.to_csv(qc_path, index=False)
    metadata = pd.DataFrame(metadata_by_accession.values())
    metadata.to_csv(paths["tables"] / "metadata.csv", index=False)
    duplicate_count = int(qc["exclusion_reasons"].eq("duplicate_sequence").sum())
    summary = pd.DataFrame(
        [
            {"QC status": "records_before_filtering", "records": len(qc)},
            {
                "QC status": "passed_sequence_qc_before_deduplication",
                "records": int((qc["status"] == "included").sum()) + duplicate_count,
            },
            {
                "QC status": "excluded_by_quality_criteria",
                "records": int((qc["status"] == "excluded").sum()) - duplicate_count,
            },
            {
                "QC status": "duplicate_sequences_removed",
                "records": duplicate_count,
            },
            {
                "QC status": "included_unique_records",
                "records": int((qc["status"] == "included").sum()),
            },
            {
                "QC status": "excluded_after_qc_or_deduplication",
                "records": int((qc["status"] == "excluded").sum()),
            },
        ]
    )
    summary.to_csv(paths["tables"] / "quality_control_summary.csv", index=False)
    return qc, accepted_records, metadata


def fetch_reference_record(
    accession: str,
    cache_dir: Path,
    expected_organism: str,
) -> SeqRecord:
    """Download/cache one GenBank reference and verify organism and 23S annotation."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / f"reference_{accession.replace('.', '_')}.gb"
    if cache_path.exists():
        record = SeqIO.read(cache_path, "genbank")
    else:
        configure_entrez()
        with Entrez.efetch(
            db="nuccore", id=accession, rettype="gb", retmode="text"
        ) as handle:
            cache_path.write_text(handle.read(), encoding="utf-8")
        record = SeqIO.read(cache_path, "genbank")
    if record.id != accession:
        raise ValueError(
            f"Reference accession mismatch: requested {accession}, got {record.id}."
        )
    if _organism(record).lower() != expected_organism.lower():
        raise ValueError(
            f"{accession}: expected {expected_organism}, got {_organism(record)!r}."
        )
    if not _is_23s_rrna(record):
        raise ValueError(f"{accession}: GenBank 23S rRNA annotation is missing.")
    return record


def verify_reference_and_map_coordinates(
    project_root: Path,
) -> tuple[SeqRecord, str, dict[int, int], dict[str, Any]]:
    """Map literature positions via the E. coli homologous A2058/A2059 sites."""
    paths = project_paths(project_root)
    hp_record = fetch_reference_record(
        HP_REFERENCE_ACCESSION, paths["raw"], expected_organism="Helicobacter pylori"
    )
    ecoli_record = fetch_reference_record(
        ECOLI_ANCHOR_ACCESSION,
        paths["raw"],
        expected_organism="Escherichia coli",
    )
    hp_sequence = _extract_annotated_sequence(hp_record)
    ecoli_sequence = _extract_annotated_sequence(ecoli_record)
    if len(ecoli_sequence) < 2059:
        raise ValueError(
            f"{ECOLI_ANCHOR_ACCESSION} terlalu pendek untuk anchor posisi 2059."
        )
    for ecoli_position in (2058, 2059):
        if ecoli_sequence[ecoli_position - 1] != "A":
            raise ValueError(
                f"{ECOLI_ANCHOR_ACCESSION} posisi {ecoli_position} bukan A; "
                "sistem koordinat literatur tidak terverifikasi."
            )

    aligner = Align.PairwiseAligner()
    aligner.mode = "global"
    aligner.match_score = 2
    aligner.mismatch_score = -1
    aligner.open_gap_score = -8
    aligner.extend_gap_score = -0.5
    alignments = aligner.align(ecoli_sequence, hp_sequence)
    mapped_indices: dict[int, int] = {}
    mapping_evidence: dict[int, list[int]] = {2142: [], 2143: []}
    for alignment_number, alignment in enumerate(alignments):
        if alignment_number == 10:
            break
        blocks_ecoli, blocks_hp = alignment.aligned
        current: dict[int, int] = {}
        for (start_e, end_e), (start_h, end_h) in zip(blocks_ecoli, blocks_hp):
            length = min(end_e - start_e, end_h - start_h)
            for offset in range(length):
                current[start_e + offset + 1] = start_h + offset
        for literature_position, ecoli_position in LITERATURE_ECOLI_POSITIONS.items():
            if ecoli_position in current:
                mapping_evidence[literature_position].append(
                    current[ecoli_position]
                )
    for literature_position, ecoli_position in LITERATURE_ECOLI_POSITIONS.items():
        choices = sorted(set(mapping_evidence[literature_position]))
        if len(choices) != 1:
            raise ValueError(
                f"Pemetaan posisi A{literature_position} tidak unik dari "
                f"{ECOLI_ANCHOR_ACCESSION} A{ecoli_position}: {choices}. "
                "Jangan lanjutkan pemanggilan mutasi dengan koordinat ini."
            )
        hp_index = int(choices[0])
        if hp_sequence[hp_index] != "A":
            raise ValueError(
                f"Homolog A{literature_position} terpetakan ke "
                f"{HP_REFERENCE_ACCESSION}:{hp_index + 1}={hp_sequence[hp_index]}, "
                "bukan A. Koordinat literatur tidak dapat diterapkan dengan aman."
            )
        mapped_indices[literature_position] = hp_index

    evidence = {
        "h_pylori_accession": HP_REFERENCE_ACCESSION,
        "h_pylori_length": len(hp_sequence),
        "ecoli_accession": ECOLI_ANCHOR_ACCESSION,
        "ecoli_length": len(ecoli_sequence),
        "literature_to_ecoli": LITERATURE_ECOLI_POSITIONS,
        "literature_to_h_pylori_1based": {
            position: index + 1 for position, index in mapped_indices.items()
        },
        "reference_bases": {
            position: hp_sequence[index]
            for position, index in mapped_indices.items()
        },
        "mapping_method": "global pairwise alignment of annotated 23S rRNA features",
    }
    (paths["reports"] / "reference_coordinate_validation.json").write_text(
        json.dumps(evidence, indent=2), encoding="utf-8"
    )
    return hp_record, hp_sequence, mapped_indices, evidence


def write_fasta(records: list[SeqRecord], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    SeqIO.write(records, path, "fasta")


def run_multiple_sequence_alignment(
    records: list[SeqRecord], reference: SeqRecord, project_root: Path
) -> tuple[Path, list[SeqRecord], str]:
    """Run MAFFT or MUSCLE and return parsed aligned sequences."""
    if not records:
        raise ValueError("Tidak ada sekuens lolos QC untuk alignment.")
    paths = project_paths(project_root)
    input_path = paths["processed"] / "sequences_for_alignment.fasta"
    output_path = paths["processed"] / "aligned_sequences.fasta"
    combined = [SeqRecord(Seq(str(reference.seq)), id=reference.id, description="reference")]
    combined.extend(records)
    write_fasta(combined, input_path)

    mafft = shutil.which("mafft")
    muscle = shutil.which("muscle")
    if mafft:
        command = [mafft, "--auto", "--thread", "1", str(input_path)]
        result = subprocess.run(
            command, check=True, capture_output=True, text=True, timeout=3600
        )
        output_path.write_text(result.stdout, encoding="utf-8")
        method = "MAFFT"
    elif muscle:
        command = [muscle, "-align", str(input_path), "-output", str(output_path)]
        subprocess.run(
            command, check=True, capture_output=True, text=True, timeout=3600
        )
        method = "MUSCLE"
    else:
        raise FileNotFoundError(
            "Executable MAFFT atau MUSCLE tidak ditemukan di PATH. "
            "Pasang salah satunya terlebih dahulu; MSA tidak diganti alignment "
            "pairwise."
        )

    alignment = list(AlignIO.read(output_path, "fasta"))
    if len(alignment) != len(combined):
        raise RuntimeError(
            f"MSA memuat {len(alignment)} record, diharapkan {len(combined)}."
        )
    lengths = {len(record.seq) for record in alignment}
    if len(lengths) != 1:
        raise RuntimeError("Alignment tidak memiliki panjang kolom yang konsisten.")
    if sum(record.id == reference.id for record in alignment) != 1:
        raise RuntimeError("Sekuens referensi tidak ditemukan tepat satu kali di MSA.")
    return output_path, alignment, method


def _aligned_reference_columns(
    aligned_reference: str, reference_sequence: str
) -> dict[int, int]:
    mapping: dict[int, int] = {}
    reference_index = 0
    for column, base in enumerate(aligned_reference):
        if base != "-":
            if reference_index >= len(reference_sequence):
                raise RuntimeError("Alignment memiliki residu referensi berlebih.")
            if base.upper() != reference_sequence[reference_index].upper():
                raise RuntimeError("Baris referensi MSA tidak cocok dengan sekuens asal.")
            mapping[reference_index] = column
            reference_index += 1
    if reference_index != len(reference_sequence):
        raise RuntimeError("Alignment kehilangan residu referensi.")
    return mapping


def detect_mutations(
    alignment: list[SeqRecord],
    reference_sequence: str,
    target_indices: dict[int, int],
    metadata: pd.DataFrame,
    project_root: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[int, dict[str, str]]]:
    """Call variants at aligned homologs of literature positions 2142 and 2143."""
    paths = project_paths(project_root)
    reference_rows = [
        record for record in alignment if record.id == HP_REFERENCE_ACCESSION
    ]
    if len(reference_rows) != 1:
        raise RuntimeError("MSA must contain exactly one 23S reference.")
    column_for_reference_index = _aligned_reference_columns(
        str(reference_rows[0].seq), reference_sequence
    )
    target_columns: dict[int, int] = {}
    for literature_position, reference_index in target_indices.items():
        if reference_index not in column_for_reference_index:
            raise RuntimeError(
                f"Posisi target A{literature_position} tidak termuat di MSA."
            )
        target_columns[literature_position] = column_for_reference_index[reference_index]

    metadata_by_accession = metadata.set_index("accession").to_dict("index")
    rows: list[dict[str, Any]] = []
    matrix: dict[int, dict[str, str]] = {2142: {}, 2143: {}}
    for aligned_record in alignment:
        if aligned_record.id == HP_REFERENCE_ACCESSION:
            continue
        record_metadata = metadata_by_accession.get(aligned_record.id, {})
        for literature_position, alignment_column in target_columns.items():
            reference_base = str(reference_rows[0].seq[alignment_column]).upper()
            sample_base = str(aligned_record.seq[alignment_column]).upper()
            if sample_base in {"-", "N"} or sample_base not in "ACGT":
                mutation = ""
                status = "not_callable"
            elif sample_base == reference_base:
                mutation = f"A{literature_position}A"
                status = "reference"
            else:
                mutation = f"A{literature_position}{sample_base}"
                status = (
                    "target_mutation"
                    if mutation in TARGET_MUTATIONS
                    else "other_variant"
                )
            matrix[literature_position][aligned_record.id] = (
                sample_base if sample_base in "ACGT-" else "N"
            )
            rows.append(
                {
                    "Accession Number": aligned_record.id,
                    "Organism": record_metadata.get("organism", ""),
                    "Sequence Length": record_metadata.get("sequence_length", ""),
                    "Reference Position": literature_position,
                    "Reference Nucleotide": reference_base,
                    "Sample Nucleotide": sample_base,
                    "Mutation": mutation,
                    "Mutation Status": status,
                    "Country": record_metadata.get("country", ""),
                    "Collection Year": record_metadata.get("collection_year", ""),
                }
            )
    results = pd.DataFrame(rows)
    summary = (
        results[results["Mutation Status"].isin(["target_mutation", "other_variant"])]
        .groupby(["Reference Position", "Mutation", "Mutation Status"], as_index=False)
        .agg(Count=("Accession Number", "nunique"))
    )
    callable_counts = (
        results[results["Mutation Status"] != "not_callable"]
        .groupby("Reference Position")["Accession Number"]
        .nunique()
        .to_dict()
    )
    summary["Callable Sequences"] = summary["Reference Position"].map(callable_counts)
    summary["Frequency (%)"] = (
        summary["Count"] / summary["Callable Sequences"].replace(0, np.nan) * 100
    )
    existing_mutations = set(summary["Mutation"])
    zero_target_rows = []
    for mutation in sorted(TARGET_MUTATIONS - existing_mutations):
        position = int(re.search(r"\d+", mutation).group(0))
        callable_count = int(callable_counts.get(position, 0))
        zero_target_rows.append(
            {
                "Reference Position": position,
                "Mutation": mutation,
                "Mutation Status": "target_mutation",
                "Count": 0,
                "Callable Sequences": callable_count,
                "Frequency (%)": 0.0 if callable_count else np.nan,
            }
        )
    if zero_target_rows:
        summary = pd.concat(
            [summary, pd.DataFrame(zero_target_rows)], ignore_index=True
        )
    summary = summary.sort_values(
        ["Reference Position", "Mutation"], ignore_index=True
    )
    results.to_csv(paths["tables"] / "mutation_results.csv", index=False)
    summary.to_csv(paths["tables"] / "mutation_summary.csv", index=False)
    return results, summary, matrix


def _mutation_counts(results: pd.DataFrame) -> pd.DataFrame:
    target_rows = results[results["Mutation"].isin(TARGET_MUTATIONS)]
    counts = (
        target_rows.groupby("Mutation")["Accession Number"]
        .nunique()
        .reindex(sorted(TARGET_MUTATIONS), fill_value=0)
        .rename("count")
        .reset_index()
    )
    callable_by_site = (
        results[results["Mutation Status"] != "not_callable"]
        .groupby("Reference Position")["Accession Number"]
        .nunique()
        .to_dict()
    )
    counts["callable_sequences"] = counts["Mutation"].map(
        lambda mutation: int(callable_by_site.get(int(re.search(r"\d+", mutation).group(0)), 0))
    )
    counts["frequency_percent"] = np.where(
        counts["callable_sequences"] > 0,
        counts["count"] / counts["callable_sequences"] * 100,
        np.nan,
    )
    return counts


def create_visualizations(
    alignment: list[SeqRecord],
    reference_sequence: str,
    target_indices: dict[int, int],
    results: pd.DataFrame,
    matrix: dict[int, dict[str, str]],
    metadata: pd.DataFrame,
    project_root: Path,
) -> list[Path]:
    """Create mutation plots, nucleotide heatmap, alignment view, and metadata plots."""
    paths = project_paths(project_root)
    sns.set_theme(style="whitegrid")
    saved: list[Path] = []
    mutation_counts = _mutation_counts(results)
    palette = dict(zip(sorted(TARGET_MUTATIONS), sns.color_palette("colorblind", 3)))

    bar_path = paths["figures"] / "mutation_distribution.png"
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.barplot(
        data=mutation_counts,
        x="Mutation",
        y="count",
        hue="Mutation",
        palette=palette,
        legend=False,
        ax=ax,
    )
    ax.set(title="Frekuensi mutasi target 23S rRNA", xlabel="Mutasi", ylabel="Jumlah sekuens")
    ax.text(
        0.01,
        -0.22,
        "Hitungan pada sekuens yang dapat dipanggil; bukan prevalensi resistensi populasi.",
        transform=ax.transAxes,
        fontsize=9,
    )
    fig.tight_layout()
    fig.savefig(bar_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    saved.append(bar_path)

    pie_path = paths["figures"] / "mutation_composition.png"
    nonzero = mutation_counts[mutation_counts["count"] > 0]
    fig, ax = plt.subplots(figsize=(6, 6))
    if nonzero.empty:
        ax.text(0.5, 0.5, "Tidak ada mutasi target teramati", ha="center", va="center")
        ax.axis("off")
    else:
        ax.pie(
            nonzero["count"],
            labels=nonzero["Mutation"],
            autopct="%1.1f%%",
            startangle=90,
        )
        ax.set_title("Komposisi mutasi target yang ditemukan")
    fig.tight_layout()
    fig.savefig(pie_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    saved.append(pie_path)

    heatmap_path = paths["figures"] / "target_nucleotide_heatmap.png"
    matrix_frame = pd.DataFrame(matrix)
    if not matrix_frame.empty:
        matrix_frame = matrix_frame.reindex(index=[2142, 2143])
        matrix_frame = matrix_frame.iloc[:, : min(80, matrix_frame.shape[1])]
    numeric = matrix_frame.replace(
        {"A": 0, "C": 1, "G": 2, "T": 3, "-": 4, "N": 5}
    ).astype(float)
    fig, ax = plt.subplots(figsize=(max(8, numeric.shape[1] * 0.16), 3.5))
    sns.heatmap(
        numeric,
        cmap=sns.color_palette(["#4477AA", "#EE6677", "#228833", "#CCBB44", "#BBBBBB", "#EEEEEE"], as_cmap=True),
        vmin=0,
        vmax=5,
        cbar_kws={
            "ticks": [0.4, 1.25, 2.1, 2.95, 3.8, 4.65],
            "label": "Nukleotida",
        },
        yticklabels=[f"A{position}" for position in numeric.index],
        ax=ax,
    )
    colorbar = ax.collections[0].colorbar
    colorbar.set_ticklabels(["A", "C", "G", "T", "-", "N"])
    ax.set_title("Variasi nukleotida pada posisi homolog target")
    ax.set_xlabel("Accession (maksimum 80 pertama)")
    ax.set_ylabel("Posisi literatur")
    ax.set_xticklabels(ax.get_xticklabels(), rotation=90, fontsize=6)
    fig.tight_layout()
    fig.savefig(heatmap_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    saved.append(heatmap_path)

    aligned_reference = next(
        str(record.seq) for record in alignment if record.id == HP_REFERENCE_ACCESSION
    )
    reference_column_map = _aligned_reference_columns(aligned_reference, reference_sequence)
    target_columns = [reference_column_map[index] for index in target_indices.values()]
    lower = max(0, min(target_columns) - 20)
    upper = min(len(aligned_reference), max(target_columns) + 21)
    alignment_records = [
        record for record in alignment if record.id == HP_REFERENCE_ACCESSION
    ] + [record for record in alignment if record.id != HP_REFERENCE_ACCESSION][:30]
    labels = [record.id for record in alignment_records]
    segment = np.array([list(str(record.seq)[lower:upper]) for record in alignment_records])
    coding = {base: index for index, base in enumerate("ACGT-N")}
    encoded = np.array([[coding.get(base.upper(), 5) for base in row] for row in segment])
    alignment_path = paths["figures"] / "target_alignment_window.png"
    fig, ax = plt.subplots(
        figsize=(max(10, (upper - lower) * 0.22), max(4, len(labels) * 0.18))
    )
    sns.heatmap(
        encoded,
        cmap=sns.color_palette(
            ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#BBBBBB", "#EEEEEE"],
            as_cmap=True,
        ),
        vmin=0,
        vmax=5,
        cbar=False,
        yticklabels=labels,
        xticklabels=False,
        ax=ax,
    )
    for position, column in zip(target_indices, target_columns):
        if lower <= column < upper:
            ax.axvline(column - lower + 0.5, color="black", linewidth=1)
            ax.text(column - lower + 0.5, -0.3, f"A{position}", ha="center", fontsize=8)
    ax.set_title("Cuplikan alignment di sekitar homolog posisi target")
    ax.set_xlabel("Kolom alignment (MAFFT/MUSCLE)")
    ax.set_ylabel("Accession (maksimum 30 sekuens)")
    ax.tick_params(axis="y", labelsize=6)
    fig.tight_layout()
    fig.savefig(alignment_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    saved.append(alignment_path)

    callable_rows = results[results["Mutation Status"] != "not_callable"]
    variant_rows = callable_rows[callable_rows["Mutation Status"] == "target_mutation"]
    by_year = variant_rows[variant_rows["Collection Year"].astype(str).str.match(r"^(19|20)\d{2}$")]
    if not by_year.empty:
        year_counts = (
            by_year.groupby(["Collection Year", "Mutation"])["Accession Number"]
            .nunique()
            .reset_index(name="Count")
        )
        year_path = paths["figures"] / "mutations_by_year.png"
        fig, ax = plt.subplots(figsize=(9, 5))
        sns.barplot(
            data=year_counts,
            x="Collection Year",
            y="Count",
            hue="Mutation",
            ax=ax,
        )
        ax.set(title="Mutasi target menurut tahun koleksi", xlabel="Tahun koleksi", ylabel="Jumlah sekuens")
        fig.tight_layout()
        fig.savefig(year_path, dpi=180, bbox_inches="tight")
        plt.close(fig)
        saved.append(year_path)

    by_country = variant_rows[variant_rows["Country"].astype(str).str.len() > 0]
    if not by_country.empty:
        country_counts = (
            by_country.groupby(["Country", "Mutation"])["Accession Number"]
            .nunique()
            .reset_index(name="Count")
        )
        top_countries = country_counts.groupby("Country")["Count"].sum().nlargest(15).index
        country_counts = country_counts[country_counts["Country"].isin(top_countries)]
        country_path = paths["figures"] / "mutations_by_country.png"
        fig, ax = plt.subplots(figsize=(10, 6))
        sns.barplot(
            data=country_counts,
            y="Country",
            x="Count",
            hue="Mutation",
            ax=ax,
        )
        ax.set(title="Mutasi target pada negara dengan data terbanyak", xlabel="Jumlah sekuens", ylabel="Negara")
        fig.tight_layout()
        fig.savefig(country_path, dpi=180, bbox_inches="tight")
        plt.close(fig)
        saved.append(country_path)
    return saved


def summarize_results(
    raw_count: int,
    qc: pd.DataFrame,
    accepted_records: list[SeqRecord],
    results: pd.DataFrame,
    summary: pd.DataFrame,
    retrieval_manifest: dict[str, Any],
    coordinate_evidence: dict[str, Any],
    alignment_method: str,
    project_root: Path,
) -> str:
    """Export a factual Indonesian summary from observed tables."""
    paths = project_paths(project_root)
    included = int((qc["status"] == "included").sum()) if not qc.empty else 0
    excluded = int((qc["status"] == "excluded").sum()) if not qc.empty else 0
    duplicate_count = (
        int(qc["exclusion_reasons"].eq("duplicate_sequence").sum())
        if not qc.empty
        else 0
    )
    passed_sequence_qc = included + duplicate_count
    callable_records = (
        results[results["Mutation Status"] != "not_callable"]["Accession Number"]
        .nunique()
        if not results.empty
        else 0
    )
    accepted_accessions = {record.id for record in accepted_records}
    accepted_qc = qc[qc["accession"].isin(accepted_accessions)] if not qc.empty else qc
    missing_country = int(accepted_qc["country"].fillna("").eq("").sum())
    missing_year = int(accepted_qc["collection_year"].fillna("").eq("").sum())
    mutation_counts = _mutation_counts(results) if not results.empty else pd.DataFrame()
    target_total = (
        int(mutation_counts["count"].sum()) if not mutation_counts.empty else 0
    )
    lines = [
        "RINGKASAN PENELITIAN: VARIASI 23S rRNA H. pylori",
        "=" * 58,
        f"Tanggal pengambilan/cache NCBI: {retrieval_manifest.get('retrieved_at', 'lihat manifest')}",
        f"Query Entrez: {retrieval_manifest.get('query', SEARCH_TERM)}",
        f"Record ditemukan NCBI: {retrieval_manifest.get('total_found', raw_count)}",
        f"Record mentah dimuat: {raw_count}",
        f"Record lolos QC sebelum deduplikasi: {passed_sequence_qc}",
        f"Record gagal kriteria QC: {excluded - duplicate_count}",
        f"Duplikat sekuens dikeluarkan: {duplicate_count}",
        f"Record dikeluarkan setelah QC/deduplikasi: {excluded}",
        f"Sekuens unik yang dianalisis: {len(accepted_records)}",
        f"Sekuens callable pada setidaknya satu posisi target: {callable_records}",
        f"Sekuens tanpa metadata negara: {missing_country}",
        f"Sekuens tanpa metadata tahun koleksi: {missing_year}",
        f"Total kejadian mutasi target (per posisi): {target_total}",
        f"Metode alignment: {alignment_method}",
        "Pemetaan koordinat tervalidasi: "
        + json.dumps(
            coordinate_evidence["literature_to_h_pylori_1based"],
            sort_keys=True,
        ),
        "",
        "Frekuensi mutasi target (jumlah sekuens / persen callable):",
    ]
    if mutation_counts.empty:
        lines.append("- Tidak tersedia: tidak ada hasil mutasi callable.")
    else:
        for row in mutation_counts.itertuples(index=False):
            lines.append(
                f"- {row.Mutation}: {row.count}/{row.callable_sequences} "
                f"({row.frequency_percent:.2f}%)"
            )
    lines.extend(
        [
            "",
            "Interpretasi: variasi yang terdeteksi adalah temuan genotipik pada",
            "kumpulan record GenBank yang lolos QC. Deteksi varian terkait",
            "klaritromisin tidak membuktikan resistensi fenotipik tanpa hasil",
            "uji kepekaan/MIC. Frekuensi record publik bukan prevalensi populasi.",
            "",
            "Keterbatasan: GenBank merupakan sampel convenience; metadata dapat",
            "hilang; record dapat berupa amplicon parsial; kualitas, duplikasi,",
            "cakupan target, dan nomenklatur koordinat membatasi perbandingan.",
            "Hasil yang dihasilkan notebook harus ditafsirkan bersama tabel QC,",
            "manifest NCBI, dan referensi primer.",
        ]
    )
    report = "\n".join(lines)
    report_path = paths["reports"] / "research_summary.txt"
    report_path.write_text(report, encoding="utf-8")
    return report


def export_analysis_inputs(
    raw_records: list[SeqRecord],
    accepted_records: list[SeqRecord],
    aligned_path: Path,
    project_root: Path,
) -> None:
    """Write raw/filtered/aligned FASTA deliverables in organized folders."""
    paths = project_paths(project_root)
    write_fasta(raw_records, paths["raw"] / "raw_sequences.fasta")
    write_fasta(accepted_records, paths["processed"] / "filtered_sequences.fasta")
    write_fasta(accepted_records, paths["tables"] / "filtered_sequences.fasta")
    final_alignment = paths["tables"] / "aligned_sequences.fasta"
    shutil.copyfile(aligned_path, final_alignment)
