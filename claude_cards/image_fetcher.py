import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

_UA = "claude_cards/1.0 (Anki addon; contact: patrick@tinaburra.com)"
BING_ENDPOINT = "https://api.bing.microsoft.com/v7.0/images/search"
OPENI_ENDPOINT = "https://openi.nlm.nih.gov/search"
OPENI_BASE = "https://openi.nlm.nih.gov"
_IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
_SKIP = {"icon", "logo", "flag", "map", "symbol", "button", "commons", "wikimedia",
         "edit", "lock", "sound", "audio", "OOjs", "wikipedia-wordmark"}


# ── helpers ────────────────────────────────────────────────────────────────

def _slug(text: str) -> str:
    return text.lower().replace(" ", "-").replace("_", "-")


def _wiki_title(text: str) -> str:
    return text.replace(" ", "_")


def _fix_url(url: str, base: str = "") -> str:
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("/"):
        return base + url
    return url


def _is_junk(url: str) -> bool:
    low = url.lower()
    return any(s in low for s in _SKIP) or not any(low.endswith(e) for e in _IMG_EXTS)


def _get(url: str, timeout: int = 10) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _get_html(url: str, timeout: int = 10) -> str:
    req = urllib.request.Request(
        url, headers={"User-Agent": _UA, "Accept": "text/html,*/*"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")


# ── Wikipedia ──────────────────────────────────────────────────────────────

def _find_wikipedia_title(query: str) -> str:
    """Use Wikipedia search API to find the closest matching article title."""
    params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "srnamespace": "0",
        "srlimit": "1",
        "format": "json",
    }
    url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
    data = json.loads(_get(url))
    hits = data.get("query", {}).get("search", [])
    return hits[0]["title"] if hits else query


def search_wikipedia(query: str, limit: int = 2) -> list:
    """Get images from the best-matching Wikipedia article."""
    # Search API finds the right article even when our title isn't exact
    try:
        article_title = _find_wikipedia_title(query)
    except Exception:
        article_title = query

    title_enc = urllib.parse.quote(article_title.replace(" ", "_"))
    results = []

    # Primary: full media list from the article
    try:
        data = json.loads(
            _get(f"https://en.wikipedia.org/api/rest_v1/page/media-list/{title_enc}")
        )
        for item in data.get("items", []):
            if item.get("type") != "image":
                continue
            t = item.get("title", "")
            if any(s in t for s in _SKIP):
                continue
            srcset = item.get("srcset", [])
            if not srcset:
                continue
            full = _fix_url(srcset[-1].get("src", ""))
            thumb = _fix_url(srcset[0].get("src", full))
            if _is_junk(full):
                continue
            results.append({"title": t, "url": full, "thumb_url": thumb, "source": "Wikipedia"})
            if len(results) >= limit:
                break
    except Exception:
        pass

    # Fallback: page summary thumbnail
    if not results:
        try:
            data = json.loads(
                _get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{title_enc}")
            )
            thumb = data.get("thumbnail", {})
            orig = data.get("originalimage", {})
            if orig.get("source") or thumb.get("source"):
                results.append({
                    "title": article_title,
                    "url": orig.get("source", thumb.get("source", "")),
                    "thumb_url": thumb.get("source", orig.get("source", "")),
                    "source": "Wikipedia",
                })
        except Exception:
            pass

    return results[:limit]


# ── DermNet NZ ─────────────────────────────────────────────────────────────

def _scrape_dermnet_page(page_url: str, query: str, limit: int) -> list:
    try:
        html = _get_html(page_url)
    except Exception:
        return []

    # DermNet pages 404 with a redirect — check we got real content
    if "Page not found" in html or len(html) < 2000:
        return []

    seen, results = set(), []
    for attr in ("data-src", "data-lazy-src", "src"):
        for m in re.finditer(
            rf'{attr}=["\']([^"\']+\.(?:jpg|jpeg|png|webp))["\']', html, re.IGNORECASE
        ):
            img_url = _fix_url(m.group(1), "https://dermnetnz.org")
            if img_url in seen:
                continue
            low = img_url.lower()
            if any(x in low for x in ["icon", "logo", "banner", "header", "footer",
                                       "sprite", "svg", "avatar", "placeholder"]):
                continue
            seen.add(img_url)
            results.append({
                "title": f"{query} — DermNet NZ",
                "url": img_url,
                "thumb_url": img_url,
                "source": "DermNet NZ",
            })
            if len(results) >= limit:
                return results
    return results


def scrape_dermnet(query: str, limit: int = 2) -> list:
    """Scrape clinical images from DermNet NZ topic pages using slug variations."""
    for q in _query_variations(query):
        url = f"https://dermnetnz.org/topics/{_slug(q)}"
        results = _scrape_dermnet_page(url, query, limit)
        if results:
            return results
    return []


# ── Radiopaedia ────────────────────────────────────────────────────────────

def scrape_radiopaedia(query: str, limit: int = 2) -> list:
    """Scrape case images from Radiopaedia article page."""
    slug = _slug(query)
    url = f"https://radiopaedia.org/articles/{slug}"
    try:
        html = _get_html(url)
    except Exception:
        return []

    seen, results = set(), []

    # Radiopaedia images sit on prod-images-static.radiopaedia.org
    for attr in ("data-src", "src"):
        for m in re.finditer(
            rf'{attr}=["\']([^"\']*radiopaedia[^"\']*\.(?:jpg|jpeg|png|webp))["\']',
            html, re.IGNORECASE
        ):
            img_url = _fix_url(m.group(1))
            if img_url in seen:
                continue
            low = img_url.lower()
            if any(x in low for x in ["icon", "logo", "avatar", "thumbnail-xs",
                                       "placeholder", "brand"]):
                continue
            seen.add(img_url)
            results.append({
                "title": f"{query} — Radiopaedia",
                "url": img_url,
                "thumb_url": img_url,
                "source": "Radiopaedia",
            })
            if len(results) >= limit:
                return results

    return results


# ── Bing Image Search ──────────────────────────────────────────────────────

def search_bing(query: str, api_key: str, limit: int = 5) -> list:
    """Bing Image Search API — best general coverage, no exact title needed."""
    params = {
        "q": query,
        "count": str(min(limit * 2, 20)),
        "safeSearch": "Moderate",
        "imageType": "Photo",
    }
    url = BING_ENDPOINT + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA,
        "Ocp-Apim-Subscription-Key": api_key,
    })
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    results = []
    for item in data.get("value", []):
        img_url = item.get("contentUrl", "")
        thumb_url = item.get("thumbnailUrl", img_url)
        if not img_url:
            continue
        ext = os.path.splitext(img_url.split("?")[0])[1].lower()
        if ext and ext not in _IMG_EXTS:
            continue
        results.append({
            "title": item.get("name", query)[:60],
            "url": img_url,
            "thumb_url": thumb_url,
            "source": "Bing",
        })
        if len(results) >= limit:
            break
    return results


