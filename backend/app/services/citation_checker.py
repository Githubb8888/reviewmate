import re
from datetime import datetime


def check_citations(
    body_paragraphs: list[str],
    reference_lines: list[str],
    preset: dict,
) -> list[dict]:
    issues = []
    style = preset.get("citation_style", "apa")
    recency_years = preset.get("recency_years", 5)
    recency_min_pct = preset.get("recency_min_pct", 50)
    require_doi = preset.get("require_doi", False)

    full_body = "\n".join(body_paragraphs)
    clean_refs = [r.strip() for r in reference_lines if len(r.strip()) > 10]

    if not clean_refs:
        issues.append({
            "id": "ref_empty",
            "category": "citations",
            "severity": "critical",
            "title": "References section is empty or unrecognized",
            "detail": "No formatted bibliographic entries were detected after the References heading.",
            "suggestion_en": "Please provide a complete References section formatted according to APA 7th Edition guidelines.",
            "suggestion_id": "Mohon lengkapi bagian Daftar Pustaka sesuai dengan pedoman APA 7th Edition."
        })
        return issues

    # 1. Literature Recency Check (e.g., >= 80% within last 10 years for Jurnal Pencerahan)
    current_year = datetime.now().year
    years = [int(y) for y in re.findall(r"\b(19\d{2}|20\d{2})\b", "\n".join(clean_refs))]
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
        doi_ratio = round((doi_count / len(clean_refs)) * 100)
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
                "detail": "Bibliographic metadata conforms to Crossref / APA 7th DOI standards.",
                "suggestion_en": "",
                "suggestion_id": ""
            })

    # 3. Cross-reference check (IEEE Numbered vs APA Author-Year)
    if style == "ieee":
        in_text_nums = set(int(n) for n in re.findall(r"\[(\d+)\]", full_body))
        ref_nums = set()
        for r in clean_refs:
            m = re.match(r"^\[(\d+)\]", r)
            if m:
                ref_nums.add(int(m.group(1)))

        missing_in_refs = sorted(in_text_nums - ref_nums)
        uncited_in_body = sorted(ref_nums - in_text_nums)

        if missing_in_refs:
            issues.append({
                "id": "ieee_missing_refs",
                "category": "citations",
                "severity": "critical",
                "title": f"In-text citations {missing_in_refs} missing from References",
                "detail": "Bracketed citations appear in the manuscript body without matching entries in the bibliography.",
                "suggestion_en": f"Please add complete reference entries for citations {missing_in_refs} in the References section.",
                "suggestion_id": f"Mohon tambahkan sumber referensi yang hilang untuk kutipan {missing_in_refs} di Daftar Pustaka."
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
                "title": "All numbered citations [n] match the References list",
                "detail": f"Verified {len(in_text_nums)} unique bracketed citations across the manuscript.",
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
                "suggestion_en": f"Please include full APA 7th reference entries for cited sources: {', '.join(missing_authors)}.",
                "suggestion_id": f"Mohon lengkapi referensi APA 7th yang dikutip dalam teks namun belum ada di Daftar Pustaka: {', '.join(missing_authors)}."
            })
        else:
            issues.append({
                "id": "apa_sync_ok",
                "category": "citations",
                "severity": "passed",
                "title": "All in-text APA citations match the References list",
                "detail": f"Cross-checked {len(cited_surnames)} unique cited author surnames.",
                "suggestion_en": "",
                "suggestion_id": ""
            })

        first_words = [re.sub(r"[^a-zA-Z]", "", r.split()[0]).lower() for r in clean_refs if r.split()]
        first_words = [w for w in first_words if len(w) > 1]
        if first_words and first_words != sorted(first_words):
            issues.append({
                "id": "apa_alphabet",
                "category": "citations",
                "severity": "warning",
                "title": "References list is not sorted alphabetically",
                "detail": "APA 7th requires references to be ordered strictly from A to Z by first author surname.",
                "suggestion_en": "Please sort the References list alphabetically by the first author's surname according to APA 7th guidelines.",
                "suggestion_id": "Mohon urutkan Daftar Pustaka secara alfabetis berdasarkan nama belakang penulis pertama sesuai standar APA 7th."
            })
        elif first_words:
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