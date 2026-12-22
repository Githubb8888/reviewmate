import inspect
import io
import re
from collections import Counter
import pypdfium2 as pdfium
from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfReader
from spellchecker import SpellChecker
from app.services.presets import get_preset
from app.services.citation_checker import check_citations
from app.services.scope_checker import check_research_gap, check_scope
from app.services.pdf_fixes import (
    HEADER_FOOTER_RE,
    extract_title,
    extract_abstract,
    has_abstract_section,
    extract_keywords,
    extract_main_heading_numbers,
    is_heading_numbering_sequential,
    is_title_continuation,
    is_valid_scientific_token,
)

INDONESIAN_HEADINGS = {
    "abstract": {"abstrak"},
    "introduction": {"pendahuluan"},
    "method": {"metode", "metode penelitian", "metodologi", "metodologi penelitian"},
    "results": {"hasil", "hasil penelitian", "hasil dan pembahasan"},
    "conclusion": {
        "simpulan",
        "kesimpulan",
        "simpulan dan saran",
        "kesimpulan dan saran",
        "simpulan dan rekomendasi",
        "kesimpulan dan rekomendasi",
    },
    "references": {"daftar pustaka", "daftar rujukan"},
}

_HEADER_NON_TITLE_RE = re.compile(
    r"\b(jl\.|jalan|street|st\.|ave\.|no\.|university|universitas|institut|institute|"
    r"department|departemen|faculty|fakultas|college|sekolah tinggi|program studi|"
    r"prodi|jurusan|abstract|abstrak|keywords?|kata kunci)\b|@",
    re.I,
)

_ABS_SKIP_RE = re.compile(
    r"^(©|article\s+info|article\s+history|submitted|first\s+revised|"
    r"accepted|first\s+available|publication\s+date|\*?correspondence|"
    r"\d+\s+[A-Z]|e-?mail\s*:)",
    re.I,
)

_TITLE_CONNECTORS = {
    "OF", "IN", "ON", "FOR", "TO", "AND", "OR", "WITH", "THE", "A", "AN",
    "BY", "FROM", "AT", "AS", "USING", "BASED", "VIA", "INTO", "OVER",
    "DI", "KE", "DARI", "DAN", "ATAU", "PADA", "UNTUK", "DALAM",
    "TERHADAP", "DENGAN", "MELALUI",
}

_BOILERPLATE_LINE_RE = re.compile(
    r"^(research article|original article|original research|review article|"
    r"editorial|jurnal\s+upi|indonesian\s+journal|journal\s+of\b|"
    r"journal\s+homepage|telnect|available\s+online|"
    r"vol\.|volume\s+\d|issn|e-?issn|p-?issn|doi\s*:|https?://|jl$|ijost$)",
    re.I,
)

_HEADING_KW_RE = re.compile(
    r"\b(introduction|pendahuluan|literature|tinjauan|method|methods|methodology|metode|"
    r"result|results|hasil|finding|discussion|pembahasan|conclusion|kesimpulan|simpulan|"
    r"reference|references|daftar pustaka|acknowledg|ucapan|framework|kerangka|background|"
    r"latar|overview|related|system|design|implementation|evaluation|experiment|"
    r"testing|pengujian|analisis|analysis|saran)\b",
    re.I,
)

_JUNK_TOKEN_RE = re.compile(
    r"\b(?:lorem\s+ipsum|bla\s+bla|blah\s+blah|бла\s+бла|tbd|todo|xxx)\b",
    re.I,
)
_REPEAT_CHAR_RE = re.compile(r"([A-Za-zА-Яа-яЁё])\1{3,}")
_SKIP_TOKEN_RE = re.compile(
    r"^(?:https?://|doi:|10\.\d{4,9}/|\S+@\S+|\d{4}-\d{4}-\d{4}-\d{3}[\dX])$",
    re.I,
)

_SPELL_EN = SpellChecker(language="en")

_ACADEMIC_WHITELIST = {
    "reviewmate", "imrad", "sinta", "ojs", "orcid", "doi", "csl", "docx",
    "fastapi", "postgresql", "pypdf", "pypdfium", "pytest", "pydantic",
    "preflight", "metadata", "bilingual", "dataset", "frontend", "backend",
    "serverless", "vercel", "github", "json", "xml", "api", "rest", "restful",
    "cors", "spa", "crud", "jwt", "html", "css", "llm", "llms", "nlp",
    "indonesia", "indonesian", "upi", "bandung", "abstrak", "pendahuluan",
    "metode", "metodologi", "hasil", "pembahasan", "simpulan", "kesimpulan",
    "daftar", "pustaka", "saran", "rekomendasi", "kata", "kunci",
    "multi", "semi", "auto", "inter", "intra", "non", "pre", "post",
    "micro", "macro", "cyber", "pseudo", "meta",
    "digitalization", "wifi", "moringa", "amotivation", "amotivating",
    "apps", "chatbots", "icall", "pairwork", "posttest", "pretest",
    "lessonwriter", "lessonplans","downlink", "uplink", "beamforming", "codebook", "precoding",
"subcarrier", "transceiver", "backhaul", "mmwave", "mimo",
}

_ID_STOPWORDS_RE = re.compile(
    r"\b(yang|dan|untuk|dalam|dengan|tidak|pada|dari|ini|itu|ke|di|"
    r"adalah|sebagai|sebelum|sampai|harus|banyak|juga|karena|atau|"
    r"dapat|akan|telah|oleh|bisa|tanpa|secara|lebih|sudah|masih|"
    r"kami|kita|mereka|namun|tetapi|sering|biasanya|melalui|terhadap|"
    r"perlu|antara|tersebut|seperti|hanya|bahwa|saat|tentang|setiap|"
    r"kata|kunci|naskah|penelitian|hasil|metode|jurnal|mitra|bestari|"
    r"abstrak|pendahuluan|pembahasan|kesimpulan|simpulan|daftar|pustaka)\b",
    re.I,
)

_ID_AFFIX_RE = re.compile(
    r"^(?:ke\w+an|pe[mnr]?\w+an|di\w+(?:kan|i)|me[mnr]?\w+(?:kan|i)|ber\w+kan)$",
    re.I,
)


def _find_suspect_tokens(paragraphs: list[str], limit: int = 5) -> list[str]:
    # Поиск плейсхолдеров, повторов символов и склеенных слов
    suspects = []
    seen = set()

    for p in paragraphs:
        if _JUNK_TOKEN_RE.search(p):
            for m in _JUNK_TOKEN_RE.finditer(p):
                tok = m.group(0).strip()
                key = tok.lower()
                if key not in seen:
                    seen.add(key)
                    suspects.append(tok)
                    if len(suspects) >= limit:
                        return suspects

        for raw_tok in re.findall(r"[A-Za-zА-Яа-яЁё\-_/]{4,}", p):
            tok = raw_tok.strip("-_/")
            if not tok or _SKIP_TOKEN_RE.match(tok):
                continue
            key = tok.lower()
            if key in seen:
                continue

            has_repeat = bool(_REPEAT_CHAR_RE.search(tok))
            too_long = len(tok) >= 26 and "-" not in tok and "/" not in tok
            mid_camel = bool(re.search(r"[a-z]{4,}[A-Z][a-z]{4,}", tok))

            if has_repeat or too_long or mid_camel:
                seen.add(key)
                suspects.append(tok)
                if len(suspects) >= limit:
                    return suspects

    return suspects


def _is_valid_british_variant(word: str) -> bool:
    # Проверка британских написаний (-ise, -yse, -our, -re) по американскому словарю
    variants = []
    if re.search(r"is(e|ed|es|ing|ation|ations)$", word):
        variants.append(re.sub(r"is(e|ed|es|ing|ation|ations)$", r"iz\1", word))
    if re.search(r"ys(e|ed|es|ing)$", word):
        variants.append(re.sub(r"ys(e|ed|es|ing)$", r"yz\1", word))
    if word.endswith("our"):
        variants.append(word[:-3] + "or")
    if word.endswith("ours"):
        variants.append(word[:-4] + "ors")
    if word.endswith("re"):
        variants.append(word[:-2] + "er")
    if not variants:
        return False
    return any(v not in _SPELL_EN.unknown([v]) for v in variants)