# ── NLM Open-i ────────────────────────────────────────────────────────────

def search_openi(query: str, limit: int = 5) -> list:
    """Search NLM Open-i biomedical image database. Free, no API key required.
    Returns peer-reviewed clinical photos, X-rays, histology, diagrams."""
    params = {
        "query": query,
        "it": "x,p,g,xg",  # xray, photo, graph, combined
        "m": "1",
        "n": str(min(limit * 2, 20)),
    }
    url = OPENI_ENDPOINT + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA,
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if data.get("Query-Error"):
        return []

    results = []
    for item in data.get("list", []):
        img_path = item.get("imgLarge") or item.get("imgSmall") or ""
        thumb_path = item.get("imgThumb") or item.get("imgSmall") or img_path
        if not img_path:
            continue
        img_url = (OPENI_BASE + img_path) if img_path.startswith("/") else img_path
        thumb_url = (OPENI_BASE + thumb_path) if thumb_path.startswith("/") else thumb_path
        title = (item.get("title") or item.get("journal_title") or query)[:70]
        results.append({
            "title": title,
            "url": img_url,
            "thumb_url": thumb_url,
            "source": "NLM Open-i",
        })
        if len(results) >= limit:
            break
    return results


# ── Tag-routed search ──────────────────────────────────────────────────────

