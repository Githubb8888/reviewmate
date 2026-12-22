import re
import unicodedata

HEADER_FOOTER_RE = re.compile(
    r"^(?:DOI\s*:|p-\s*ISSN|e-\s*ISSN|\d+\s*\||[A-Z][a-z]+\s+et\s+al\.,|Indonesian\s+Journal\s+of\s+|Copyright\s*©?\s*\d{4}|©\s*\d{4}|JURNAL\s+UPI|Vol\.\s*\d+|Available\s+online\s+at\s*:|https?://|\d{1,4}$)",
    re.IGNORECASE,
)

TITLE_NOISE_RE = re.compile(
    r"(?:corresponding\s+author|email\s*:|@|https?://|doi\.org|jurnal\s+upi|journal\s+homepage|vol\.\s*\d+|no\.\s*\d+|issn|pp\.\s*\d+|available\s+online|first\s+received|final\s+proof|how\s+to\s+cite|submitted|accepted|published|revised|copyright|©|jl\b|ijost|indonesian\s+journal\s+of)",
    re.IGNORECASE,
)

TITLE_CONTINUATION_RE = re.compile(
    r"^(?:for|of|in|on|and|or|to|with|by|from|as|at|the|a|an|into|over|under|between|towards|toward|using|via|implications|an|a)\b",
    re.IGNORECASE,
)

MAIN_HEADING_RE = re.compile(
    r"^(?:(\d+)[\.\)]\s*)(INTRODUCTION|METHODS?|METHODOLOGY|RESULTS?(?:\s+AND\s+DISCUSSION)?|DISCUSSION|CONCLUSION(?:S)?|AUTHORS['’]?\s*NOTE|ACKNOWLEDG(?:E)?MENTS?|REFERENCES|PENDAHULUAN|METODE|HASIL(?:\s+DAN\s+PEMBAHASAN)?|SIMPULAN|KESIMPULAN|DAFTAR\s+PUSTAKA)\b",
    re.IGNORECASE,
)

ABSTRACT_HEADING_RE = re.compile(
    r"(?:^|\n)\s*A\s*B\s*S\s*T\s*R\s*A\s*C\s*T\b|\bA\s*B\s*S\s*T\s*R\s*A\s*K\b",
    re.IGNORECASE,
)

AFFIL_KEYWORD_RE = re.compile(
    r"\b(university|universitas|institute|institut|department|departemen|faculty|fakultas|school|college|company|industries|study\s+program|baghdad|najaf|iraq|bandung|indonesia|kazakhstan|bahrain|india)\b",
    re.IGNORECASE,
)

SCIENTIFIC_PREFIXES = (
    "bio", "micro", "nano", "macro", "thermo", "hydro", "pyro", "photo",
    "electro", "chemo", "co", "re", "pre", "post", "multi", "semi", "non",
    "sub", "super", "hyper", "ultra", "anti", "de", "un", "mis", "dis",
)

SCIENTIFIC_TERMS = {
    "biochar", "biochars", "bioenergy", "biomass", "biooil", "biofuel",
    "biofuels", "feedstock", "feedstocks", "gasification", "torrefaction",
    "torrefied", "solvolysis", "susceptor", "susceptors", "syngas",
    "pyrolysis", "pyrolytic", "co-pyrolysis", "nanostructure",
    "nanostructures", "microplastic", "microplastics", "reutilization",
    "degradation", "biodegradation", "valorization", "composting",
    "sequestration", "adsorbent", "adsorbents", "desorption", "calcination",
    "lignin", "hemicellulose", "lignocellulosic", "polyolefin", "polyolefins",
    "polystyrene", "polypropylene", "polyethylene", "polyethene", "mwp",
    "awb", "abw", "map", "msw", "tsd", "abaqus", "solidworks",
    "bibliometric", "polylactic", "amotivation", "icall", "decontextualise",
}

def collapse_spaced_heading(line: str) -> str:
    s = line.strip()
    if re.fullmatch(r"(?:[A-Za-z]\s+){4,}[A-Za-z]", s):
        return re.sub(r"\s+", "", s)
    return s

