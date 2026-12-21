import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

from citeproc import (
    Citation,
    CitationItem,
    CitationStylesBibliography,
    CitationStylesStyle,
    formatter,
)
from citeproc.source.json import CiteProcJSON

CSL_DIR = Path(__file__).resolve().parent.parent / "csl_styles"
CSL_NS = {"cs": "http://purl.org/net/xbiblio/csl"}


def list_available_csl_styles() -> list[dict]:
    """Возвращает список всех .csl стилей Mendeley, лежащих в backend/app/csl_styles/."""
    styles = []
    if not CSL_DIR.exists():
        return styles
    for csl_file in sorted(CSL_DIR.glob("*.csl")):
        try:
            root = ET.parse(csl_file).getroot()
            title_el = root.find(".//cs:info/cs:title", CSL_NS)
            cat_el = root.find(".//cs:info/cs:category[@citation-format]", CSL_NS)
            styles.append({
                "id": csl_file.stem,
                "filename": csl_file.name,
                "title": title_el.text.strip() if title_el is not None and title_el.text else csl_file.stem,
                "citation_format": cat_el.attrib.get("citation-format", "author-date") if cat_el is not None else "author-date",
            })
        except Exception:
            continue
    return styles


def get_csl_metadata(csl_filename: str | None) -> dict | None:
    """Читает официальное название и тип (numeric / author-date) из конкретного .csl файла."""
    if not csl_filename:
        return None
    csl_path = CSL_DIR / csl_filename
    if not csl_path.exists():
        return None
    try:
        root = ET.parse(csl_path).getroot()
        title_el = root.find(".//cs:info/cs:title", CSL_NS)
        cat_el = root.find(".//cs:info/cs:category[@citation-format]", CSL_NS)
        return {
            "title": title_el.text.strip() if title_el is not None and title_el.text else csl_path.stem,
            "citation_format": cat_el.attrib.get("citation-format", "author-date") if cat_el is not None else "author-date",
            "path": str(csl_path),
        }
    except Exception:
        return None


def format_reference_example(csl_filename: str) -> str:
    """Генерирует эталонный пример ссылки через citeproc-py по выбранному .csl файлу."""
    csl_path = CSL_DIR / csl_filename
    if not csl_path.exists():
        return ""
    sample_data = [{
        "id": "ref1",
        "type": "article-journal",
        "title": "Academic Publishing Compliance",
        "author": [{"family": "Bozorov", "given": "Huseyn"}],
        "container-title": "Journal of Computer Science",
        "issued": {"date-parts": [[2026]]},
        "volume": "14",
        "page": "101-115",
        "DOI": "10.1000/jcs.2026",
    }]
    bib_source = CiteProcJSON(sample_data)
    style = CitationStylesStyle(str(csl_path), validate=False)
    bibliography = CitationStylesBibliography(style, bib_source, formatter.plain)
    bibliography.register(Citation([CitationItem("ref1")]))
    return "".join(str(item) for item in bibliography.bibliography()).strip()


def _extract_ref_year(entry: str) -> int | None:
    """Извлекает ровно один год публикации на библиографическую запись."""
    m = re.search(r"\(((?:19|20)\d{2})[a-z]?(?:[,\s][^)]*)?\)", entry)
    if m:
        return int(m.group(1))
    m = re.search(r"\b((?:19|20)\d{2})\b", entry)
    return int(m.group(1)) if m else None


def _sort_key_ref(entry: str) -> str:
    """Key for the A-Z check: only the first author's surname or the organisation name.

    Everything from the year onward (title, publisher, wrapped fragments) is ignored,
    so it can never affect the alphabetical order.
    """
    s = entry.strip()
    s = re.sub(r"^(?:\[\d+\]|\d+[\.)])\s*", "", s)
    s = re.sub(r"^(?:the|a|an)\s+", "", s, flags=re.I)
    s = re.sub(r"^(?:van|von|der|den|de|del|di|la|le)\s+", "", s, flags=re.I)

    # keep only the author part, i.e. the text before the year
    author_part = re.split(r"\(\s*(?:19|20)\d{2}|\b(?:19|20)\d{2}\b", s, maxsplit=1)[0]
    if author_part.strip():
        s = author_part

    # "Day, R. A., & Gastel, B." -> "Day" (APA sorts by first author's surname)
    if "," in s:
        s = s.split(",", 1)[0]

    s = re.sub(r"[^a-zA-Z0-9\s-]", " ", s).lower()
    return " ".join(s.split())


