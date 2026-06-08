"""
Pre-fetch real content from trusted medical sources before calling Claude.
Claude has no internet access — this gives it actual text to work from
instead of hallucinating citations and URLs.
"""

import json
import re
import urllib.parse
import urllib.request

_UA = "claude_cards/1.0 (Anki addon; contact: patrick@tinaburra.com)"
_TIMEOUT = 12


# ── HTTP helpers ───────────────────────────────────────────────────────────────

def _get(url: str, timeout: int = _TIMEOUT) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA,
        "Accept": "text/html,application/json,*/*",
        "Accept-Language": "en-AU,en;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")


def _strip_html(html: str) -> str:
    # Drop scripts, styles, nav, sidebar, footer blocks entirely
    for tag in ("script", "style", "nav", "footer", "header", "aside",
                "noscript", "figure", "svg", "form"):
        html = re.sub(
            rf'<{tag}[^>]*>.*?</{tag}>', ' ', html,
            flags=re.DOTALL | re.IGNORECASE
        )
    # Drop all remaining tags
    text = re.sub(r'<[^>]+>', ' ', html)
    # Collapse whitespace
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def _ok_html(html: str) -> bool:
    """Rough check that we got a real content page, not a 404 or redirect."""
    lower = html.lower()
    if len(html) < 3000:
        return False
    if any(phrase in lower for phrase in [
        "page not found", "404 not found", "no results found",
        "doesn't exist", "could not be found",
    ]):
        return False
    return True


# ── LITFL ─────────────────────────────────────────────────────────────────────

def _fetch_litfl(query: str, char_limit: int = 5000) -> str:
    """Fetch the most relevant LITFL article. Returns '' if nothing found."""
    # 1. Try direct slug (common LITFL URL pattern)
    slug = re.sub(r'[^a-z0-9]+', '-', query.lower()).strip('-')
    direct_url = f"https://litfl.com/{slug}/"
    try:
        html = _get(direct_url, timeout=8)
        if _ok_html(html):
            text = _strip_html(html)
            return f"[SOURCE: LITFL — {direct_url}]\n\n{text[:char_limit]}"
    except Exception:
        pass

    # 2. Search LITFL
    try:
        search_url = f"https://litfl.com/?s={urllib.parse.quote(query)}"
        html = _get(search_url, timeout=10)
        links = re.findall(r'href="(https://litfl\.com/[a-z][a-z0-9-]+/)"', html)
        links = list(dict.fromkeys(links))
        skip = {"/about", "/contact", "/category", "/tag", "/author",
                "/page/", "/advertise", "/search", "/sitemap"}
        links = [l for l in links if not any(x in l for x in skip)]
        if not links:
            return ""
        html = _get(links[0], timeout=10)
        if not _ok_html(html):
            return ""
        text = _strip_html(html)
        return f"[SOURCE: LITFL — {links[0]}]\n\n{text[:char_limit]}"
    except Exception:
        return ""


# ── StatPearls via NCBI Bookshelf ─────────────────────────────────────────────

def _fetch_statpearls(query: str, char_limit: int = 5000) -> str:
    """Search NCBI Books for a StatPearls article and return its text."""
    try:
        search_url = (
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
            f"?db=books&term={urllib.parse.quote(query + ' StatPearls')}"
            "&retmax=3&retmode=json"
        )
        data = json.loads(_get(search_url, timeout=10))
        ids = data.get("esearchresult", {}).get("idlist", [])
        if not ids:
            return ""

        # efetch returns plain text for NCBI Books
        fetch_url = (
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
            f"?db=books&id={ids[0]}&rettype=text&retmode=text"
        )
        text = _get(fetch_url, timeout=12).strip()
        if len(text) < 200:
            return ""

        # Build the NCBI Bookshelf URL for citation
        book_url = f"https://www.ncbi.nlm.nih.gov/books/{ids[0]}/"
        return f"[SOURCE: StatPearls (NCBI) — {book_url}]\n\n{text[:char_limit]}"
    except Exception:
        return ""


# ── Radiopaedia ───────────────────────────────────────────────────────────────