def _check_spelling_en(
    paragraphs: list[str],
    limit: int = 10,
    page_map: list[tuple[int, str]] | None = None,
) -> list[str]:
    # Проверка орфографии английского текста с пропуском индонезийских абзацев, URL и дефисных слов
    full_text = " ".join(paragraphs)
    total_id_hits = len(_ID_STOPWORDS_RE.findall(full_text))
    total_en_hits = len(
        re.findall(
            r"\b(the|and|for|with|that|this|from|are|was|were|have|has|not|but|can|which|their|our)\b",
            full_text,
            re.I,
        )
    )
    if total_id_hits > total_en_hits * 1.2:
        return []

    candidates: list[str] = []
    seen = set()
    in_id_abstract = False

    for p in paragraphs:
        low_p = p.strip().lower()

        if re.match(r"^abstrak\s*(?:[:\-–—]|$)", low_p):
            in_id_abstract = True
            continue
        if in_id_abstract:
            if re.match(r"^(abstract|introduction|pendahuluan|1\.\s*introduction)\s*(?:[:\-–—]|$)", low_p):
                in_id_abstract = False
            else:
                continue

        if re.match(r"^kata\s+kunci\s*(?:[:\-–—]|$)", low_p):
            continue

        words_in_p = re.findall(r"\b[a-zA-Z]{2,}\b", p)
        if words_in_p:
            id_hits = len(_ID_STOPWORDS_RE.findall(p))
            en_hits = len(
                re.findall(r"\b(the|and|for|with|that|this|from|are|was|were|have|has|is|of|in|to)\b", p, re.I)
            )
            if id_hits >= 1 and id_hits >= en_hits:
                continue

        cleaned = re.sub(r"https?://\S+|doi:\S+|\S+@\S+", " ", p, flags=re.I)

        # Целиком захватываем дефисные слова (например socio-cultural), чтобы не резать их
        for tok in re.findall(r"\b[a-zA-Z]+(?:-[a-zA-Z]+)*\b", cleaned):
            if "-" in tok or len(tok) < 4:
                continue
            if tok.isupper() or tok[0].isupper():
                continue
            low = tok.lower()
            if low in _ACADEMIC_WHITELIST or low in seen:
                continue
            if is_valid_scientific_token(low, _SPELL_EN):
                continue
            seen.add(low)
            candidates.append(low)

    misspelled = _SPELL_EN.unknown(candidates)
    results = []
    for word in candidates:
        if word in misspelled:
            if _is_valid_british_variant(word) or _ID_AFFIX_RE.match(word):
                continue
            suggestion = _SPELL_EN.correction(word)
            label = f"{word} → {suggestion}" if suggestion and suggestion != word else word
            page_num = None
            if page_map:
                word_re = re.compile(rf"\b{re.escape(word)}\b", re.I)
                for pg, txt in page_map:
                    if word_re.search(txt):
                        page_num = pg
                        break
            # Короткий формат без длинных сниппетов
            results.append(f"{label} (p. {page_num})" if page_num is not None else label)
            if len(results) >= limit:
                break
    return results


def _has_param(fn, name: str) -> bool:
    try:
        return name in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


def _clean_heading(line: str) -> str:
    return (
        re.sub(r"^(?:\d+|[ivxlc]+|[a-h])[\.\)]\s*", "", line.strip(), flags=re.I)
        .lower()
        .strip(" :.-–—")
    )


def _find_section(paragraphs: list[str], sec_key: str, aliases: list[str]) -> int | None:
    aliases_low = {a.lower() for a in aliases}
    exact = aliases_low | INDONESIAN_HEADINGS.get(sec_key, set())
    cleaned = [_clean_heading(p) for p in paragraphs]

    for idx, line in enumerate(cleaned):
        if line in exact:
            return idx

    for idx, (raw, line) in enumerate(zip(paragraphs, cleaned)):
        if sec_key == "abstract":
            if any(re.match(rf"^{re.escape(a)}(?:\s*[:\-–—]|\s|$)", line) for a in exact):
                return idx
            if len(raw.split()) <= 15 and any(re.search(rf"\b{re.escape(a)}\b", line) for a in exact):
                return idx
            if has_abstract_section(raw):
                return idx
        else:
            word_count = len(raw.split())
            if word_count > 8:
                continue
            if any(line.startswith(a + ":") for a in exact):
                return idx
            if (
                word_count <= 6
                and not raw.rstrip().endswith(".")
                and any(line.startswith(a + " ") for a in aliases_low)
            ):
                return idx
    return None


def _has_vertical_table_borders(table) -> bool:
    tblPr = table._tbl.tblPr
    if tblPr is not None:
        borders = tblPr.find(qn("w:tblBorders"))
        if borders is not None:
            for side in ("w:left", "w:right", "w:start", "w:end", "w:insideV"):
                el = borders.find(qn(side))
                if el is not None and el.get(qn("w:val")) not in (None, "none", "nil"):
                    return True

    for row in table.rows:
        for cell in row.cells:
            tcPr = cell._tc.tcPr
            if tcPr is None:
                continue
            tc_borders = tcPr.find(qn("w:tcBorders"))
            if tc_borders is None:
                continue
            for side in ("w:left", "w:right", "w:start", "w:end"):
                el = tc_borders.find(qn(side))
                if el is not None and el.get(qn("w:val")) not in (None, "none", "nil"):
                    return True
    return False


def _resolve_style_prop(style, attr: str):
    cur = style
    for _ in range(6):
        if cur is None:
            return None
        val = getattr(cur.font, attr, None)
        if val is not None:
            return val
        cur = getattr(cur, "base_style", None)
    return None


def _extract_caption_numbers(paragraphs: list[str], kind: str) -> list[int]:
    if kind == "table":
        label_re = r"(?:Table|Tabel)"
        prose_verb_re = r"\b(?:shows?|presents?|summarizes?|lists?|illustrates?|depicts?|displays?|compares?|reports?|is|are|was|were)\b"
    else:
        label_re = r"(?:Figure|Fig\.|Gambar)"
        prose_verb_re = r"\b(?:shows?|presents?|illustrates?|depicts?|displays?|demonstrates?|compares?|is|are|was|were)\b"

    strict_pat = re.compile(rf"^{label_re}\s+(\d+)\s*[:.\-–—]", re.I)
    loose_pat = re.compile(rf"^{label_re}\s+(\d+)\b", re.I)
    verb_pat = re.compile(prose_verb_re, re.I)

    nums = []
    for p in paragraphs:
        s = p.strip()
        m = strict_pat.match(s)
        if m:
            nums.append(int(m.group(1)))
            continue
        m = loose_pat.match(s)
        if m and len(s.split()) <= 20 and not verb_pat.search(s):
            nums.append(int(m.group(1)))
    return sorted(set(nums))


