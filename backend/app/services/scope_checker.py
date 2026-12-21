import re

# ---------------------------------------------------------------------------
# 1. RESEARCH GAP
# ---------------------------------------------------------------------------
GAP_TYPES = {
    "empirical": [
        r"inconsisten", r"contradict", r"mixed (?:results|findings|evidence)",
        r"conflicting", r"berbeda[- ]beda", r"tidak konsisten", r"hasil (?:yang )?berbeda",
        r"temuan (?:yang )?(?:beragam|berbeda|bertentangan)",
    ],
    "theoretical": [
        r"theoretical gap", r"lack of (?:a )?theor", r"theor\w+ (?:remain|is|are) (?:unclear|limited|underdeveloped)",
        r"belum (?:ada|banyak) teori", r"kesenjangan teori", r"teori (?:belum|masih) (?:menjelaskan|terbatas)",
    ],
    "methodological": [
        r"methodological", r"limitations? of (?:previous|prior|earlier|existing) (?:studies|research|methods)",
        r"previous (?:studies|research) (?:relied|used|only)", r"keterbatasan metode", r"metode (?:sebelumnya|terdahulu)",
    ],
    "contextual": [
        r"in the (?:context|setting) of", r"contextual gap", r"in indonesia", r"in (?:the )?indonesian context",
        r"konteks (?:ini|tertentu)?\s*(?:belum|masih)", r"belum (?:banyak )?(?:diteliti|dikaji) (?:di|pada) konteks",
    ],
    "population": [
        r"population gap", r"(?:little|limited|few) (?:attention|studies|research) (?:has been )?(?:on|focus\w* on|about) (?:\w+ ){0,3}(?:students|teachers|patients|elderly|children|workers|employees|parents)",
        r"belum (?:banyak )?(?:meneliti|mengkaji) (?:\w+ ){0,3}(?:siswa|mahasiswa|guru|pasien|lansia|anak|pekerja|karyawan|orang tua)",
    ],
    "variable": [
        r"variable gap", r"(?:rarely|seldom|not) (?:been )?(?:examined|investigated|included|considered|explored)",
        r"belum (?:banyak )?(?:memasukkan|mempertimbangkan|menguji|mengkaji) variabel",
    ],
}

GAP_GENERIC = [
    r"research gap", r"knowledge gap", r"gap (?:in|between|exists)", r"\bgaps?\b.{0,40}(?:literature|research|studies)",
    r"remains? (?:unclear|unknown|underexplored|under-explored|understudied|limited|scarce)",
    r"(?:few|limited|scarce|little|no) (?:studies|research|attention|evidence|empirical)",
    r"(?:has|have) (?:not|yet to) (?:been )?(?:sufficiently |adequately |fully |widely )?(?:examined|investigated|explored|studied|addressed)",
    r"under-?explored", r"understudied", r"novelty", r"this study fills",
    r"celah penelitian", r"kesenjangan penelitian", r"kebaruan",
    r"belum (?:banyak |cukup |pernah )?(?:diteliti|dikaji|dibahas|dieksplorasi|diungkap)",
    r"(?:masih )?(?:sedikit|terbatas|jarang|minim) (?:penelitian|studi|kajian)",
    r"penelitian (?:terdahulu|sebelumnya) (?:belum|masih|hanya)",
]

OBJECTIVE_PATTERNS = [
    r"(?:this|the present|the current) (?:study|research|paper|article|work) (?:aims?|seeks?|intends?|attempts?|purposes?|investigates?|examines?|explores?|analy[sz]es?)",
    r"the (?:aim|purpose|objective|goal) of this",
    r"penelitian ini (?:bertujuan|berupaya|bermaksud|menganalisis|mengkaji|meneliti|mengeksplorasi)",
    r"tujuan (?:dari )?(?:penelitian|studi|artikel) ini",
]


