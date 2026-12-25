"""
Allergy and duplicate warnings for a medicine name. A warning aid only:
it knows a few medicine families and does not check drug interactions.
"""
import re

FAMILIES = {
    "penicillin": ("penicillin", "penicillins", "amoxicillin", "ampicillin", "cloxacillin",
                   "dicloxacillin", "flucloxacillin", "piperacillin", "amoxiclav", "augmentin"),
    "cephalosporin": ("cephalosporin", "cephalosporins", "cefalexin", "cephalexin", "cefixime",
                      "ceftriaxone", "cefuroxime", "cefpodoxime", "cefadroxil"),
    "sulfa drug": ("sulfa", "sulpha", "sulfonamide", "sulfonamides", "sulfamethoxazole",
                   "cotrimoxazole", "sulfasalazine"),
    "NSAID": ("nsaid", "nsaids", "aspirin", "ibuprofen", "diclofenac", "naproxen",
              "ketorolac", "indomethacin", "aceclofenac"),
    "macrolide": ("macrolide", "macrolides", "erythromycin", "azithromycin", "clarithromycin"),
}
# Words that describe the form or the allergy, not the substance.
IGNORED = {"tab", "tablet", "cap", "capsule", "syp", "syrup", "inj", "injection",
           "mg", "mcg", "ml", "g", "iu", "units", "unit",
           "drug", "drugs", "allergy", "allergies", "allergic", "to", "and", "of", "the"}


def words(text):
    """Lower-case substance words, without forms, doses or filler."""
    found = re.findall(r"[a-z]+", str(text or "").lower().replace("co-", "co"))
    return {word for word in found if word not in IGNORED}


def families(text):
    present = words(text)
    return {name for name, members in FAMILIES.items() if present & set(members)}


def allergy_terms(text):
    """Separate entries of a free-text allergy field; 'none known' style entries dropped."""
    terms = []
    for term in re.split(r"[,;/\n]|\band\b", str(text or "")):
        term = term.strip(" .")
        if term and not re.search(r"\b(none|nil|nka|nkda|no known|n/?a)\b", term, re.I):
            terms.append(term)
    return terms


def warnings(medicine, allergies=(), current=(), draft=()):
    """
    allergies and current are (text, where it came from); draft is medicine names.
    Returns readable warnings, empty when nothing matched.
    """
    found = []
    name = words(medicine)
    if not name:
        return found
    for term, source in allergies:
        shared = families(medicine) & families(term)
        if name & words(term):
            found.append(f"Recorded allergy '{term}' ({source}) matches this medicine.")
        elif shared:
            found.append(f"Recorded allergy '{term}' ({source}) is in the same family: "
                         f"{', '.join(sorted(shared))}.")
    for other, source in current:
        if words(other) == name:
            found.append(f"The patient is already on {other} ({source}).")
    if any(words(other) == name for other in draft):
        found.append("This medicine is already in this prescription.")
    return list(dict.fromkeys(found))
