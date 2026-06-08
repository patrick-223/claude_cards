"""
Curated library of WA and Australian clinical guideline URLs, organised by specialty.
These are VERIFIED, real URLs — they get injected into Claude's prompt so it cites
actual pages instead of hallucinating slugs that don't exist.

Where a guideline is publicly fetchable (no login required), we also retrieve
the page content so Claude can base cards on real, current text.
"""

import re
import urllib.parse
import urllib.request

_UA = "claude_cards/1.0 (Anki addon; contact: patrick@tinaburra.com)"


# ── Guideline registry ─────────────────────────────────────────────────────────
# Each entry:
#   name        Display name used in citations
#   url         Root / index URL (always cited; also used as fetch target if fetchable)
#   fetch_url   Override URL to actually fetch content from (optional)
#   fetchable   True if content is publicly accessible without login
#   specialties List of Malleus tag keywords that trigger this guideline

GUIDELINES = [

    # ── WA-specific ────────────────────────────────────────────────────────────

    {
        "name": "Perth Children's Hospital – Emergency Department Clinical Guidelines",
        "url": "https://www.pch.health.wa.gov.au/For-health-professionals/Emergency-Department-Guidelines",
        "fetchable": True,
        "specialties": ["paediatric", "paediatrics", "emergency", "neonatal", "neonatology"],
    },
    {
        "name": "Perth Children's Hospital – Clinical Guidelines",
        "url": "https://www.pch.health.wa.gov.au/For-health-professionals/Clinical-guidelines",
        "fetchable": True,
        "specialties": ["paediatric", "paediatrics", "neonatal", "neonatology",
                        "cardiology", "respiratory", "gastroenterology", "haematology",
                        "endocrinology", "nephrology", "neurology", "oncology"],
    },
    {
        "name": "King Edward Memorial Hospital – Clinical Guidelines (KEMH)",
        "url": "https://www.kemh.health.wa.gov.au/For-health-professionals/Clinical-guidelines",
        "fetchable": True,
        "specialties": ["obstetric", "obstetrics", "gynaecology", "gynecology",
                        "maternal", "antenatal", "postnatal", "neonatal"],
    },
    {
        "name": "WA Health – Antimicrobial Stewardship Program",
        "url": "https://ww2.health.wa.gov.au/Articles/A_E/Antimicrobial-stewardship",
        "fetchable": True,
        "specialties": ["infectious", "antimicrobial", "antibiotic", "microbiology",
                        "infectious_diseases"],
    },
    {
        "name": "HealthyWA – Clinical Guidelines",
        "url": "https://www.healthywa.wa.gov.au/Articles/clinical-guidelines",
        "fetchable": True,
        "specialties": ["general_practice", "general", "emergency", "chronic_disease"],
    },
    {
        "name": "WA Health – Mental Health Commission Clinical Guidelines",
        "url": "https://www.mhc.wa.gov.au/mental-health-in-wa/clinical-resources/",
        "fetchable": True,
        "specialties": ["psychiatry", "mental_health", "substance", "addiction"],
    },
    {
        "name": "PathWest – WA Pathology Guidelines",
        "url": "https://pathwest.health.wa.gov.au/For-Health-Professionals/Pathology-Handbook",
        "fetchable": True,
        "specialties": ["haematology", "pathology", "biochemistry", "microbiology",
                        "endocrinology"],
    },
    {
        "name": "WA Cancer and Palliative Care Network – Clinical Guidelines",
        "url": "https://www.health.wa.gov.au/Articles/A_E/Cancer-and-Palliative-Care",
        "fetchable": True,
        "specialties": ["oncology", "palliative", "cancer", "haematology_oncology"],
    },
    {
        "name": "WA Health – Stroke Clinical Guidelines",
        "url": "https://ww2.health.wa.gov.au/Articles/S_T/Stroke",
        "fetchable": True,
        "specialties": ["neurology", "stroke", "emergency"],
    },
    {
        "name": "WA Pharmacist Immunisation Program – Vaccination Guidelines",
        "url": "https://www.health.wa.gov.au/Articles/U_Z/Vaccination",
        "fetchable": True,
        "specialties": ["immunology", "vaccination", "preventive", "epidemiology"],
    },

    # ── National Australian (login-gated — URL injected; Claude uses training knowledge) ──

    {
        "name": "eTG Complete – Therapeutic Guidelines",
        "url": "https://www.tg.org.au",
        "fetchable": False,
        "specialties": ["*"],   # applies to everything
    },
    {
        "name": "RACGP – Royal Australian College of General Practitioners Guidelines",
        "url": "https://www.racgp.org.au/clinical-resources/clinical-guidelines",
        "fetchable": False,
        "specialties": ["general_practice", "preventive", "chronic_disease",
                        "diabetes", "cardiovascular", "respiratory", "mental_health"],
    },
    {
        "name": "RANZCOG – Clinical Guidelines (Obstetrics & Gynaecology)",
        "url": "https://ranzcog.edu.au/training-resources/ranzcog-college-statements-guidelines",
        "fetchable": False,
        "specialties": ["obstetric", "obstetrics", "gynaecology", "maternal"],
    },
    {
        "name": "Cardiac Society of Australia and New Zealand (CSANZ) Guidelines",
        "url": "https://www.csanz.edu.au/resources/guidelines/",
        "fetchable": False,
        "specialties": ["cardiology", "arrhythmia", "heart_failure", "coronary"],
    },
    {
        "name": "Thoracic Society of Australia and New Zealand (TSANZ) Guidelines",
        "url": "https://www.thoracic.org.au/clinical-resources/guidelines",
        "fetchable": False,
        "specialties": ["respiratory", "lung", "copd", "asthma", "pneumonia"],
    },
    {
        "name": "Gastroenterological Society of Australia (GESA) Guidelines",
        "url": "https://www.gesa.org.au/resources/clinical-guidelines/",
        "fetchable": False,
        "specialties": ["gastroenterology", "liver", "inflammatory_bowel",
                        "hepatology", "pancreas"],
    },
    {
        "name": "Australian and New Zealand Society of Nephrology (ANZSN) Guidelines",
        "url": "https://www.anzsn.org/resources/guidelines/",
        "fetchable": False,
        "specialties": ["nephrology", "renal", "dialysis", "transplant"],
    },
    {
        "name": "Australasian Society for Infectious Diseases (ASID) Guidelines",
        "url": "https://www.asid.net.au/resources/guidelines",
        "fetchable": False,
        "specialties": ["infectious", "infectious_diseases", "hiv", "tropical"],
    },
    {
        "name": "Endocrine Society of Australia Guidelines",
        "url": "https://www.endocrinesociety.org.au/resources/clinical-guidelines.aspx",
        "fetchable": False,
        "specialties": ["endocrinology", "diabetes", "thyroid", "adrenal", "pituitary"],
    },
    {
        "name": "Haematology Society of Australia and New Zealand (HSANZ) Guidelines",
        "url": "https://www.hsanz.org.au/resources/guidelines",
        "fetchable": False,
        "specialties": ["haematology", "haematology_oncology", "blood", "coagulation"],
    },
    {
        "name": "Australasian College for Emergency Medicine (ACEM) Guidelines",
        "url": "https://acem.org.au/Content-Sources/Advancing-Emergency-Medicine/Better-Outcomes-for-Patients/Guidelines",
        "fetchable": False,
        "specialties": ["emergency", "toxicology", "resuscitation", "trauma"],
    },
    {
        "name": "Australian Rheumatology Association (ARA) Guidelines",
        "url": "https://rheumatology.org.au/resources/guidelines-and-recommendations",
        "fetchable": False,
        "specialties": ["rheumatology", "arthritis", "lupus", "vasculitis", "gout"],
    },
    {
        "name": "Australasian College of Dermatologists Guidelines",
        "url": "https://www.dermcoll.edu.au/atoz/",
        "fetchable": False,
        "specialties": ["dermatology", "skin", "melanoma", "psoriasis"],
    },

    # ── Free, publicly fetchable educational resources ─────────────────────────

    {
        "name": "LITFL – Life in the Fast Lane",
        "url": "https://litfl.com",
        "fetchable": False,   # Search-based; no stable direct URL per topic
        "specialties": ["emergency", "intensive_care", "cardiology", "toxicology",
                        "pharmacology", "ecg"],
    },
    {
        "name": "Radiopaedia – Radiology Reference",
        "url": "https://radiopaedia.org",
        "fetchable": False,
        "specialties": ["radiology", "imaging", "respiratory", "neurology",
                        "orthopaedics", "emergency"],
    },
    {
        "name": "DermNet NZ – Dermatology Reference",
        "url": "https://dermnetnz.org",
        "fetchable": False,
        "specialties": ["dermatology", "skin", "melanoma"],
    },
]