def _intro_slice(paragraphs, section_positions, ref_start_idx):
    start = section_positions.get("introduction")
    if start is None:
        end = min(len(paragraphs), max(30, ref_start_idx // 3))
        return paragraphs[:end]
    later = [pos for key, pos in section_positions.items() if pos > start]
    end = min(later) if later else min(len(paragraphs), start + 60)
    return paragraphs[start + 1:end] or paragraphs[start + 1:start + 60]


def check_research_gap(paragraphs, section_positions, ref_start_idx) -> list:
    intro_text = "\n".join(_intro_slice(paragraphs, section_positions, ref_start_idx)).lower()
    abstract_idx = section_positions.get("abstract")
    abstract_text = ""
    if abstract_idx is not None:
        abstract_text = "\n".join(paragraphs[abstract_idx + 1:abstract_idx + 6]).lower()
    scan = intro_text + "\n" + abstract_text

    found_types = [
        name for name, pats in GAP_TYPES.items()
        if any(re.search(p, scan) for p in pats)
    ]
    generic_hit = any(re.search(p, scan) for p in GAP_GENERIC)
    has_gap = generic_hit or bool(found_types)
    has_objective = any(re.search(p, scan) for p in OBJECTIVE_PATTERNS)

    issues = []
    if has_gap:
        issues.append({
            "id": "gap_ok",
            "category": "research_gap",
            "severity": "passed",
            "title": "Research gap / novelty statement detected in Introduction"
                     + (f" ({', '.join(found_types)})" if found_types else ""),
            "detail": "The introduction signals what prior studies have not covered.",
            "suggestion_en": "",
            "suggestion_id": "",
        })
    else:
        issues.append({
            "id": "gap_missing",
            "category": "research_gap",
            "severity": "critical",
            "title": "No explicit research gap or novelty statement found in Introduction",
            "detail": "The Introduction should move from phenomenon → problem → research gap → objective. "
                      "No wording about inconsistent findings, limited prior studies, or unexplored context/population/variable was detected.",
            "suggestion_en": "Please state the research gap explicitly in the Introduction (empirical, theoretical, methodological, contextual, population, or variable gap) and explain how this study fills it.",
            "suggestion_id": "Mohon nyatakan research gap secara eksplisit pada Pendahuluan (empiris, teoretis, metodologis, kontekstual, populasi, atau variabel) dan jelaskan bagaimana penelitian ini mengisinya.",
        })

    if has_objective:
        issues.append({
            "id": "gap_objective_ok",
            "category": "research_gap",
            "severity": "passed",
            "title": "Research objective statement detected",
            "detail": "A sentence stating the aim of the study was found.",
            "suggestion_en": "",
            "suggestion_id": "",
        })
    else:
        issues.append({
            "id": "gap_objective_missing",
            "category": "research_gap",
            "severity": "warning",
            "title": "Research objective not clearly stated",
            "detail": "No sentence such as 'This study aims to...' / 'Penelitian ini bertujuan...' was found in the Introduction or Abstract.",
            "suggestion_en": "Please end the Introduction with a clear statement of the research objective(s) that follows from the gap.",
            "suggestion_id": "Mohon akhiri Pendahuluan dengan pernyataan tujuan penelitian yang jelas dan sesuai dengan research gap.",
        })
    return issues


# ---------------------------------------------------------------------------
# 2. JOURNAL SCOPE (topic relevance)
#    Terms are PREFIX-matched at word start: "educat" matches education/educational.
#    Avoid very short/ambiguous terms.
# ---------------------------------------------------------------------------
DOMAIN_LEXICON = {
    "medicine_health": [
        "patient", "clinical", "disease", "therapy", "therapeutic", "diagnos", "surgery", "surgical", "medicine", "medical",
        "nursing", "nurse", "hospital", "symptom", "treatment", "pharmac", "drug", "dosage", "cancer", "diabet", "hypertens",
        "infection", "vaccin", "epidemiolog", "mortality", "morbidity", "public health", "health care", "healthcare", "physician",
        "pasien", "penyakit", "terapi", "keperawatan", "perawat", "rumah sakit", "kesehatan", "obat", "gejala", "diagnosis",
    ],
    "space_astronomy": [
        "astronom", "astrophys", "galax", "planet", "exoplanet", "telescope", "cosmic", "cosmolog", "black hole", "outer space",
        "spacecraft", "space exploration", "space mission", "rocket", "satellite", "orbit", "solar system", "nebula", "supernova",
        "asteroid", "meteor", "mars", "lunar", "astronaut", "luar angkasa", "antariksa", "galaksi", "roket", "satelit", "bintang",
    ],
    "education": [
        "educat", "teaching", "teacher", "student", "pedagog", "curriculum", "classroom", "learning outcome", "school",
        "lecturer", "instruction", "pendidikan", "pembelajaran", "guru", "siswa", "mahasiswa", "kurikulum", "sekolah", "dosen",
    ],
    "language_linguistics": [
        "linguistic", "language", "discourse", "translation", "grammar", "syntax", "semantic", "pragmatic", "phonolog",
        "vocabulary", "bilingual", "multilingual", "literacy", "efl", "esl", "reading comprehension", "writing skill",
        "bahasa", "linguistik", "wacana", "penerjemahan", "tata bahasa", "kosakata",
    ],
    "computer_science": [
        "algorithm", "software", "machine learning", "deep learning", "neural network", "artificial intelligence", "dataset",
        "database", "programming", "cybersecurity", "information system", "web application", "cloud computing", "blockchain",
        "data mining", "classification", "algoritma", "perangkat lunak", "kecerdasan buatan", "sistem informasi", "basis data", "jaringan syaraf",
    ],
    "engineering_physics": [
        "circuit", "voltage", "sensor", "microcontroller", "robot", "mechatronic", "telecommunication", "antenna", "wireless",
        "signal processing", "electrical", "mechanical", "thermodynamic", "semiconductor", "material", "fabrication", "turbine",
        "rangkaian", "tegangan", "mikrokontroler", "telekomunikasi", "mekanik", "listrik",
    ],
    "economics_business": [
        "business", "market", "firm", "profit", "revenue", "investment", "financial", "marketing", "consumer", "entrepreneur",
        "supply chain", "management", "economic", "bisnis", "pasar", "keuangan", "pemasaran", "konsumen", "kewirausahaan", "ekonomi", "manajemen",
    ],
    "law_politics": [
        "legal", "statute", "court", "legislation", "constitution", "regulation", "political", "election", "government policy",
        "hukum", "undang-undang", "pengadilan", "peraturan", "politik", "pemilu", "kebijakan pemerintah",
    ],
    "agriculture_environment": [
        "agricultur", "crop", "soil", "irrigation", "fertili", "climate change", "biodiversity", "ecosystem", "forest",
        "pertanian", "tanaman", "tanah", "irigasi", "pupuk", "perubahan iklim", "hutan", "lingkungan",
    ],
    "psychology_social": [
        "psycholog", "behavio", "cognitive", "emotion", "mental health", "personality", "motivation", "social", "community",
        "psikologi", "perilaku", "kognitif", "emosi", "kepribadian", "motivasi", "masyarakat",
    ],
    "accounting_finance": [
        "accounting", "audit", "financial report", "financial statement", "bookkeeping", "tax", "banking", "investment",
        "capital market", "stock", "fintech", "cash flow", "ifrs",
        "akuntansi", "laporan keuangan", "perpajakan", "perbankan", "investasi", "pasar modal", "saham",
    ],
    "natural_sciences_math": [
        "mathematic", "algebra", "geometry", "calculus", "statistic", "physics", "chemistry", "chemical", "biology",
        "biolog", "ecology", "genetic", "molecul", "geolog", "earth science",
        "matematika", "fisika", "kimia", "biologi", "ekologi", "geologi",
    ],
    "civil_architecture": [
        "civil engineering", "architect", "structural", "construction", "concrete", "geotechnic", "bridge design",
        "arsitektur", "sipil", "beton", "konstruksi", "bangunan",
    ],
}


def _count_terms(text: str, terms) -> int:
    total = 0
    for term in terms:
        total += len(re.findall(r"\b" + re.escape(term.lower()), text))
    return total


def _distinct_terms(text: str, terms) -> int:
    """How many DIFFERENT terms occur at least once (repeating one word does not help)."""
    return sum(1 for term in set(t.lower() for t in terms) if re.search(r"\b" + re.escape(term), text))


def _manuscript_sample(paragraphs) -> str:
    """Title x3 + first ~35 paragraphs (abstract, keywords, introduction)."""
    title = paragraphs[0] if paragraphs else ""
    head = "\n".join(paragraphs[1:36])
    return ((title + "\n") * 3 + head).lower()


def check_scope(paragraphs, preset) -> list:
    scope_domains = preset.get("scope_domains")
    extra_terms = preset.get("scope_keywords", [])
    if not scope_domains and not extra_terms:
        return []  # journal has no scope rules -> skip silently
    if "any" in (scope_domains or []):
        return []  # multidisciplinary journal

    sample = _manuscript_sample(paragraphs)

    domain_hits = {name: _count_terms(sample, terms) for name, terms in DOMAIN_LEXICON.items()}
    journal_hits = sum(domain_hits.get(d, 0) for d in (scope_domains or []))
    journal_hits += _count_terms(sample, extra_terms)

    other = {k: v for k, v in domain_hits.items() if k not in (scope_domains or [])}
    best_other_name, best_other_hits = max(other.items(), key=lambda kv: kv[1], default=("", 0))

    journal_label = preset.get("name", "this journal")
    severity = None
    if best_other_hits >= 6 and journal_hits <= max(1, best_other_hits * 0.15):
        severity = "critical"
    elif best_other_hits >= 6 and journal_hits < best_other_hits * 0.4:
        severity = "warning"
    elif journal_hits == 0 and best_other_hits < 6:
        severity = "warning"  # too little text to confirm the topic

    if severity:
        pretty = best_other_name.replace("_", " ")
        if best_other_hits >= 6:
            title = f"Possible out-of-scope manuscript: content looks like '{pretty}' ({best_other_hits} terms) vs {journal_hits} for this journal"
            detail = f"The title, abstract and introduction are dominated by '{pretty}' vocabulary, while {journal_label} covers a different field."
        else:
            title = "Could not confirm that the topic matches the journal's focus & scope"
            detail = "Almost no scope-related terms were found in the title, abstract and introduction."
        return [{
            "id": "scope_mismatch",
            "category": "scope",
            "severity": severity,
            "title": title,
            "detail": detail,
            "suggestion_en": "Please confirm the manuscript falls within the journal's Focus & Scope, or submit it to a more suitable journal. Make the link to the journal's field explicit in the title, abstract and keywords.",
            "suggestion_id": "Mohon pastikan naskah sesuai dengan Fokus & Ruang Lingkup jurnal, atau kirimkan ke jurnal yang lebih sesuai. Pertegas kaitannya dengan bidang jurnal pada judul, abstrak, dan kata kunci.",
        }]

    # --- Narrow-topic check: broad field matches, but are there journal-SPECIFIC terms? ---
    min_hits = int(preset.get("scope_min_hits") or 0)
    if min_hits > 0:
        specific_terms = list(extra_terms)
        for d in preset.get("scope_core_domains", []):
            specific_terms.extend(DOMAIN_LEXICON.get(d, []))
        specific_hits = _distinct_terms(sample, specific_terms)
        if specific_hits < min_hits:
            return [{
                "id": "scope_narrow_mismatch",
                "category": "scope",
                "severity": "warning",
                "title": f"Topic is in the right broad field but not in this journal's specific focus ({specific_hits} of {min_hits} required journal-specific terms found)",
                "detail": f"The title, abstract and introduction contain too few terms from the specific focus of {journal_label}.",
                "suggestion_en": "Please make the connection to the journal's specific focus explicit in the title, abstract, keywords and introduction, or choose a closer-matching journal.",
                "suggestion_id": "Mohon pertegas kaitan naskah dengan fokus spesifik jurnal pada judul, abstrak, kata kunci, dan pendahuluan, atau pilih jurnal yang lebih sesuai.",
            }]

    return [{
        "id": "scope_ok",
        "category": "scope",
        "severity": "passed",
        "title": "Topic matches the journal's focus & scope",
        "detail": f"Detected {journal_hits} scope-related terms in title, abstract and introduction.",
        "suggestion_en": "",
        "suggestion_id": "",
    }]