def normalize_pdf_lines(text: str) -> list[str]:
    out = []
    for raw in text.splitlines():
        line = collapse_spaced_heading(raw)
        if not line:
            continue
        if HEADER_FOOTER_RE.match(line):
            continue
        out.append(line)
    return out

def is_title_continuation(line: str, prev_title: str) -> bool:
    s = line.strip()
    if not s or len(s.split()) > 12:
        return False
    if TITLE_NOISE_RE.search(s) or re.search(r"\babstract\b|\bkeyword", s, re.I):
        return False
    if re.search(r"[¹²³⁴⁵⁶⁷⁸⁹\*]", s):
        return False
    if s.isupper() and prev_title.isupper():
        return True
    if TITLE_CONTINUATION_RE.match(s):
        return True
    if prev_title.rstrip().endswith((":", "-", "and", "of", "with", "for")):
        return True
    if ":" in s and "," not in prev_title and len(prev_title.split()) <= 10:
        return True
    if re.search(r"\b(and|with|in|of|for)\s*$", s, re.I):
        return True
    return False

def is_affiliation_or_meta_line(line: str) -> bool:
    s = line.strip()
    if not s:
        return True
    if re.match(r"^(?:[\d'’‘\*†]+\s*)?[A-Z]", s) and AFFIL_KEYWORD_RE.search(s) and len(s.split()) <= 16:
        return True
    if re.match(r"^\*?\s*(?:correspondence|corresponding\s+author)\s*:?", s, re.I):
        return True
    if re.match(r"^(?:email\s*:|article\s+info|article\s+history|submitted|received|revised|accepted|first\s+available|available\s+online|publication\s+date|how\s+to\s+cite)\b", s, re.I):
        return True
    if "@" in s and len(s.split()) <= 8:
        return True
    return False

def extract_title(text: str) -> str:
    lines = [collapse_spaced_heading(l) for l in text.splitlines() if l.strip()]
    start_idx = -1
    for i, line in enumerate(lines[:35]):
        s = line.strip()
        if len(s) < 10 or len(s.split()) < 3:
            continue
        if TITLE_NOISE_RE.search(s) or is_affiliation_or_meta_line(s):
            continue
        if re.match(r"^(?:abstract|abstrak|introduction|pendahuluan)\b", s, re.I):
            break
        if s.startswith("*") or re.fullmatch(r"[A-Z\s]{2,10}", s):
            continue
        start_idx = i
        break
    if start_idx == -1:
        return ""
    title_parts = [lines[start_idx].strip()]
    for nxt in lines[start_idx + 1:start_idx + 5]:
        if is_title_continuation(nxt, " ".join(title_parts)):
            title_parts.append(nxt.strip())
        else:
            break
    return re.sub(r"\s+", " ", " ".join(title_parts)).strip()

def extract_abstract(text: str) -> str:
    cleaned_lines = [collapse_spaced_heading(l) for l in text.splitlines()]
    joined = "\n".join(cleaned_lines)
    m = ABSTRACT_HEADING_RE.search(joined)
    if not m:
        return ""
    tail = joined[m.end():]
    tail = re.sub(r"^\s*(?:ARTICLE\s+INFO|[:：\-])+", "", tail, flags=re.IGNORECASE)
    body_lines = []
    started = False
    for raw in tail.splitlines():
        line = raw.strip()
        if not line:
            continue
        if HEADER_FOOTER_RE.match(line):
            continue
        if re.match(r"^(?:keywords?|kata\s+kunci)\s*[:：\-]?", line, re.I):
            break
        if re.match(r"^(?:1[\.\)]\s*)?(?:introduction|pendahuluan)\b", line, re.I):
            break
        if not started and is_affiliation_or_meta_line(line):
            continue
        if started and is_affiliation_or_meta_line(line) and len(line.split()) <= 10:
            break
        started = True
        body_lines.append(line)
    return re.sub(r"\s+", " ", " ".join(body_lines)).strip()

def has_abstract_section(text: str) -> bool:
    if ABSTRACT_HEADING_RE.search(text):
        return True
    for line in text.splitlines():
        collapsed = collapse_spaced_heading(line)
        if re.match(r"^(?:abstract|abstrak)\b", collapsed, re.I):
            return True
    return False