def _extract_document_data(file_bytes: bytes, filename: str) -> dict:
    # Извлечение текста и геометрии страницы для PDF (pypdf + fallback на pypdfium2) и DOCX
    is_pdf = filename.lower().endswith(".pdf")

    if is_pdf:
        reader = PdfReader(io.BytesIO(file_bytes))
        if not reader.pages:
            raise ValueError("The uploaded PDF file contains zero pages.")

        page_map = []
        paragraphs = []
        for page_idx, page in enumerate(reader.pages, start=1):
            raw_text = page.extract_text() or ""
            for line in raw_text.splitlines():
                cleaned = line.strip()
                if cleaned:
                    paragraphs.append(cleaned)
                    page_map.append((page_idx, cleaned))

        if not paragraphs or sum(len(p.split()) for p in paragraphs) / len(paragraphs) < 3:
            pdf = pdfium.PdfDocument(file_bytes)
            paragraphs = []
            page_map = []
            for page_idx, page in enumerate(pdf, start=1):
                for raw_line in page.get_textpage().get_text_range().splitlines():
                    cleaned = raw_line.strip()
                    if not cleaned:
                        continue
                    if paragraphs and cleaned.startswith(","):
                        paragraphs[-1] += cleaned
                        page_map[-1] = (page_map[-1][0], paragraphs[-1])
                    else:
                        paragraphs.append(cleaned)
                        page_map.append((page_idx, cleaned))

        paragraphs = [p for p in paragraphs if not re.fullmatch(r"\d{1,3}", p)]
        page_map = [(pg, txt) for pg, txt in page_map if not re.fullmatch(r"\d{1,3}", txt)]

        first_page = reader.pages[0]
        width_mm = round(float(first_page.mediabox.width) * 0.352778)
        height_mm = round(float(first_page.mediabox.height) * 0.352778)
        doc_author_prop = (reader.metadata.author or "").strip() if reader.metadata else ""

        return {
            "is_pdf": True,
            "paragraphs": paragraphs,
            "page_map": page_map,
            "doc": None,
            "width_mm": width_mm,
            "height_mm": height_mm,
            "doc_author_prop": doc_author_prop,
            "page_count": len(reader.pages),
        }

    doc = Document(io.BytesIO(file_bytes))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    section = doc.sections[0]
    width_mm = round(section.page_width.mm) if section.page_width else 210
    height_mm = round(section.page_height.mm) if section.page_height else 297
    doc_author_prop = (doc.core_properties.author or "").strip()

    return {
        "is_pdf": False,
        "paragraphs": paragraphs,
        "page_map": [],
        "doc": doc,
        "width_mm": width_mm,
        "height_mm": height_mm,
        "doc_author_prop": doc_author_prop,
        "page_count": None,
    }