_RADIO_TAGS = {"respiratory", "cardiology", "haematology", "oncology",
               "intensive_care", "emergency", "radiology", "gastroenterology",
               "ophthalmology", "ent", "orthopaedics", "rheumatology"}

# Query keywords that indicate a visible skin finding → use DermNet regardless of tag
_SKIN_KEYWORDS = {
    "rash", "stain", "birthmark", "lesion", "skin", "dermatitis", "erythema",
    "nevus", "naevus", "milia", "acne", "eczema", "psoriasis", "urticaria",
    "hives", "blister", "papule", "pustule", "nodule", "plaque", "macule",
    "vesicle", "bulla", "cyst", "wart", "petechiae", "purpura", "ecchymosis",
    "melanoma", "cellulitis", "impetigo", "ringworm", "tinea", "scabies",
    "folliculitis", "carbuncle", "furuncle", "abscess", "ulcer", "wound",
    "port-wine", "port wine", "cafe", "lentigo", "vitiligo", "alopecia",
    "ichthyosis", "sjs", "ten", "toxic epidermal", "stevens-johnson",
    "erysipelas", "pemphigus", "bullous", "lupus", "rosacea", "seborrhoeic",
}


def _is_skin_query(query: str) -> bool:
    q = query.lower()
    return any(kw in q for kw in _SKIN_KEYWORDS)


def _query_variations(query: str) -> list:
    """Generate fallback search query variations from most to least specific."""
    words = query.split()
    variations = [query]
    if len(words) > 3:
        variations.append(" ".join(words[:3]))
    if len(words) > 2:
        variations.append(" ".join(words[:2]))
    return list(dict.fromkeys(variations))  # dedupe preserving order


def search_images(query: str, malleus_tags: list, limit: int = 5,
                  bing_key: str = "") -> list:
    """Route to the best image source(s) based on specialty tags and query content."""
    tags_str = " ".join(malleus_tags).lower()
    results = []

    # 1. Bing — primary when key available
    if bing_key:
        try:
            results.extend(search_bing(query, bing_key, limit))
        except Exception:
            pass

    # 2. NLM Open-i — free, peer-reviewed biomedical images, good for everything
    if len(results) < limit:
        for q in _query_variations(query):
            if len(results) >= limit:
                break
            try:
                results.extend(search_openi(q, limit - len(results)))
            except Exception:
                pass

    # 3. DermNet for skin conditions
    if len(results) < limit and ("dermatology" in tags_str or _is_skin_query(query)):
        try:
            results.extend(scrape_dermnet(query, limit - len(results)))
        except Exception:
            pass

    # 4. Radiopaedia for imaging-heavy specialties
    if len(results) < limit and any(t in tags_str for t in _RADIO_TAGS):
        for q in _query_variations(query):
            if len(results) >= limit:
                break
            try:
                results.extend(scrape_radiopaedia(q, limit - len(results)))
            except Exception:
                pass

    # 5. Wikipedia — max 1 image as last-resort fallback
    if len(results) < limit:
        for q in _query_variations(query):
            if results and any(r["source"] == "Wikipedia" for r in results):
                break
            try:
                wiki = search_wikipedia(q, 1)
                if wiki:
                    results.extend(wiki)
                    break
            except Exception:
                pass

    return results[:limit]


# ── Download utilities ─────────────────────────────────────────────────────

def fetch_thumb_bytes(url: str) -> bytes:
    return _get(url)


def download_to_media(url: str, media_dir: str) -> str:
    """Download image to Anki media dir, return filename."""
    ext = os.path.splitext(url.split("?")[0])[1] or ".jpg"
    if len(ext) > 5:
        ext = ".jpg"
    filename = "cc_" + hashlib.md5(url.encode()).hexdigest()[:12] + ext
    path = os.path.join(media_dir, filename)
    if not os.path.exists(path):
        data = _get(url, timeout=20)
        with open(path, "wb") as f:
            f.write(data)
    return filename