def extract_keywords(text: str) -> list[str]:
    m = re.search(
        r"(?:^|\n)\s*(?:keywords?|kata\s+kunci)\s*[:：\-]?\s*(.+?)(?=\n\s*(?:©|article\s+info|first\s+received|1[\.\)]\s*introduction|introduction|pendahuluan|\Z))",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if not m:
        return []
    raw = re.sub(r"\s+", " ", m.group(1)).strip().rstrip(".")
    parts = [p.strip(" ,;.") for p in re.split(r"[,;•\n]+", raw)]
    return [p for p in parts if len(p) >= 2]

def extract_main_heading_numbers(text: str) -> list[int]:
    numbers = []
    for line in normalize_pdf_lines(text):
        m = MAIN_HEADING_RE.match(line)
        if m:
            num = int(m.group(1))
            if not numbers or numbers[-1] != num:
                numbers.append(num)
    return numbers

def is_heading_numbering_sequential(numbers: list[int]) -> bool:
    if len(numbers) < 2:
        return True
    return numbers == list(range(numbers[0], numbers[0] + len(numbers)))

def normalize_surname(entry: str) -> str:
    head = entry.split(",")[0].strip()
    head = re.sub(r"^\d+[\.\)]\s*", "", head)
    head = unicodedata.normalize("NFKD", head).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z]", "", head.lower())

def split_reference_entries(ref_block: str) -> list[str]:
    lines = normalize_pdf_lines(ref_block)
    entries = []
    current = []
    start_re = re.compile(
        r"^[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'\- ]{1,35},\s+[A-Z]\.(?:\s*[A-Z]\.)?.*\(\d{4}[a-z]?\)"
    )
    alt_start_re = re.compile(
        r"^[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'\- ]{1,35},\s+[A-Z]\."
    )
    for line in lines:
        if re.match(r"^(?:https?://|doi\.org/|10\.\d{4,9}/|\d{1,4}$)", line, re.I):
            if current:
                current.append(line)
            continue
        if (start_re.match(line) or (alt_start_re.match(line) and re.search(r"\(\d{4}[a-z]?\)", line))) and current:
            entries.append(" ".join(current))
            current = [line]
        elif alt_start_re.match(line) and current and current[-1].rstrip().endswith((".", "/", ")")):
            entries.append(" ".join(current))
            current = [line]
        else:
            current.append(line)
    if current:
        entries.append(" ".join(current))
    return [e for e in entries if re.search(r"\(\d{4}[a-z]?\)", e)]

def is_references_alphabetical(entries: list[str], tolerance: int = 2) -> bool:
    keys = []
    for e in entries:
        line = e.strip()
        if not line or HEADER_FOOTER_RE.match(line):
            continue
        if not re.search(r"\(\d{4}[a-z]?\)", line):
            continue
        k = normalize_surname(line)
        if len(k) >= 2:
            keys.append(k)
    if len(keys) < 3:
        return True
    inversions = sum(1 for a, b in zip(keys, keys[1:]) if a > b)
    return inversions <= tolerance

def count_dois_in_references(entries: list[str]) -> tuple[int, int]:
    total = 0
    with_doi = 0
    for e in entries:
        line = e.strip()
        if not line or HEADER_FOOTER_RE.match(line):
            continue
        total += 1
        if re.search(r"(?:10\.\d{4,9}/[^\s]+|doi\.org/)", line, re.I):
            with_doi += 1
    return with_doi, total

def is_valid_scientific_token(word: str, spell) -> bool:
    w = word.lower()
    if w in SCIENTIFIC_TERMS or w in spell:
        return True
    if w.endswith("s") and w[:-1] in spell:
        return True
    if w.endswith("es") and w[:-2] in spell:
        return True
    if w.endswith("ed") and (w[:-2] in spell or w[:-1] in spell):
        return True
    if w.endswith("ing") and (w[:-3] in spell or (w[:-3] + "e") in spell):
        return True
    for p in SCIENTIFIC_PREFIXES:
        if w.startswith(p) and len(w) - len(p) >= 4:
            stem = w[len(p):]
            if stem in spell or stem in SCIENTIFIC_TERMS:
                return True
            if stem.endswith("s") and stem[:-1] in spell:
                return True
    return False