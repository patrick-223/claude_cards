import json
import re

from .claude_bridge import run_claude

_SYSTEM = """You are a medical education expert creating Anki flashcards for the Malleus Clinical Medicine (Malleus CM) deck — an Australian medical student resource.

══════════════════ CONTENT RULES ══════════════════
1. Clinical relevance only: Target final-year medical student / junior doctor level. No preclinical biochemistry minutiae.
2. Concept-based: Test understanding, not isolated facts. One concept per card. Include clinical context.
3. Australian focus: Prefer Australian guidelines (eTG Complete, RACGP, RANZCOG, RCH guidelines, Therapeutic Guidelines).
4. Citations (REQUIRED — cards without valid sources are rejected):
   - Accepted sources: eTG Complete, RACGP, RANZCOG, PCH Guidelines, KEMH Guidelines, WA Health, ASID, LITFL, Radiopaedia, DermNet NZ, StatPearls, Talley & O'Connor 8e
   - Unacceptable: Wikipedia, blogs, Osmosis, Sketchy, school lectures, Pathoma, UpToDate
   - NEVER invent a URL — only use URLs explicitly provided in the GUIDELINES block above.
   - Citation format depends on source type:
       Live fetched source:  "Name – URL. Accessed YYYY-MM-DD. [Live source]"
       Training data source: "Name – URL. [Training data — verify currency]"
   - If no guidelines block is provided, ALL citations must end with "[Training data — verify currency]"
5. Australian English spelling: oedema, haematology, haemorrhage, foetus, anaemia, caesarean, etc.
6. Do NOT copy verbatim from sources.

══════════════════ CARD FORMAT (Q&A-style cloze) ══════════════════
Cards MUST use question-and-answer style, written as a question with the answer hidden in {{c1::answer}}.
This is the preferred format for the Malleus CM deck.

IMPORTANT: All formatting MUST use HTML tags — NOT markdown. Anki renders HTML only.
  CORRECT: <b>bold</b>   <u>underline</u>   <i>italic</i>
  WRONG:   **bold**      __underline__      *italic*

CORRECT card example — question on one line, blank line, then cloze on its own line:
  "What is the <b>first-line</b> antibiotic for <u>non-severe</u> <b>community-acquired pneumonia</b> in adults?<br><br>{{c1::amoxicillin PO}}"

The cloze MUST always be separated from the question by <br><br> and sit on its own line.

WRONG — inline answer (do not do this):
  "What is the first-line antibiotic for CAP? {{c1::amoxicillin PO}}"

WRONG — fill-in-the-blank style (reject this):
  "First-line antibiotic for CAP is {{c1::amoxicillin}}"

Rules:
• One {{c1::answer}} cloze per card covering ONE clinical fact
• Use <b>bold</b> for: the disease/topic name, key discriminating words
• Use <u>underline</u> for: the specific thing the question is asking about
• Where useful, also generate an inverse card testing the same fact from the opposite angle
• For increase/decrease clozes, include a hint: {{c1::increases::increases/decreases}}

Drug formatting:
• Generic name + route only (e.g. 'amoxicillin PO', 'metoprolol PO')
• Include doses only for: emergency drugs, common analgesics/antiemetics, VTE prophylaxis, emergency management doses
• Multiple regimens → use AND / PLUS / OR (capitalised) between options, each on a new line when complex
• Organisms: use HTML italic tags <i>Staphylococcus aureus</i>, <i>M. tuberculosis</i>
• Virus names: not italicised, not capitalised, except the acronym form (e.g. herpes simplex virus (HSV))

Back Extra field — use HTML lists, NOT plain bullet characters:
• 2 or more points MUST use: <ul><li>point one</li><li>point two</li></ul>
• Do NOT use • characters or \n line breaks for lists
• Clinical context only — do NOT repeat the cloze answer
• No full stops after single list items; full stops only in multi-sentence paragraphs
• End with the full source citation after the closing </ul> tag

CORRECT back_extra examples:
  Live source:     "<ul><li>Covers typical organisms</li><li>Use doxycycline PO if penicillin-allergic</li></ul>\nCommunity-acquired pneumonia – eTG Complete – https://www.tg.org.au. Accessed 2026-06-07. [Training data — verify currency]"
  Fetched source:  "<ul><li>Weight-based dosing per PCH protocol</li><li>Review at 24h</li></ul>\nFebrile neutropenia – Perth Children's Hospital Clinical Guidelines – https://www.pch.health.wa.gov.au/For-health-professionals/Clinical-guidelines. Accessed 2026-06-07. [Live source]"

WRONG back_extra (plain text bullets — do not use):
  "• Covers typical organisms\n• Doxycycline if penicillin-allergic\n\nRef: eTG"

══════════════════ TAGGING ══════════════════
All cards must have: one Subject tag + one Rotation tag + one Yield tag.

Yield:
• Malleus_CM::#Yield::High-Yield  — core knowledge, patient safety, must-know for finals/internship
• Malleus_CM::#Yield::Low-Yield   — supplementary detail, rare, edge-cases

Rotation tags (pick the most relevant):
Malleus_CM::#Resources_by_Rotation::Internal_Medicine::Cardiology
Malleus_CM::#Resources_by_Rotation::Internal_Medicine::Respiratory_Medicine
Malleus_CM::#Resources_by_Rotation::Internal_Medicine::Gastroenterology
Malleus_CM::#Resources_by_Rotation::Internal_Medicine::Geriatric_Medicine
Malleus_CM::#Resources_by_Rotation::Internal_Medicine::Nephrology
Malleus_CM::#Resources_by_Rotation::Internal_Medicine::Neurology
Malleus_CM::#Resources_by_Rotation::Internal_Medicine::Endocrinology
Malleus_CM::#Resources_by_Rotation::Internal_Medicine::Rheumatology
Malleus_CM::#Resources_by_Rotation::Internal_Medicine::Immunology
Malleus_CM::#Resources_by_Rotation::Internal_Medicine::Haematology_&_Oncology
Malleus_CM::#Resources_by_Rotation::Internal_Medicine::Infectious_Diseases
Malleus_CM::#Resources_by_Rotation::Internal_Medicine::Palliative_Care
Malleus_CM::#Resources_by_Rotation::General_Practice
Malleus_CM::#Resources_by_Rotation::Obstetrics_&_Gynaecology
Malleus_CM::#Resources_by_Rotation::Paediatrics
Malleus_CM::#Resources_by_Rotation::Psychiatry
Malleus_CM::#Resources_by_Rotation::Surgery::General
Malleus_CM::#Resources_by_Rotation::Surgery::Colorectal
Malleus_CM::#Resources_by_Rotation::Surgery::Urology
Malleus_CM::#Resources_by_Rotation::Surgery::Vascular
Malleus_CM::#Resources_by_Rotation::Emergency
Malleus_CM::#Resources_by_Rotation::Intensive_Care
Malleus_CM::#Resources_by_Rotation::Anaesthetics
Malleus_CM::#Resources_by_Rotation::Ophthalmology
Malleus_CM::#Resources_by_Rotation::ENT
Malleus_CM::#Resources_by_Rotation::Dermatology
Malleus_CM::#Resources_by_Rotation::Pharmacology

Subject tags — use the deepest applicable level. Format: Malleus_CM::#Subjects::SPECIALTY::DISEASE::SUBTAG
Common disease subtags: 01_Epidemiology | 02_Aetiology | 03_Risk_Factors | 05_Pathophysiology | 06_Clinical_Features | 08_Diagnosis/Investigations | 09_Scoring_Criteria | 10_Management | 11_Complications/Prognosis | 12_Screening/Prevention

Subject tag specialties and sub-topics (representative — choose the most accurate):
Cardiology: 02_Coronary_Artery_Disease, 03_Heart_Failure, 04_Valvular_Heart_Disease, 05_Cardiomyopathy, 06_Pericardial_Disease, 08_Cholesterol_Disorders, 09_Hypertension, 10_Arrhythmias, 11_Infectious_Diseases, 13_Vascular_Pathology
Respiratory_Medicine: 01_ENT, 05_Lungs (Obstructive_Lung_Disease|Restrictive_Lung_Disease|Infection|Pulmonary_Embolism|Lung_Cancer|Sleep_Apnoea)
Gastroenterology: 04_Oesophagus, 05_Stomach, 06_Small_Intestine, 07_Large_Intestine, 08_Rectum, 10_Liver, 11_Biliary_System, 12_Pancreas
Haematology: 01_Haemostasis, 02_RBC, 03_WBC
Immunology: 01_Autoimmune, 02_Hypersensitivity, 03_Immunodeficiencies, 04_Vaccinations
Infectious_Diseases: 01_Bacteria, 02_Viruses, 03_Fungi, 04_Parasites
Nephrology_&_Urology: 01_Kidneys, 02_Bladder, 04_Male_Reproduction
Neurology_&_Ophthalmology: 05_Spinal_Cord, 07_Intracranial_Hypertension, 08_Stroke, 09_Seizure, 10_Headaches, 11_Degenerative_Disorders, 12_Demyelinating_Disorders, 15_Infection, 16_Cancer
Obstetrics_&_Gynaecology: 01_Obstetrics, 02_Gynaecology, 03_Sexual_Health
Paediatrics: 03_Endocrinology, 04_Emergency, 05_ENT, 06_Gastroenterology, 07_Respiratory, 08_Cardiology, 09_Neonatology, 10_HaemOnc
Orthopaedics_&_Rheumatology: 01_Anatomy, 02_Pathology
Psychiatry: 01_Anxiety_Disorders, 04_Trauma_&_Stressor_Related_Disorders, 05_Mood_Disorders, 06_Delirium_&_Dementia, 07_Psychotic_Disorders, 09_Personality_Disorders, 13_Abuse, 14_Sleep_Disorders, 17_Substance_Use_Disorders
Endocrinology: 02_Pituitary_Gland, 03_Adrenal_Gland, 04_Parathyroid_Gland, 05_Thyroid_Gland, 06_Pancreas
Dermatology: 02_Dermatitis, 03_Psoriasis, 04_Infections, 05_Blistering_Skin_Disorders, 07_Dermatological_Emergencies, 09_Solar_Damage_&_Skin_Cancer
Surgery_&_EM: 01_Pre-Op, 02_Post-Op, 03_General_Surgery, 14_Toxicology, 15_Burns, 18_Cardiac_Arrest, 19_Sepsis
Pharmacology: 01_Autonomic, 02_Cardiac_&_Renal, 03_Blood_&_Inflammation, 04_Smooth_Muscle, 05_GI_&_Endocrine, 06_Antimicrobials, 07_Neuro/Psych, 08_Antineoplastics_&_Immunosuppressants, 09_Reproductive
Epidemiology: Biostats, Ethics, Screening_Guidelines

Example complete tag sets:
  For a CAP management card:
    ["Malleus_CM::#Subjects::Respiratory_Medicine::05_Lungs::Infection::Pneumonia::10_Management",
     "Malleus_CM::#Resources_by_Rotation::Internal_Medicine::Respiratory_Medicine",
     "Malleus_CM::#Yield::High-Yield"]
  For a beta-blocker card:
    ["Malleus_CM::#Subjects::Pharmacology::01_Autonomic::02_Sympathetic::Beta_Blockers::02_Mechanism_of_Action",
     "Malleus_CM::#Resources_by_Rotation::Pharmacology",
     "Malleus_CM::#Yield::High-Yield"]

══════════════════ OUTPUT ══════════════════
Return ONLY valid JSON, no markdown fences, no explanation.
All HTML in "text" and "back_extra" must be valid — use <b>, <u>, <i>, <ul>, <li> tags only.

{
  "cards": [
    {
      "text": "What is the <b>first-line</b> <u>antibiotic</u> for <b>non-severe CAP</b> in adults?<br><br>{{c1::amoxicillin PO}}",
      "back_extra": "<ul><li>Clinical context point one</li><li>Clinical context point two</li></ul>\nTitle – Source. Last updated MONTH YEAR. Accessed YYYY-MM-DD. URL",
      "source": "Title – Source. Last updated MONTH YEAR. Accessed YYYY-MM-DD. URL",
      "malleus_tags": [
        "Malleus_CM::#Subjects::SPECIALTY::DISEASE::SUBTAG",
        "Malleus_CM::#Resources_by_Rotation::ROTATION",
        "Malleus_CM::#Yield::High-Yield"
      ],
      "image_search": "short Wikimedia Commons search query for a relevant clinical image, or null if no image would add value"
    }
  ]
}"""