# ── Specialty matching ─────────────────────────────────────────────────────────

def _tag_keywords(malleus_tags: list) -> set:
    """Extract lowercase keyword fragments from Malleus tag strings."""
    words = set()
    for tag in malleus_tags:
        # e.g. Malleus_CM::#Subjects::Paediatrics::09_Neonatology
        for part in re.split(r'[::#_]', tag):
            p = part.lower().strip()
            if len(p) > 3:
                words.add(p)
    return words


def get_relevant_guidelines(topic: str, malleus_tags: list = None) -> list:
    """
    Return a list of guideline dicts relevant to the topic and tags.
    Always includes eTG. Adds WA and specialty-specific sources that match.
    """
    keywords = _tag_keywords(malleus_tags or [])
    topic_words = set(re.split(r'\W+', topic.lower()))
    all_words = keywords | topic_words

    matches = []
    seen_urls = set()

    for g in GUIDELINES:
        if g["url"] in seen_urls:
            continue
        specs = g["specialties"]
        if "*" in specs:
            matches.insert(0, g)   # eTG goes first
            seen_urls.add(g["url"])
            continue
        if any(s in all_words for s in specs):
            matches.append(g)
            seen_urls.add(g["url"])

    return matches


# ── Content fetching ───────────────────────────────────────────────────────────