def _fetch_radiopaedia(query: str, char_limit: int = 3000) -> str:
    try:
        slug = re.sub(r'[^a-z0-9]+', '-', query.lower()).strip('-')
        url = f"https://radiopaedia.org/articles/{slug}"
        html = _get(url, timeout=10)
        if not _ok_html(html):
            return ""
        text = _strip_html(html)
        return f"[SOURCE: Radiopaedia — {url}]\n\n{text[:char_limit]}"
    except Exception:
        return ""


# ── DermNet NZ ────────────────────────────────────────────────────────────────

def _fetch_dermnet(query: str, char_limit: int = 3000) -> str:
    try:
        slug = re.sub(r'[^a-z0-9]+', '-', query.lower()).strip('-')
        url = f"https://dermnetnz.org/topics/{slug}"
        html = _get(url, timeout=10)
        if not _ok_html(html):
            return ""
        text = _strip_html(html)
        return f"[SOURCE: DermNet NZ — {url}]\n\n{text[:char_limit]}"
    except Exception:
        return ""


# ── RCH Clinical Practice Guidelines ─────────────────────────────────────────

def _fetch_rch(query: str, char_limit: int = 3000) -> str:
    """Search the RCH clinical guidelines index."""
    try:
        slug = re.sub(r'[^a-z0-9]+', '_', query.lower()).strip('_')
        url = f"https://www.rch.org.au/clinicalguide/guideline_index/{slug}/"
        html = _get(url, timeout=8)
        if not _ok_html(html):
            return ""
        text = _strip_html(html)
        return f"[SOURCE: RCH Clinical Practice Guidelines — {url}]\n\n{text[:char_limit]}"
    except Exception:
        return ""


# ── Routing ───────────────────────────────────────────────────────────────────

_DERM_KEYWORDS = {
    'rash', 'lesion', 'skin', 'dermatitis', 'psoriasis', 'eczema', 'melanoma',
    'acne', 'urticaria', 'vitiligo', 'tinea', 'impetigo', 'cellulitis',
    'erythema', 'vesicle', 'bulla', 'pustule', 'papule', 'plaque', 'nevus',
    'naevus', 'pemphigus', 'alopecia', 'rosacea', 'seborrhoeic',
}
_RADIO_KEYWORDS = {
    'x-ray', 'xray', 'mri', 'ct scan', 'ultrasound', 'imaging',
    'radiograph', 'radiology', 'effusion', 'consolidation',
}
_PAEDS_KEYWORDS = {
    'child', 'children', 'paediatric', 'pediatric', 'infant', 'neonate',
    'neonatal', 'toddler',
}


def research_topic(topic: str, malleus_tags: list = None) -> str:
    """
    Fetch real content from trusted medical sources for the given topic.

    Returns a formatted string containing real source text (with verifiable URLs),
    ready to be passed to Claude as source material. Returns '' if nothing found.
    """
    tags_str = " ".join(malleus_tags or []).lower()
    topic_lower = topic.lower()
    is_derm = "dermatology" in tags_str or any(k in topic_lower for k in _DERM_KEYWORDS)
    is_radio = any(k in topic_lower for k in _RADIO_KEYWORDS) or "radiology" in tags_str
    is_paeds = "paediatrics" in tags_str or any(k in topic_lower for k in _PAEDS_KEYWORDS)

    sources = []

    # LITFL — emergency medicine, clinical pearls, toxicology
    litfl = _fetch_litfl(topic)
    if litfl:
        sources.append(litfl)

    # StatPearls — systematic, peer-reviewed, covers almost everything
    sp = _fetch_statpearls(topic)
    if sp:
        sources.append(sp)

    # Specialty-specific sources
    if is_derm:
        dn = _fetch_dermnet(topic)
        if dn:
            sources.append(dn)

    if is_radio:
        rp = _fetch_radiopaedia(topic)
        if rp:
            sources.append(rp)

    if is_paeds:
        rch = _fetch_rch(topic)
        if rch:
            sources.append(rch)

    if not sources:
        return ""

    header = (
        "LIVE RESEARCH — the following text was fetched directly from trusted medical websites "
        "immediately before this prompt was sent. Base your cards on this real content. "
        "Use the exact bracketed URLs as your source citations — do NOT invent different URLs.\n\n"
    )
    return header + "\n\n---\n\n".join(sources)