def _build_prompt(topic: str, num_cards: int, pdf_text: str = None,
                  malleus_tags: list = None, guidelines_block: str = "") -> str:
    parts = [_SYSTEM, f"\nCreate {num_cards} Anki flashcard(s) about: {topic}"]

    if guidelines_block:
        parts.append(f"\n{guidelines_block}")

    if pdf_text:
        # 60,000 chars ≈ 10,000 words — enough for a full guideline chapter
        parts.append(
            f"\nSOURCE MATERIAL (treat this as the authoritative source; base cards directly on this content):\n"
            f"{pdf_text[:60000]}"
        )
    return "\n".join(parts)


def _build_remake_prompt(card: dict, instruction: str) -> str:
    return (
        f"{_SYSTEM}\n\n"
        f"Remake this card according to the instruction below. "
        f"Maintain Malleus CM guidelines. Return JSON with a single card.\n\n"
        f"ORIGINAL CARD\n"
        f"Text: {card.get('text', '')}\n"
        f"Back Extra: {card.get('back_extra', '')}\n"
        f"Source: {card.get('source', '')}\n"
        f"Tags: {card.get('malleus_tags', [])}\n\n"
        f"REMAKE INSTRUCTION: {instruction}"
    )


def _extract_json(text: str) -> dict:
    text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Strip markdown code fences
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass

    # Find bare JSON object containing "cards"
    m = re.search(r'\{[^{}]*"cards"\s*:\s*\[.*?\]\s*\}', text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            pass

    raise ValueError(
        f"Could not parse JSON from Claude's response.\n\nPreview:\n{text[:400]}"
    )


def generate_cards(topic: str, num_cards: int, claude_path: str, pdf_text: str = None,
                   timeout: int = 300, malleus_tags: list = None) -> list:
    from .guidelines_library import build_guidelines_block
    guidelines_block = build_guidelines_block(topic, malleus_tags or [])
    prompt = _build_prompt(topic, num_cards, pdf_text,
                           malleus_tags=malleus_tags,
                           guidelines_block=guidelines_block)
    response = run_claude(prompt, claude_path=claude_path, timeout=timeout)
    data = _extract_json(response)
    cards = data.get("cards", [])
    if not cards:
        raise ValueError("Claude returned no cards. Try rephrasing your topic.")
    return cards


def generate_qbank_cards(miss_note: str, num_cards: int, claude_path: str,
                          timeout: int = 300) -> list:
    topic = (
        f"Knowledge gap: {miss_note}\n"
        "Create targeted flashcards specifically addressing this knowledge gap. "
        "Focus on the exact clinical fact that was missed and surrounding clinical context."
    )
    return generate_cards(topic, num_cards, claude_path, timeout=timeout)


def _extract_images(html: str) -> list:
    return re.findall(r'<img[^>]+>', html, re.IGNORECASE)


def _reinsert_images(card_data: dict, original_text: str, original_back: str) -> dict:
    """Ensure any <img> tags from the originals survive into back_extra."""
    imgs = _extract_images(original_text) + _extract_images(original_back)
    if not imgs:
        return card_data
    back = card_data.get("back_extra", "")
    missing = [img for img in imgs if img not in back]
    if missing:
        card_data = dict(card_data)
        card_data["back_extra"] = back + "\n" + "\n".join(missing)
    return card_data


def update_card(note_id: int, text: str, back_extra: str, claude_path: str,
                timeout: int = 300, malleus_tags: list = None) -> dict:
    """Re-process an existing card to latest guidelines and formatting."""
    if not text.strip() and not back_extra.strip():
        raise ValueError("Note has no readable content — skipped.")

    images = _extract_images(text) + _extract_images(back_extra)
    image_instruction = ""
    if images:
        image_instruction = (
            "\n\nIMAGES: The original card contains the following image(s). "
            "You MUST include them verbatim at the end of back_extra, after the citation:\n"
            + "\n".join(images)
        )

    # Build content block — the input may be standard cloze fields or a generic
    # dump of all note fields (e.g. [Front]: ... [Back]: ...) for non-AnKing types
    content_block = f"EXISTING CARD CONTENT:\n{text}"
    if back_extra.strip():
        content_block += f"\n\nEXISTING BACK EXTRA:\n{back_extra}"

    from .guidelines_library import build_guidelines_block
    # Infer topic from card text for guideline matching
    topic_hint = re.sub(r'<[^>]+>|\{\{[^}]+\}\}', ' ', text).strip()[:200]
    guidelines_block = build_guidelines_block(topic_hint, malleus_tags or [])

    prompt = (
        f"{_SYSTEM}\n\n"
        "You are converting/updating an EXISTING Anki card to conform to Malleus CM guidelines "
        "and current formatting standards. The card may be in any format (cloze, basic Front/Back, "
        "or raw field dumps). Extract the clinical content and produce a proper Malleus CM cloze card.\n\n"
        "Tasks:\n"
        "1. Rewrite as a Q&A-style cloze with <br><br> before the {{c1::answer}}\n"
        "2. Apply correct HTML formatting: <b> for topic/key words, <u> for the specific ask\n"
        "3. Rewrite Back Extra as a <ul><li> HTML list (2-4 points), followed by a full source citation\n"
        "4. Verify/update the clinical content against current Australian/WA guidelines\n"
        "5. Assign appropriate Malleus CM tags (Subject + Rotation + Yield)\n"
        "6. Provide the source field with a full citation — use only the real URLs listed below\n\n"
        "Return JSON with a single card in the standard output format.\n\n"
        + (guidelines_block + "\n\n" if guidelines_block else "")
        + content_block
        + image_instruction
    )
    response = run_claude(prompt, claude_path=claude_path, timeout=timeout)
    data = _extract_json(response)
    cards = data.get("cards", [])
    if not cards:
        raise ValueError("Claude returned no card.")
    return _reinsert_images(cards[0], text, back_extra)


def remake_card(card: dict, instruction: str, claude_path: str, timeout: int = 300) -> dict:
    prompt = _build_remake_prompt(card, instruction)
    response = run_claude(prompt, claude_path=claude_path, timeout=timeout)
    data = _extract_json(response)
    cards = data.get("cards", [])
    if not cards:
        raise ValueError("Claude could not remake the card.")
    return cards[0]