def _extract_email(text: str) -> str:
    for m in re.finditer(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", text):
        candidate = m.group(0).rstrip(".-")
        local, _, domain = candidate.partition("@")
        labels = [l for l in domain.split(".") if l]
        if len(labels) < 2:
            continue
        tld = re.sub(r"\d+$", "", labels[-1])
        if len(tld) < 2 or not tld.isalpha():
            continue
        labels[-1] = tld
        return f"{local}@{'.'.join(labels)}"
    return ""


def _clean_author_line(text: str) -> str:
    s = re.sub(r"[¹²³⁴⁵⁶⁷⁸⁹⁰*†‡§¶]+", "", text)
    s = re.sub(
        r"(?<=[A-Za-zÀ-öø-ÿ.'’])\s*\d{1,2}(?:\s*[,;\-–]\s*\d{1,2})*(?=\s*[,;&]|\s*$|\s+(?:and|dan)\b|\s+[A-Za-zÀ-ÖØ-Þ])",
        "",
        s,
        flags=re.I,
    )
    s = re.sub(r"\s*,\s*", ", ", s)
    s = re.sub(r"(?:,\s*){2,}", ", ", s)
    s = re.sub(r"\s{2,}", " ", s)
    return s.strip(" ,;") or text.strip()


def audit_docx(
    content: bytes,
    filename: str,
    preset_id: str,
    csl_file: str | None = None,
    custom_preset: dict | None = None,
) -> dict:
    base_preset = get_preset(preset_id)
    preset = {**base_preset, **custom_preset} if custom_preset else dict(base_preset)
    if csl_file:
        preset["csl_file"] = csl_file

    parsed = _extract_document_data(content, filename)
    is_pdf = parsed["is_pdf"]
    paragraphs = parsed["paragraphs"]
    doc = parsed["doc"]
    full_joined = "\n".join(paragraphs)

    issues = []

    if is_pdf:
        issues.append({
            "id": "pdf_mode_info",
            "category": "layout",
            "severity": "passed",
            "title": f"PDF text & geometry layer extracted ({parsed['page_count']} pages)",
            "detail": "Auditing page dimensions, double-blind metadata, IMRAD hierarchy, and citations.",
            "suggestion_en": "",
            "suggestion_id": "",
        })

    # Пропускаем шапку журнала (JURNAL UPI, Vol., ISSN и т.д.)
    skipped = 0
    while skipped < 8 and len(paragraphs) > 1 and _BOILERPLATE_LINE_RE.match(paragraphs[0].strip()):
        paragraphs.pop(0)
        skipped += 1

    # Склеиваем многострочный заголовок в PDF
    title_glues = 0
    while (
        is_pdf
        and title_glues < 4
        and len(paragraphs) > 1
        and not paragraphs[1].startswith(("ABSTRA", "KEYWO", "KATA", "INTRO", "PENDAH"))
        and not _HEADER_NON_TITLE_RE.search(paragraphs[1])
        and len(paragraphs[0].split()) + len(paragraphs[1].split()) <= 28
        and (
            is_title_continuation(paragraphs[1], paragraphs[0])
            or (
                paragraphs[0].isupper()
                and paragraphs[1].isupper()
                and not re.search(r"[\d@¹²³⁴⁵⁶⁷⁸⁹⁰]", paragraphs[1])
                and (paragraphs[0].rstrip().endswith(":") or "," not in paragraphs[1])
            )
            or paragraphs[0].rstrip().endswith(":")
        )
    ):
        next_is_affil = len(paragraphs) > 2 and bool(_HEADER_NON_TITLE_RE.search(paragraphs[2]))
        prev_last = re.sub(r"[^A-Z]", "", paragraphs[0].split()[-1].upper()) if paragraphs[0].split() else ""
        if (
            next_is_affil
            and not paragraphs[0].rstrip().endswith(":")
            and 1 <= len(paragraphs[1].split()) <= 4
            and prev_last not in _TITLE_CONNECTORS
        ):
            break
        paragraphs[0:2] = [f"{paragraphs[0]} {paragraphs[1]}"]
        title_glues += 1

    # Для PDF сначала используем extract_title, чтобы отсечь * Corresponding Author и Email:
    if is_pdf:
        title = extract_title("\n".join(paragraphs[:40])) or (paragraphs[0] if paragraphs else filename)
    else:
        title = paragraphs[0] if paragraphs else filename

    # Склеиваем многострочный список авторов
    byline_glues = 0
    while (
        byline_glues < 5
        and len(paragraphs) > 2
        and not _HEADER_NON_TITLE_RE.search(paragraphs[1])
        and not _HEADER_NON_TITLE_RE.search(paragraphs[2])
        and (paragraphs[1].rstrip().endswith(",") or re.match(r"^\d{0,2}\s*,", paragraphs[2]))
    ):
        rest = re.sub(r"^\d{1,2}(?=\s*,)", "", paragraphs[2]).strip()
        if not rest:
            paragraphs.pop(2)
            continue
        glue = "" if rest.startswith(",") else " "
        paragraphs[1:3] = [paragraphs[1].rstrip() + glue + rest]
        byline_glues += 1

    header_block = "\n".join(paragraphs[:14 if is_pdf else 10])

    # Проверка длины и регистра заголовка
    title_words = title.split()
    max_title_words = preset.get("title_max_words", 20)
    require_all_caps = preset.get("title_require_all_caps", False)

    if len(title_words) < 4:
        issues.append({
            "id": "meta_title_len",
            "category": "metadata",
            "severity": "warning",
            "title": f"Title word count ({len(title_words)} words) is too short (recommended 5–{max_title_words} words)",
            "detail": f"Academic titles should clearly describe the study scope within 5–{max_title_words} words.",
            "suggestion_en": f"Please expand the manuscript title to be descriptive while staying within {max_title_words} words.",
            "suggestion_id": f"Mohon perjelas judul artikel agar lebih deskriptif namun tetap di bawah {max_title_words} kata.",
        })
    elif len(title_words) > max_title_words:
        issues.append({
            "id": "meta_title_len",
            "category": "metadata",
            "severity": "warning",
            "title": f"Title word count ({len(title_words)} words) exceeds limit (max {max_title_words} words)",
            "detail": f"Journal guidelines specify a concise title of up to {max_title_words} words.",
            "suggestion_en": f"Please revise the manuscript title to be concise and within the maximum limit of {max_title_words} words.",
            "suggestion_id": f"Mohon ringkas judul artikel agar tidak melebihi batas maksimal {max_title_words} kata.",
        })

    if require_all_caps:
        alpha_chars = [c for c in title if c.isalpha()]
        if alpha_chars and not all(c.isupper() for c in alpha_chars):
            issues.append({
                "id": "meta_title_caps",
                "category": "metadata",
                "severity": "warning",
                "title": "Title is not formatted in ALL CAPS",
                "detail": f"{preset.get('name', 'This journal')} requires the manuscript title to be written in uppercase letters.",
                "suggestion_en": "Please format the manuscript title in ALL CAPS according to the journal template.",
                "suggestion_id": "Mohon ubah penulisan judul artikel menjadi HURUF KAPITAL SELURUHNYA sesuai template jurnal.",
            })
        elif alpha_chars:
            issues.append({
                "id": "meta_title_caps_ok",
                "category": "metadata",
                "severity": "passed",
                "title": "Title capitalization complies with ALL CAPS rule",
                "detail": "All alphabetical characters in the title are uppercase.",
                "suggestion_en": "",
                "suggestion_id": "",
            })

    # Проверка авторов и отсутствия академических степеней
    author_line = _clean_author_line(paragraphs[1]) if len(paragraphs) > 1 else "Unknown Author"
    author_candidate_lines = [
        line for line in paragraphs[1 : min(len(paragraphs), 7)]
        if not _HEADER_NON_TITLE_RE.search(line)
    ]
    author_scan_text = re.sub(
        r"\b(?:jl\.?|jalan)\s+dr\.?\b", "", "\n".join(author_candidate_lines), flags=re.I
    )
    degree_pattern = r"\b(Prof\.|Dr\.|Ir\.|M\.T\.|M\.Kom\.|S\.Kom\.|S\.T\.|Ph\.D\.|M\.Sc\.|M\.Pd\.)"
    found_degrees = re.findall(degree_pattern, author_scan_text)
    if found_degrees:
        issues.append({
            "id": "meta_author_degrees",
            "category": "metadata",
            "severity": "critical",
            "title": f"Academic degrees detected in author byline ({', '.join(sorted(set(found_degrees)))})",
            "detail": "Full author names must be listed without academic titles or degrees.",
            "suggestion_en": "Please remove all academic titles and degrees (e.g., Prof., Dr., M.T., S.Kom.) from the author names.",
            "suggestion_id": "Mohon hapus seluruh gelar akademik (seperti Prof., Dr., M.T., S.Kom.) pada penulisan nama penulis.",
        })
    else:
        issues.append({
            "id": "meta_author_ok",
            "category": "metadata",
            "severity": "passed",
            "title": "Author byline free of academic titles/degrees",
            "detail": f"Author line: {author_line[:85]}",
            "suggestion_en": "",
            "suggestion_id": "",
        })

    # Проверка аффилиации, email и ORCID
    author_email = _extract_email(header_block)
    has_affiliation = bool(
        re.search(
            r"\b(university|universitas|institut|institute|department|departemen|faculty|fakultas|college|sekolah tinggi)\b",
            header_block,
            re.I,
        )
    )
    orcid_matches = re.findall(
        r"\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b",
        "\n".join(paragraphs[:20]),
    )

    if not author_email or not has_affiliation:
        missing_parts = []
        if not has_affiliation:
            missing_parts.append("institutional affiliation")
        if not author_email:
            missing_parts.append("corresponding email")
        issues.append({
            "id": "meta_contact_missing",
            "category": "metadata",
            "severity": "critical",
            "title": f"Missing header metadata: {', '.join(missing_parts)}",
            "detail": "Author affiliation, correspondence address, active email, and ORCID iD are required.",
            "suggestion_en": "Please include complete institutional affiliation, corresponding email address, and ORCID iDs.",
            "suggestion_id": "Mohon lengkapi afiliasi institusi, alamat email korespondensi, serta ORCID iD penulis.",
        })
    else:
        issues.append({
            "id": "meta_contact_ok",
            "category": "metadata",
            "severity": "passed",
            "title": "Affiliation & corresponding email verified",
            "detail": f"Email: {author_email}" + (f" • ORCID: {orcid_matches[0]}" if orcid_matches else ""),
            "suggestion_en": "",
            "suggestion_id": "",
        })

    if preset.get("check_orcid_and_blind"):
        if not orcid_matches:
            issues.append({
                "id": "meta_orcid_missing",
                "category": "metadata",
                "severity": "warning",
                "title": "ORCID iD not detected in author metadata",
                "detail": "Journal guidelines require authors to list their ORCID iDs (0000-000X-XXXX-XXXX).",
                "suggestion_en": "Please provide valid ORCID iDs (format: 0000-0000-0000-0000) for the authors.",
                "suggestion_id": "Mohon cantumkan ORCID iD penulis (format: 0000-0000-0000-0000) sesuai pedoman jurnal.",
            })

        doc_author_prop = parsed["doc_author_prop"]
        if doc_author_prop and doc_author_prop.lower() not in ("", "user", "author", "admin"):
            issues.append({
                "id": "meta_blind_props",
                "category": "metadata",
                "severity": "warning",
                "title": f"File properties contain author identity ('{doc_author_prop}')",
                "detail": "For double-blind peer review, identifying document properties should be scrubbed before reviewer dispatch.",
                "suggestion_en": "Note: Ensure identifying file metadata is cleared for double-blind peer review compliance.",
                "suggestion_id": "Catatan: Pastikan metadata identitas pada properti file dibersihkan untuk proses double-blind review.",
            })

    # Извлечение аннотации и ключевых слов
    abstract_lines = []
    keywords_line = ""
    abs_started = False
    scan_limit = 60 if is_pdf else 25

    for p in paragraphs[:scan_limit]:
        low = p.lower().strip()
        if not abs_started:
            if re.match(r"^(abstract|abstrak)(?:\s*[:\-–—]|\s|$)", low):
                abs_started = True
                cleaned = re.sub(r"^(abstract|abstrak)\s*[:\-–—]?\s*", "", p, flags=re.I).strip()
                if cleaned and not _ABS_SKIP_RE.search(cleaned):
                    abstract_lines.append(cleaned)
                continue
            if len(p.split()) <= 15 and re.search(r"\b(abstract|abstrak)\b", low):
                abs_started = True
                after = re.split(r"\b(?:abstract|abstrak)\b\s*[:\-–—]?\s*", p, maxsplit=1, flags=re.I)[-1].strip()
                if after and not _ABS_SKIP_RE.search(after):
                    abstract_lines.append(after)
                continue
        if re.match(r"^(keywords?|kata kunci)\s*(?:[:\-–—]|$)", low):
            if not keywords_line:
                keywords_line = p
            if abs_started:
                break
            continue
        if abs_started:
            if re.match(r"^(?:(?:\d+|[ivxlc]+)[\.\)]\s*)?(introduction|pendahuluan)\b", low):
                break
            if _ABS_SKIP_RE.search(low) or (len(p.split()) <= 10 and _HEADER_NON_TITLE_RE.search(p)):
                continue
            abstract_lines.append(p)

    abstract_text = " ".join(abstract_lines).strip()
    if not abstract_text:
        abstract_text = extract_abstract("\n".join(paragraphs[:80]))

    abs_words = len(abstract_text.split())
    if abs_words == 0:
        issues.append({
            "id": "meta_abs_missing",
            "category": "metadata",
            "severity": "critical",
            "title": "Abstract section not detected",
            "detail": "Unable to extract the single-paragraph abstract at the beginning of the manuscript.",
            "suggestion_en": "Please ensure the Abstract section is clearly labeled and placed before the Introduction.",
            "suggestion_id": "Mohon pastikan bagian Abstrak diberi label yang jelas sebelum Pendahuluan.",
        })
    elif abs_words < preset["abstract_min"] or abs_words > preset["abstract_max"]:
        issues.append({
            "id": "meta_abs_len",
            "category": "metadata",
            "severity": "warning",
            "title": f"Abstract word count ({abs_words} words) outside limit ({preset['abstract_min']}–{preset['abstract_max']})",
            "detail": "The abstract must summarize purpose, method, and principal findings within the word limit.",
            "suggestion_en": f"Please adjust the Abstract length to strictly fall within {preset['abstract_min']}–{preset['abstract_max']} words.",
            "suggestion_id": f"Mohon sesuaikan panjang Abstrak agar berada di rentang {preset['abstract_min']}–{preset['abstract_max']} kata.",
        })
    else:
        issues.append({
            "id": "meta_abs_ok",
            "category": "metadata",
            "severity": "passed",
            "title": f"Abstract length compliant ({abs_words} words)",
            "detail": f"Within target range of {preset['abstract_min']}–{preset['abstract_max']} words.",
            "suggestion_en": "",
            "suggestion_id": "",
        })

    kw_min = preset.get("keywords_min", 3)
    kw_max = preset.get("keywords_max", 6)
    kw_list = []
    if keywords_line:
        kw_body = re.sub(r"^(keywords?|kata kunci)\s*[:\-–—]?\s*", "", keywords_line, flags=re.I)
        kw_list = [k.strip() for k in re.split(r"[;,]", kw_body) if k.strip()]
    if not kw_list:
        kw_list = extract_keywords("\n".join(paragraphs[:80]))
        if kw_list:
            keywords_line = "Keywords: " + ", ".join(kw_list)

    if not kw_list:
        issues.append({
            "id": "meta_kw_missing",
            "category": "metadata",
            "severity": "warning",
            "title": "Keywords line is missing",
            "detail": f"Please provide {kw_min}–{kw_max} indexing keywords below the Abstract.",
            "suggestion_en": f"Please add {kw_min}–{kw_max} relevant Keywords immediately below the Abstract.",
            "suggestion_id": f"Mohon tambahkan {kw_min}–{kw_max} Kata Kunci yang relevan tepat di bawah Abstrak.",
        })
    elif len(kw_list) < kw_min:
        issues.append({
            "id": "meta_kw_too_few",
            "category": "metadata",
            "severity": "warning",
            "title": f"Too few keywords ({len(kw_list)} provided vs. min {kw_min})",
            "detail": f"Journal guidelines require between {kw_min} and {kw_max} keywords.",
            "suggestion_en": f"Please add keywords so there are at least {kw_min} (up to {kw_max}).",
            "suggestion_id": f"Mohon lengkapi kata kunci agar berjumlah minimal {kw_min} (maksimal {kw_max}).",
        })
    elif len(kw_list) > kw_max:
        issues.append({
            "id": "meta_kw_too_many",
            "category": "metadata",
            "severity": "warning",
            "title": f"Too many keywords ({len(kw_list)} provided vs. max {kw_max})",
            "detail": f"Journal guidelines allow a maximum of {kw_max} keywords.",
            "suggestion_en": f"Please reduce the number of keywords to a maximum of {kw_max}.",
            "suggestion_id": f"Mohon kurangi jumlah kata kunci menjadi maksimal {kw_max} kata kunci.",
        })
    else:
        issues.append({
            "id": "meta_kw_ok",
            "category": "metadata",
            "severity": "passed",
            "title": f"Indexing Keywords verified ({len(kw_list)} keywords)",
            "detail": keywords_line[:90],
            "suggestion_en": "",
            "suggestion_id": "",
        })

    # Проверка структурированного абстракта (если включено в пресете)
    if preset.get("check_structured_abstract") and abs_words > 0:
        english = ""
        start = next(
            (i for i, p in enumerate(paragraphs[:60]) if re.match(r"^abstract\s*(?:[:\-–—]|$)", p.lower().strip())),
            None,
        )
        if start is not None:
            first_en = re.sub(r"^abstract\s*[:\-–—]?\s*", "", paragraphs[start], flags=re.I).strip()
            en_lines = [first_en] if first_en else []
            for p in paragraphs[start + 1 : start + 25]:
                low = p.lower().strip()
                if re.match(r"^(keywords?|kata kunci|abstrak)\s*(?:[:\-–—]|$)", low) or re.match(
                    r"^(?:(?:\d+|[ivxlc]+)[\.\)]\s*)?(introduction|pendahuluan)\b", low
                ):
                    break
                en_lines.append(p)
            english = " ".join(en_lines)

        abs_low = (english or abstract_text).lower()
        elements = {
            "objective/purpose": r"\b(aim|aims|objective|objectives|purpose|investigate|investigates|study|propose|proposes)\b",
            "methods": r"\b(method|methods|methodology|using|approach|experiment|experiments|survey|analyzed|dataset)\b",
            "results": r"\b(result|results|finding|findings|show|shows|showed|demonstrated|achieved|reduced|improved)\b",
            "impact/implication": r"\b(impact|implication|implications|significance|contribute|contributes|practical|useful|benefit)\b",
        }
        missing_elements = [label for label, pat in elements.items() if not re.search(pat, abs_low)]
        if missing_elements:
            issues.append({
                "id": "meta_abs_structured",
                "category": "metadata",
                "severity": "warning",
                "title": f"Structured Abstract missing key components: {', '.join(missing_elements)}",
                "detail": "Journal guidelines require a structured abstract covering objective, methods, results, and impact.",
                "suggestion_en": f"Please ensure the Abstract explicitly covers: {', '.join(missing_elements)}.",
                "suggestion_id": f"Mohon lengkapi komponen Abstrak terstruktur berikut: {', '.join(missing_elements)}.",
            })
        else:
            issues.append({
                "id": "meta_abs_structured_ok",
                "category": "metadata",
                "severity": "passed",
                "title": "Structured Abstract components verified (Objective, Method, Results, Impact)",
                "detail": "All core narrative elements required by the journal are present in the Abstract.",
                "suggestion_en": "",
                "suggestion_id": "",
            })

    # Проверка обязательных деклараций (Ethics, Funding и т.д.)
    if preset.get("check_declarations"):
        full_doc_low = full_joined.lower()
        decl_checks = {
            "Ethics Statement": r"\b(ethic|ethics|ethical approval|informed consent)\b",
            "Competing Interests": r"\b(competing interest|competing interests|conflict of interest|conflicts of interest)\b",
            "Funding": r"\b(funding|funded by|financial support|grant)\b",
            "Data Availability": r"\b(data availability|available upon request|repository|dataset available)\b",
        }
        missing_decls = [name for name, pat in decl_checks.items() if not re.search(pat, full_doc_low)]
        if missing_decls:
            issues.append({
                "id": "meta_declarations_missing",
                "category": "metadata",
                "severity": "warning",
                "title": f"Missing required declarations: {', '.join(missing_decls)}",
                "detail": "Journal requires explicit Ethics, Competing Interests, Funding, and Data Availability statements.",
                "suggestion_en": f"Please include the required editorial declarations before References: {', '.join(missing_decls)}.",
                "suggestion_id": f"Mohon tambahkan pernyataan wajib sebelum Daftar Pustaka: {', '.join(missing_decls)}.",
            })
        else:
            issues.append({
                "id": "meta_declarations_ok",
                "category": "metadata",
                "severity": "passed",
                "title": "All mandatory declarations verified (Ethics, Competing Interests, Funding, Data)",
                "detail": "Manuscript satisfies editorial compliance statements.",
                "suggestion_en": "",
                "suggestion_id": "",
            })

    # Проверка структуры IMRAD
    missing_sections = []
    verified_sections = []
    section_positions = {}
    ref_start_idx = len(paragraphs)

    for sec_key, aliases in preset["required_sections"]:
        idx = _find_section(paragraphs, sec_key, aliases)
        if idx is None and sec_key == "abstract" and (abs_words > 0 or has_abstract_section(full_joined)):
            idx = 0
        if idx is None:
            missing_sections.append(aliases[0].title())
            continue
        section_positions[sec_key] = idx
        verified_sections.append(aliases[0].title())
        if sec_key == "references":
            ref_start_idx = idx + 1

    found_count = len(section_positions)
    total_required = len(preset["required_sections"])
    if found_count < 3:
        found_names = ", ".join(k.title() for k in section_positions) or "none"
        raise ValueError(
            f"Rejected: this file does not look like a journal article. "
            f"Only {found_count} of {total_required} required sections were found "
            f"(found: {found_names}; missing: {', '.join(missing_sections)}). "
            "ReviewMate audits research manuscripts with headings such as Abstract, Introduction, "
            "Method, Results, Conclusion and References. Interview transcripts, reports and forms "
            "cannot be audited."
        )

    if missing_sections:
        issues.append({
            "id": "struct_imrad",
            "category": "structure",
            "severity": "critical",
            "title": f"Missing required IMRAD sections: {', '.join(missing_sections)}",
            "detail": "The manuscript does not contain all mandatory structural sections for this journal.",
            "suggestion_en": f"Please structure the manuscript to include all required sections: {', '.join(missing_sections)}.",
            "suggestion_id": f"Mohon lengkapi struktur artikel dengan bagian wajib berikut: {', '.join(missing_sections)}.",
        })
    else:
        issues.append({
            "id": "struct_imrad_ok",
            "category": "structure",
            "severity": "passed",
            "title": "All mandatory IMRAD sections present",
            "detail": f"Verified {', '.join(verified_sections)}.",
            "suggestion_en": "",
            "suggestion_id": "",
        })

    intro_aliases = {a.lower() for a in dict(preset["required_sections"]).get("introduction", [])}
    intro_idx = section_positions.get("introduction")
    if (
        intro_idx is not None
        and "pendahuluan" not in intro_aliases
        and _clean_heading(paragraphs[intro_idx]) in INDONESIAN_HEADINGS["introduction"]
    ):
        issues.append({
            "id": "struct_heading_language",
            "category": "structure",
            "severity": "warning",
            "title": "Section headings are in Indonesian",
            "detail": "The selected journal preset expects English section headings.",
            "suggestion_en": "Please translate the manuscript and its section headings into English for this journal.",
            "suggestion_id": "Mohon terjemahkan naskah beserta judul bagiannya ke dalam bahasa Inggris untuk jurnal ini.",
        })

    # Проверка пропорций разделов
    if preset.get("check_section_weights") and all(
        k in section_positions for k in ("introduction", "method", "results", "conclusion", "references")
    ):
        i_idx = section_positions["introduction"]
        m_idx = section_positions["method"]
        r_idx = section_positions["results"]
        c_idx = section_positions["conclusion"]
        ref_idx = section_positions["references"]

        if i_idx < m_idx < r_idx < c_idx < ref_idx:
            w_intro = sum(len(p.split()) for p in paragraphs[i_idx + 1 : m_idx])
            w_method = sum(len(p.split()) for p in paragraphs[m_idx + 1 : r_idx])
            w_results = sum(len(p.split()) for p in paragraphs[r_idx + 1 : c_idx])
            w_concl = sum(len(p.split()) for p in paragraphs[c_idx + 1 : ref_idx])
            total_body_words = w_intro + w_method + w_results + w_concl

            if total_body_words >= 300:
                pct_intro = round((w_intro / total_body_words) * 100)
                pct_method = round((w_method / total_body_words) * 100)
                pct_results = round((w_results / total_body_words) * 100)
                pct_concl = round((w_concl / total_body_words) * 100)

                weight_summary = f"Intro {pct_intro}% | Method {pct_method}% | Results & Disc. {pct_results}% | Concl. {pct_concl}%"
                if pct_results < 45 or pct_intro > 35:
                    issues.append({
                        "id": "struct_weights_warn",
                        "category": "structure",
                        "severity": "warning",
                        "title": f"Section weight imbalance ({weight_summary})",
                        "detail": "Target weights: Introduction ~20%, Method ~10%, Results & Discussion ~65%, Conclusion ~5%.",
                        "suggestion_en": f"Please rebalance section proportions toward journal guidelines (Intro ~20%, Method ~10%, Results & Discussion ~65%, Conclusion ~5%; currently {weight_summary}).",
                        "suggestion_id": f"Mohon sesuaikan proporsi panjang bagian artikel (Pendahuluan ~20%, Metode ~10%, Hasil & Pembahasan ~65%, Kesimpulan ~5%; saat ini {weight_summary}).",
                    })
                else:
                    issues.append({
                        "id": "struct_weights_ok",
                        "category": "structure",
                        "severity": "passed",
                        "title": f"Section proportions balanced ({weight_summary})",
                        "detail": "Aligns with target weights (~20% / ~10% / ~65% / ~5%).",
                        "suggestion_en": "",
                        "suggestion_id": "",
                    })

    # Проверка сквозной нумерации разделов
    top_nums = extract_main_heading_numbers("\n".join(paragraphs[:ref_start_idx]))
    if not top_nums:
        for p in paragraphs[:ref_start_idx]:
            if len(p.split()) <= 7 and len(p) <= 60 and not p.rstrip().endswith((".", ",")):
                m = re.match(r"^(\d+)\.\s+([A-Z][A-Za-z\s&\-]+)$", p)
                if m and _HEADING_KW_RE.search(m.group(2)):
                    top_nums.append(int(m.group(1)))

    if top_nums:
        if not is_heading_numbering_sequential(top_nums):
            issues.append({
                "id": "struct_numbering",
                "category": "structure",
                "severity": "warning",
                "title": f"Discontinuous section numbering detected: {top_nums}",
                "detail": "Primary section headings skip numbers or contain duplicate indices.",
                "suggestion_en": "Please verify and fix the sequential numbering of main section headings.",
                "suggestion_id": "Mohon periksa dan perbaiki urutan penomoran judul bagian utama artikel.",
            })
        else:
            issues.append({
                "id": "struct_numbering_ok",
                "category": "structure",
                "severity": "passed",
                "title": f"Section numbering is sequential (1–{len(top_nums)})",
                "detail": "No gaps or duplicates found in primary headings.",
                "suggestion_en": "",
                "suggestion_id": "",
            })

    # Проверка стилей шаблона, таблиц, рисунков и геометрии страницы
    if not is_pdf and preset.get("check_template_styles"):
        used_styles = {p.style.name for p in doc.paragraphs if p.style and p.text.strip()}
        req_styles = preset.get("required_styles", [])
        found_cp = [s for s in req_styles if s in used_styles]
        missing_cp = [s for s in req_styles if s not in used_styles]

        if not found_cp:
            issues.append({
                "id": "layout_template_styles",
                "category": "layout",
                "severity": "critical",
                "title": "Official Jurnal Pencerahan template styles (CP_*) not applied",
                "detail": f"Expected applied styles such as {', '.join(req_styles[:4])}. Manuscript paragraphs appear drafted without applying the official .docx template styles.",
                "suggestion_en": "Please prepare your manuscript using the official Jurnal Pencerahan .docx template and apply its built-in paragraph styles (CP_HEADING 1, CP_BODYTEXT, CP_ABSTRACT BODY, etc.).",
                "suggestion_id": "Mohon gunakan template resmi Jurnal Pencerahan (.docx) dan terapkan style bawaan template (CP_HEADING 1, CP_BODYTEXT, CP_ABSTRACT BODY, dll.).",
            })
        elif missing_cp:
            issues.append({
                "id": "layout_template_styles_partial",
                "category": "layout",
                "severity": "warning",
                "title": f"Some template styles not applied ({len(found_cp)}/{len(req_styles)} CP_* styles used)",
                "detail": f"Used: {', '.join(found_cp)} • Missing: {', '.join(missing_cp)}.",
                "suggestion_en": f"Please apply the remaining official template styles where appropriate: {', '.join(missing_cp)}.",
                "suggestion_id": f"Mohon terapkan style resmi template yang belum digunakan: {', '.join(missing_cp)}.",
            })
        else:
            issues.append({
                "id": "layout_template_styles_ok",
                "category": "layout",
                "severity": "passed",
                "title": f"Official template styles verified ({len(found_cp)}/{len(req_styles)} CP_* styles)",
                "detail": f"Applied styles: {', '.join(found_cp[:4])}.",
                "suggestion_en": "",
                "suggestion_id": "",
            })

    unique_table_nums = _extract_caption_numbers(paragraphs, "table")

    if not is_pdf:
        actual_tables_count = len(doc.tables)
        if actual_tables_count != len(unique_table_nums):
            issues.append({
                "id": "layout_tables_mismatch",
                "category": "layout",
                "severity": "critical",
                "title": f"Table caption mismatch: {actual_tables_count} tables found vs. {len(unique_table_nums)} captions",
                "detail": f"Detected caption indices: {unique_table_nums if unique_table_nums else 'none'}.",
                "suggestion_en": "Please ensure every table has a properly numbered caption (Table 1, Table 2, etc.) matching the actual tables in the document.",
                "suggestion_id": "Mohon pastikan setiap tabel memiliki judul/keterangan bernomor urut (Tabel 1, Tabel 2, dst.) sesuai jumlah tabel di dokumen.",
            })
        elif unique_table_nums and unique_table_nums != list(range(1, len(unique_table_nums) + 1)):
            issues.append({
                "id": "layout_tables_seq",
                "category": "layout",
                "severity": "warning",
                "title": f"Non-sequential table numbering: {unique_table_nums}",
                "detail": "Table captions must be numbered consecutively starting from Table 1.",
                "suggestion_en": "Please fix the sequential numbering of tables in the manuscript.",
                "suggestion_id": "Mohon perbaiki urutan penomoran tabel di dalam naskah.",
            })
        else:
            issues.append({
                "id": "layout_tables_ok",
                "category": "layout",
                "severity": "passed",
                "title": f"Tables and captions synchronized ({actual_tables_count} detected)",
                "detail": "All embedded tables have matching sequential captions.",
                "suggestion_en": "",
                "suggestion_id": "",
            })

        if preset.get("check_table_horizontal_borders") and actual_tables_count > 0:
            tables_with_vert = [idx + 1 for idx, t in enumerate(doc.tables) if _has_vertical_table_borders(t)]
            if tables_with_vert:
                issues.append({
                    "id": "layout_table_borders",
                    "category": "layout",
                    "severity": "warning",
                    "title": f"Vertical borders detected in Table(s) {tables_with_vert}",
                    "detail": "Journal guidelines permit horizontal top and bottom borders only (no vertical cell lines).",
                    "suggestion_en": f"Please format Table(s) {tables_with_vert} using horizontal top and bottom borders only, removing all vertical borders.",
                    "suggestion_id": f"Mohon format Tabel {tables_with_vert} agar hanya menggunakan garis horizontal atas dan bawah tanpa garis vertikal.",
                })
    else:
        if unique_table_nums and unique_table_nums != list(range(1, len(unique_table_nums) + 1)):
            issues.append({
                "id": "layout_tables_seq",
                "category": "layout",
                "severity": "warning",
                "title": f"Non-sequential table numbering in PDF: {unique_table_nums}",
                "detail": "Table captions must be numbered consecutively starting from Table 1.",
                "suggestion_en": "Please fix the sequential numbering of tables in the manuscript.",
                "suggestion_id": "Mohon perbaiki urutan penomoran tabel di dalam naskah.",
            })
        else:
            issues.append({
                "id": "layout_tables_ok",
                "category": "layout",
                "severity": "passed",
                "title": f"PDF table captions verified ({len(unique_table_nums)} detected)",
                "detail": "Sequential table caption indices confirmed.",
                "suggestion_en": "",
                "suggestion_id": "",
            })

    fig_captions = _extract_caption_numbers(paragraphs, "figure")
    if fig_captions and fig_captions != list(range(1, len(fig_captions) + 1)):
        issues.append({
            "id": "layout_figs_seq",
            "category": "layout",
            "severity": "warning",
            "title": f"Non-sequential figure numbering: {fig_captions}",
            "detail": "Figure captions contain skipped or out-of-order numbers.",
            "suggestion_en": "Please ensure all figures are numbered sequentially (Figure 1, Figure 2, etc.).",
            "suggestion_id": "Mohon pastikan seluruh gambar diberi nomor urut secara berurutan (Gambar 1, Gambar 2, dst.).",
        })
    else:
        issues.append({
            "id": "layout_figs_ok",
            "category": "layout",
            "severity": "passed",
            "title": f"Figure captions verified ({len(fig_captions)} detected)",
            "detail": "No numbering gaps detected across figure captions.",
            "suggestion_en": "",
            "suggestion_id": "",
        })

    if preset.get("check_citation_order"):
        body_only_text = "\n".join(paragraphs[:ref_start_idx])
        first_seen_tables = []
        for m in re.finditer(r"\b(?:Table|Tabel)\s+(\d+)", body_only_text, re.I):
            num = int(m.group(1))
            if num not in first_seen_tables:
                first_seen_tables.append(num)

        first_seen_figs = []
        for m in re.finditer(r"\b(?:Figure|Fig\.|Gambar)\s+(\d+)", body_only_text, re.I):
            num = int(m.group(1))
            if num not in first_seen_figs:
                first_seen_figs.append(num)

        out_of_order = []
        if first_seen_tables and first_seen_tables != sorted(first_seen_tables):
            out_of_order.append(f"Tables cited as {first_seen_tables}")
        if first_seen_figs and first_seen_figs != sorted(first_seen_figs):
            out_of_order.append(f"Figures cited as {first_seen_figs}")

        if out_of_order:
            issues.append({
                "id": "layout_cited_order",
                "category": "layout",
                "severity": "warning",
                "title": f"Tables/Figures not cited in sequential order ({'; '.join(out_of_order)})",
                "detail": "All figures and tables must be cited in strict numerical sequence upon first mention in the text.",
                "suggestion_en": "Please ensure all tables and figures are cited in strict numerical order (1, 2, 3...) within the main text.",
                "suggestion_id": "Mohon pastikan seluruh tabel dan gambar dirujuk secara berurutan (1, 2, 3...) di dalam teks.",
            })
        elif first_seen_tables or first_seen_figs:
            issues.append({
                "id": "layout_cited_order_ok",
                "category": "layout",
                "severity": "passed",
                "title": "All tables and figures cited in strict sequential order",
                "detail": f"Order verified — Tables: {first_seen_tables or 'none'}, Figures: {first_seen_figs or 'none'}.",
                "suggestion_en": "",
                "suggestion_id": "",
            })

    width_mm = parsed["width_mm"]
    height_mm = parsed["height_mm"]
    is_a4 = (205 <= width_mm <= 215) and (290 <= height_mm <= 302)

    if is_pdf:
        if not is_a4:
            issues.append({
                "id": "layout_page_a4",
                "category": "layout",
                "severity": "warning",
                "title": f"Non-A4 PDF page dimensions detected ({width_mm} × {height_mm} mm)",
                "detail": "Standard ISO A4 (210 × 297 mm) is required.",
                "suggestion_en": "Please export the manuscript using standard A4 page dimensions (210 x 297 mm).",
                "suggestion_id": "Mohon ekspor naskah dengan ukuran halaman standar A4 (210 x 297 mm).",
            })
        else:
            issues.append({
                "id": "layout_page_ok",
                "category": "layout",
                "severity": "passed",
                "title": f"A4 PDF page geometry verified ({width_mm} × {height_mm} mm)",
                "detail": "Document dimensions conform to ISO A4 standards.",
                "suggestion_en": "",
                "suggestion_id": "",
            })
    else:
        fonts_used = Counter()
        sizes_used = Counter()
        for p in doc.paragraphs[:80]:
            for run in p.runs:
                if not run.text.strip():
                    continue
                font_name = run.font.name or _resolve_style_prop(p.style, "name")
                font_size = run.font.size or _resolve_style_prop(p.style, "size")
                if font_name:
                    fonts_used[font_name] += len(run.text)
                if font_size:
                    sizes_used[round(font_size.pt, 1)] += len(run.text)

        dominant_font = fonts_used.most_common(1)[0][0] if fonts_used else "Default Template Style"
        dominant_size = sizes_used.most_common(1)[0][0] if sizes_used else None
        size_label = f" {dominant_size}pt" if dominant_size else ""

        req_font = preset.get("required_font")
        req_size = preset.get("required_font_size_pt")
        typo_mismatch = []
        if req_font and fonts_used and dominant_font != req_font:
            typo_mismatch.append(f"font is {dominant_font} (expected {req_font})")
        if req_size and dominant_size and dominant_size != req_size:
            typo_mismatch.append(f"size is {dominant_size} pt (expected {req_size} pt)")

        if not is_a4 or typo_mismatch:
            detail_parts = [f"Page: {width_mm} × {height_mm} mm"]
            if typo_mismatch:
                detail_parts.append("Typography: " + ", ".join(typo_mismatch))
            expected_font = req_font or "Times New Roman"
            expected_size = req_size or 11
            issues.append({
                "id": "layout_page_a4",
                "category": "layout",
                "severity": "warning",
                "title": "Page geometry or typography deviates from template",
                "detail": " • ".join(detail_parts) + ". Standard A4 (210 × 297 mm) required.",
                "suggestion_en": f"Please verify page size is A4 (210 x 297 mm) and main text uses {expected_font} {expected_size} pt single-spaced.",
                "suggestion_id": f"Mohon pastikan ukuran kertas A4 (210 x 297 mm) dan teks utama menggunakan {expected_font} {expected_size} pt spasi tunggal.",
            })
        else:
            issues.append({
                "id": "layout_page_ok",
                "category": "layout",
                "severity": "passed",
                "title": f"A4 page geometry & typography verified ({dominant_font}{size_label})",
                "detail": f"Dimensions: {width_mm} × {height_mm} mm.",
                "suggestion_en": "",
                "suggestion_id": "",
            })

    # Проверка research gap и соответствия тематике журнала
    gap_kwargs = {}
    if _has_param(check_research_gap, "abstract_text"):
        gap_kwargs["abstract_text"] = abstract_text
    if _has_param(check_research_gap, "preset"):
        gap_kwargs["preset"] = preset
    issues.extend(check_research_gap(paragraphs, section_positions, ref_start_idx, **gap_kwargs))

    if _has_param(check_scope, "abstract_text"):
        issues.extend(check_scope(paragraphs, preset, abstract_text=abstract_text))
    else:
        issues.extend(check_scope(paragraphs, preset))

    # Проверка цитирований и списка литературы
    body_part = paragraphs[:ref_start_idx]
    ref_part = paragraphs[ref_start_idx:] if ref_start_idx < len(paragraphs) else []

    if is_pdf and ref_part:
        # Убираем колонтитулы и номера страниц перед склейкой ссылок
        ref_part = [
            ln.strip()
            for ln in ref_part
            if ln.strip()
            and not re.fullmatch(r"\d{1,3}", ln.strip())
            and not HEADER_FOOTER_RE.match(ln.strip())
        ]
        new_ref_re = re.compile(
            r"^(?:\[\d+\]"
            r"|\d+\.\s+[A-ZÀ-ÖØ-Þ]"
            r"|Undang-Undang\s+(?:Republik|Nomor|No\.)"
            r"|(?:(?:van|von|der|den|de|del|di|la|le)\s+)*[A-ZÀ-ÖØ-Þ][a-zA-ZÀ-öø-ÿ'\-]+\s*,\s*[A-ZÀ-ÖØ-Þ]\."
            r"|[A-ZÀ-ÖØ-Þ][a-zA-ZÀ-öø-ÿ'\-]+(?:\s+[A-ZÀ-ÖØ-Þ][a-zA-ZÀ-öø-ÿ'\-]+){0,3}\.\s*\((?:19|20)\d{2}[a-z]?\))"
        )
        merged_refs = []
        for line in ref_part:
            prev_continues_authors = bool(merged_refs) and merged_refs[-1].rstrip().endswith((",", "&"))
            if (new_ref_re.match(line) and not prev_continues_authors) or not merged_refs:
                merged_refs.append(line)
            else:
                sep = "" if merged_refs[-1].endswith(("/", "-")) else " "
                merged_refs[-1] += sep + line
        ref_part = merged_refs

    citation_issues = check_citations(body_part, ref_part, preset)
    issues.extend(citation_issues)

    # Гигиена текста и консультативный спеллчекер
    suspect_tokens = _find_suspect_tokens(paragraphs[:ref_start_idx])
    if suspect_tokens:
        issues.append({
            "id": "text_suspect_tokens",
            "category": "metadata",
            "severity": "warning",
            "title": f"Suspect / malformed tokens detected: {', '.join(suspect_tokens)}",
            "detail": "Deterministic text hygiene check flagged repeated characters, placeholders, or glued words.",
            "suggestion_en": "Review and clean up placeholder text, typos, or glued tokens before peer review.",
            "suggestion_id": "Periksa dan bersihkan teks placeholder, salah ketik, atau kata yang menyatu sebelum peer review.",
        })

    spelling_issues = _check_spelling_en(
        paragraphs[:ref_start_idx],
        page_map=parsed.get("page_map"),
    )
    if spelling_issues:
        issues.append({
            "id": "text_spelling_en",
            "category": "metadata",
            "severity": "warning",
            "affects_score": False,
            "title": f"Possible spelling errors ({len(spelling_issues)} shown): {', '.join(spelling_issues)}",
            "detail": "Advisory English spellcheck (does not affect readiness score; proper nouns, acronyms, UK variants, and Indonesian paragraphs skipped).",
            "suggestion_en": f"Please review possible typos: {', '.join(spelling_issues)}.",
            "suggestion_id": f"Mohon periksa kemungkinan salah ketik: {', '.join(spelling_issues)}.",
        })

    # Подсчёт итоговых баллов по категориям и предварительного решения
    core_categories = ["metadata", "structure", "layout", "citations", "research_gap"]
    present = {i["category"] for i in issues}
    categories = core_categories + (["scope"] if "scope" in present else [])
    category_scores = {}

    for cat in categories:
        cat_items = [i for i in issues if i["category"] == cat]
        if not cat_items:
            category_scores[cat] = 100
            continue
        score = 100
        for item in cat_items:
            if not item.get("affects_score", True):
                continue
            if item["severity"] == "critical":
                score -= 26
            elif item["severity"] == "warning":
                score -= 11
        category_scores[cat] = max(15, min(100, score))

    readiness_score = round(sum(category_scores.values()) / len(categories))

    if readiness_score >= 88:
        suggested_decision = "Accept"
    elif readiness_score >= 65:
        suggested_decision = "Minor Revision"
    else:
        suggested_decision = "Major Revision"

    if len(missing_sections) >= 2:
        suggested_decision = "Major Revision"

    return {
        "title": title[:300],
        "author_name": author_line[:200],
        "author_email": author_email,
        "preset_id": preset_id,
        "readiness_score": readiness_score,
        "category_scores": category_scores,
        "issues": issues,
        "decision": suggested_decision,
    }