def _find_alphabet_violation(entries: list[str]) -> tuple[str, str] | None:
    """Returns the first pair of neighbouring entries that is out of A-Z order, else None.

    Only entries with a publication year are checked, so wrapped fragments
    (e.g. a lone "Cambridge University Press.") are ignored. Equal keys (same
    first author) are allowed.
    """
    real = [e for e in entries if _extract_ref_year(e) is not None]
    keyed = [(e, _sort_key_ref(e)) for e in real]
    keyed = [(e, k) for e, k in keyed if k]
    for (prev_e, prev_k), (cur_e, cur_k) in zip(keyed, keyed[1:]):
        if cur_k < prev_k:
            return prev_e, cur_e
    return None


def check_citations(
    body_paragraphs: list[str],
    reference_lines: list[str],
    preset: dict,
) -> list[dict]:
    issues = []
    style = preset.get("citation_style", "apa")
    csl_file = preset.get("csl_file")
    recency_years = preset.get("recency_years", 5)
    recency_min_pct = preset.get("recency_min_pct", 50)
    require_doi = preset.get("require_doi", False)

    csl_meta = get_csl_metadata(csl_file)
    style_display_name = (
        csl_meta["title"]
        if csl_meta
        else preset.get("citation_label", "IEEE" if style == "ieee" else "APA 7th Edition")
    )
    is_numeric_style = (
        csl_meta["citation_format"] == "numeric"
        if csl_meta
        else (style == "ieee")
    )

    full_body = "\n".join(body_paragraphs)
    clean_refs = [r.strip() for r in reference_lines if len(r.strip()) > 10]

    if not clean_refs:
        issues.append({
            "id": "ref_empty",
            "category": "citations",
            "severity": "critical",
            "title": "References section is empty or unrecognized",
            "detail": "No formatted bibliographic entries were detected after the References heading.",
            "suggestion_en": f"Please provide a complete References section formatted according to {style_display_name} guidelines.",
            "suggestion_id": f"Mohon lengkapi bagian Daftar Pustaka sesuai dengan pedoman {style_display_name}."
        })
        return issues

    # 1. Literature Recency Check (one publication year per entry)
    current_year = datetime.now().year
    years = [y for r in clean_refs if (y := _extract_ref_year(r)) is not None]
    recent_years = [y for y in years if y >= current_year - recency_years]
    doi_count = sum(1 for r in clean_refs if "doi.org" in r.lower() or "doi:" in r.lower())

    if years:
        recent_ratio = round((len(recent_years) / len(years)) * 100)
        if recent_ratio < recency_min_pct:
            issues.append({
                "id": "ref_recency",
                "category": "citations",
                "severity": "warning",
                "title": f"Literature recency below standard ({recent_ratio}% vs. required ≥{recency_min_pct}% within {recency_years} yrs)",
                "detail": f"Only {len(recent_years)} of {len(years)} dated references were published since {current_year - recency_years}.",
                "suggestion_en": f"Please update the bibliography so at least {recency_min_pct}% of cited sources are primary literature published within the last {recency_years} years.",
                "suggestion_id": f"Mohon perbarui daftar pustaka agar minimal {recency_min_pct}% sumber diterbitkan dalam {recency_years} tahun terakhir."
            })
        else:
            issues.append({
                "id": "ref_recency_ok",
                "category": "citations",
                "severity": "passed",
                "title": f"Literature recency compliant ({recent_ratio}% within last {recency_years} years)",
                "detail": f"Verified {len(clean_refs)} entries ({len(recent_years)} published since {current_year - recency_years}).",
                "suggestion_en": "",
                "suggestion_id": ""
            })

    # 2. Active DOI Coverage Check
    if require_doi:
        if doi_count < len(clean_refs):
            issues.append({
                "id": "ref_doi_missing",
                "category": "citations",
                "severity": "warning",
                "title": f"Incomplete DOI links in References ({doi_count}/{len(clean_refs)} entries include DOI)",
                "detail": "Journal guidelines require active Digital Object Identifiers (https://doi.org/...) wherever available.",
                "suggestion_en": "Please include active Digital Object Identifiers (DOIs) for all primary journal references using a reference manager (Mendeley/Zotero).",
                "suggestion_id": "Mohon lengkapi tautan DOI aktif pada setiap referensi jurnal menggunakan Mendeley/Zotero."
            })
        else:
            issues.append({
                "id": "ref_doi_ok",
                "category": "citations",
                "severity": "passed",
                "title": f"All {doi_count} references include active DOI links (100%)",
                "detail": f"Bibliographic metadata conforms to Crossref / {style_display_name} DOI standards.",
                "suggestion_en": "",
                "suggestion_id": ""
            })

    # 3. Cross-reference check (Numeric CSL / IEEE vs Author-Year CSL / APA)
    if is_numeric_style:
        in_text_nums = set(int(n) for n in re.findall(r"\[(\d+)\]", full_body))
        ref_nums = set()
        for r in clean_refs:
            m = re.match(r"^(?:\[(\d+)\]|(\d+)\.)", r)
            if m:
                ref_nums.add(int(m.group(1) or m.group(2)))

        missing_in_refs = sorted(in_text_nums - ref_nums)
        uncited_in_body = sorted(ref_nums - in_text_nums)

        if missing_in_refs:
            issues.append({
                "id": "ieee_missing_refs",
                "category": "citations",
                "severity": "critical",
                "title": f"In-text citations {missing_in_refs} missing from References",
                "detail": f"Numbered citations appear in the manuscript body without matching {style_display_name} bibliography entries.",
                "suggestion_en": f"Please add complete {style_display_name} reference entries for citations {missing_in_refs} in the References section.",
                "suggestion_id": f"Mohon tambahkan sumber referensi {style_display_name} yang hilang untuk kutipan {missing_in_refs} di Daftar Pustaka."
            })
        if uncited_in_body:
            issues.append({
                "id": "ieee_uncited",
                "category": "citations",
                "severity": "warning",
                "title": f"Uncited entries in References list: {uncited_in_body}",
                "detail": "These bibliography items are listed at the end but never cited in the main text.",
                "suggestion_en": f"Please cite references {uncited_in_body} in the body text or remove them from the bibliography.",
                "suggestion_id": f"Mohon kutip referensi {uncited_in_body} di dalam teks atau hapus dari Daftar Pustaka."
            })
        if not missing_in_refs and not uncited_in_body:
            issues.append({
                "id": "ieee_sync_ok",
                "category": "citations",
                "severity": "passed",
                "title": f"All numbered citations match the {style_display_name} References list",
                "detail": f"Verified {len(in_text_nums)} unique numbered citations across the manuscript.",
                "suggestion_en": "",
                "suggestion_id": ""
            })
    else:
        paren_blocks = re.findall(r"\(([^()]*\b(?:19\d{2}|20\d{2})\b[^()]*)\)", full_body)
        cited_surnames = set()
        for block in paren_blocks:
            for surname, _year in re.findall(
                r"\b([A-Z][a-zA-Z\-]+)(?:\s+(?:et al\.|&|and)\s+[A-Z][a-zA-Z\-]+)?,\s*(19\d{2}|20\d{2})\b",
                block,
            ):
                cited_surnames.add(surname.lower())

        ref_text_lower = "\n".join(clean_refs).lower()
        missing_authors = [s.capitalize() for s in sorted(cited_surnames) if s not in ref_text_lower]

        if missing_authors:
            issues.append({
                "id": "apa_missing_refs",
                "category": "citations",
                "severity": "critical",
                "title": f"Unmatched in-text citations ({len(missing_authors)}): {', '.join(missing_authors[:6])}",
                "detail": "These authors are cited in the manuscript body but do not appear in the References section.",
                "suggestion_en": f"Please include full {style_display_name} reference entries for cited sources: {', '.join(missing_authors)}.",
                "suggestion_id": f"Mohon lengkapi referensi {style_display_name} yang dikutip dalam teks namun belum ada di Daftar Pustaka: {', '.join(missing_authors)}."
            })
        else:
            issues.append({
                "id": "apa_sync_ok",
                "category": "citations",
                "severity": "passed",
                "title": f"All in-text citations match the {style_display_name} References list",
                "detail": f"Cross-checked {len(cited_surnames)} unique cited author surnames.",
                "suggestion_en": "",
                "suggestion_id": ""
            })

        # Alphabetical order (first-author surname / organisation only; fragments ignored)
        violation = _find_alphabet_violation(clean_refs)
        if violation:
            prev_e, cur_e = violation
            issues.append({
                "id": "apa_alphabet",
                "category": "citations",
                "severity": "warning",
                "title": "References list is not sorted alphabetically",
                "detail": (
                    f"{style_display_name} requires references to be ordered strictly from A to Z by first author surname. "
                    f"Out of order: \"{prev_e[:50]}…\" is followed by \"{cur_e[:50]}…\"."
                ),
                "suggestion_en": f"Please sort the References list alphabetically by the first author's surname according to {style_display_name} guidelines.",
                "suggestion_id": f"Mohon urutkan Daftar Pustaka secara alfabetis berdasarkan nama belakang penulis pertama sesuai standar {style_display_name}."
            })
        elif any(_extract_ref_year(r) is not None for r in clean_refs):
            issues.append({
                "id": "apa_alphabet_ok",
                "category": "citations",
                "severity": "passed",
                "title": "References list is properly alphabetized (A–Z)",
                "detail": "All bibliographic entries follow strict alphabetical ordering.",
                "suggestion_en": "",
                "suggestion_id": ""
            })

    return issues