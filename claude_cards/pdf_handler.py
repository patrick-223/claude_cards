import os
import subprocess

_PDFTOTEXT_CANDIDATES = [
    "/opt/homebrew/bin/pdftotext",
    "/usr/local/bin/pdftotext",
    "pdftotext",
]


def extract_pdf_text(pdf_path: str) -> str:
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    # Try pdftotext (poppler)
    for cmd in _PDFTOTEXT_CANDIDATES:
        try:
            result = subprocess.run(
                [cmd, "-layout", pdf_path, "-"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue

    # Try system python3 pdfminer
    try:
        script = (
            "from pdfminer.high_level import extract_text; "
            f"print(extract_text({repr(pdf_path)}))"
        )
        result = subprocess.run(
            ["python3", "-c", script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout
    except Exception:
        pass

    raise RuntimeError(
        "Could not extract PDF text.\n\n"
        "Install poppler (recommended):\n"
        "  brew install poppler\n\n"
        "Or install pdfminer:\n"
        "  pip3 install pdfminer.six"
    )