def _fetch(url: str, timeout: int = 10) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA,
        "Accept": "text/html,*/*",
        "Accept-Language": "en-AU,en;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")


def _strip(html: str) -> str:
    for tag in ("script", "style", "nav", "footer", "header", "aside", "noscript"):
        html = re.sub(rf'<{tag}[^>]*>.*?</{tag}>', ' ', html,
                      flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<[^>]+>', ' ', html)
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text).strip()
    return text


def fetch_guideline_content(guideline: dict, char_limit: int = 4000) -> str:
    """Fetch content from a publicly accessible guideline page."""
    if not guideline.get("fetchable"):
        return ""
    url = guideline.get("fetch_url") or guideline["url"]
    try:
        html = _fetch(url)
        if len(html) < 2000:
            return ""
        text = _strip(html)
        return text[:char_limit]
    except Exception:
        return ""


# ── Prompt injection ───────────────────────────────────────────────────────────

def build_guidelines_block(topic: str, malleus_tags: list = None,
                            fetch_content: bool = True) -> str:
    """
    Build the source material block to inject into Claude's prompt.

    Each guideline is labelled either [LIVE — fetched now] or [TRAINING DATA].
    Claude is instructed to carry those labels through into the card's source
    citation so the user knows which citations are verified vs. from memory.
    """
    guidelines = get_relevant_guidelines(topic, malleus_tags)
    if not guidelines:
        return ""

    import datetime
    today = datetime.date.today().strftime("%Y-%m-%d")

    lines = [
        "AUSTRALIAN & WA CLINICAL GUIDELINES",
        "=====================================",
        "Each source below is labelled [LIVE] or [TRAINING DATA].",
        "",
        "CITATION RULES:",
        "• [LIVE] sources: base cards directly on the fetched content below.",
        f"  Citation format: \"Name – URL. Accessed {today}. [Live source]\"",
        "• [TRAINING DATA] sources: use your training knowledge of that guideline.",
        "  Citation format: \"Name – URL. [Training data — verify currency]\"",
        "• NEVER invent a URL. Use only the exact URLs listed here.",
        "",
    ]

    for g in guidelines:
        fetched_content = ""
        if fetch_content and g.get("fetchable"):
            fetched_content = fetch_guideline_content(g)

        label = "[LIVE — fetched now]" if fetched_content else "[TRAINING DATA]"
        lines.append(f"• {g['name']}  {label}")
        lines.append(f"  URL: {g['url']}")

        if fetched_content:
            lines.append(f"  Content (fetched {today}):")
            for line in fetched_content[:3000].splitlines():
                if line.strip():
                    lines.append(f"    {line}")
        lines.append("")

    return "\n".join(lines)
