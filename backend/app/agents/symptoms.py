"""
Symptom-to-specialty workflow (LangGraph):

    screen -> emergency: stop with an urgent message
           -> classify -> add history -> recommend

Rules only, so every suggestion can be explained. It suggests who to see; it
never names a diagnosis.
"""
import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

EMERGENCY = (
    (r"chest (?:pain|pressure|tightness)|crushing pain", "chest pain"),
    (r"(?:can'?t|cannot|unable to|struggling to|difficulty|trouble) breath|short(?:ness)? of breath at rest|choking",
     "difficulty breathing"),
    (r"face (?:is )?droop|slurred speech|sudden (?:weakness|numbness|confusion|vision loss)|can'?t move (?:my|one)",
     "possible stroke signs"),
    (r"unconscious|passed out|unresponsive|seizure|convulsion", "loss of consciousness or seizure"),
    (r"(?:heavy|severe|uncontrolled) bleeding|vomiting blood|coughing up blood", "serious bleeding"),
    (r"swollen (?:tongue|throat|face)|throat (?:is )?closing|anaphyla", "severe allergic reaction"),
    (r"suicid|kill myself|end my life|hurt myself|self[- ]harm", "thoughts of self-harm"),
    (r"worst headache|stiff neck (?:and|with) fever", "severe sudden headache"),
    (r"overdose|poison", "possible poisoning"),
)
SPECIALTIES = {
    "CARDIOLOGIST": ("palpitation", "irregular heartbeat", "racing heart", "chest", "swollen ankles",
                     "swollen legs", "high blood pressure", "hypertension", "breathless", "fainting"),
    "DERMATOLOGIST": ("rash", "itch", "skin", "acne", "eczema", "mole", "hives", "psoriasis",
                      "hair loss", "nail"),
    "NEUROLOGIST": ("headache", "migraine", "dizz", "vertigo", "numb", "tingling", "tremor",
                    "memory", "weakness", "balance"),
    "ORTHOPEDIC SURGEON": ("joint", "knee", "back pain", "shoulder", "hip", "fracture", "sprain",
                           "bone", "ankle", "wrist", "neck pain", "stiff"),
    "PEDIATRICIAN": ("my child", "my baby", "infant", "toddler", "my son", "my daughter"),
    "GYNECOLOGIST": ("period", "menstrua", "pregnan", "pelvic", "vaginal", "menopaus"),
    "OPHTHALMOLOGIST": ("eye", "vision", "blurred", "blurry", "red eye", "double vision"),
    "ENT SPECIALIST": ("ear", "hearing", "sinus", "sore throat", "throat", "nose", "nasal",
                       "tinnitus", "hoarse", "tonsil"),
    "PSYCHIATRIST": ("anxi", "depress", "panic", "low mood", "insomnia", "can't sleep", "stress",
                     "mood", "hallucinat"),
    "PHYSICIAN": ("fever", "cough", "cold", "fatigue", "tired", "weight loss", "nausea", "vomit",
                  "diarr", "stomach", "thirst", "body ache", "weak", "appetite", "sugar"),
}
# Places on the body a patient can mark: name and the specialties each one points to.
PLACES = {
    "head": ("head", {"NEUROLOGIST": 1.0}), "face": ("face", {"DERMATOLOGIST": 0.5, "PHYSICIAN": 0.5}),
    "eye": ("eye", {"OPHTHALMOLOGIST": 1.5}), "ear": ("ear", {"ENT SPECIALIST": 1.5}),
    "nose": ("nose", {"ENT SPECIALIST": 1.5}), "mouth": ("mouth", {"ENT SPECIALIST": 0.5, "PHYSICIAN": 0.5}),
    "throat": ("throat", {"ENT SPECIALIST": 1.5}),
    "neck": ("back of the neck", {"ORTHOPEDIC SURGEON": 1.0}),
    "chest": ("chest", {"CARDIOLOGIST": 1.0, "PHYSICIAN": 0.5}),
    "upper_back": ("upper back", {"ORTHOPEDIC SURGEON": 1.0}),
    "abdomen": ("belly", {"PHYSICIAN": 1.5}), "lower_back": ("lower back", {"ORTHOPEDIC SURGEON": 1.5}),
    "pelvis": ("lower belly", {"PHYSICIAN": 1.0}),
    "shoulder": ("shoulder", {"ORTHOPEDIC SURGEON": 1.5}),
    "upper_arm": ("upper arm", {"ORTHOPEDIC SURGEON": 1.0}),
    "elbow": ("elbow", {"ORTHOPEDIC SURGEON": 1.5}), "forearm": ("forearm", {"ORTHOPEDIC SURGEON": 1.0}),
    "hand": ("hand", {"ORTHOPEDIC SURGEON": 1.0}), "hip": ("hip", {"ORTHOPEDIC SURGEON": 1.5}),
    "thigh": ("thigh", {"ORTHOPEDIC SURGEON": 1.0}), "knee": ("knee", {"ORTHOPEDIC SURGEON": 1.5}),
    "lower_leg": ("lower leg", {"ORTHOPEDIC SURGEON": 1.0}), "foot": ("foot", {"ORTHOPEDIC SURGEON": 1.0}),
}
HISTORY = {
    "CARDIOLOGIST": r"hypertens|heart|cardiac|cholesterol|angina|atrial",
    "NEUROLOGIST": r"migraine|epilep|stroke|neuropath|parkinson",
    "DERMATOLOGIST": r"eczema|psoriasis|dermatitis",
    "ORTHOPEDIC SURGEON": r"arthritis|osteopor|fracture",
    "PSYCHIATRIST": r"depress|anxiety|bipolar",
    "OPHTHALMOLOGIST": r"glaucoma|cataract|retinopath|diabet",
    "ENT SPECIALIST": r"sinusitis|hearing loss|tonsil",
    "PHYSICIAN": r"diabet|asthma|thyroid|anaemi|anemi",
}


class State(TypedDict, total=False):
    symptoms: str
    age: int | None
    history: list  # [(text, source)]
    places: list  # [{region, side, severity}]
    red_flags: list
    scores: dict
    result: dict


def red_flags(text):
    return [label for pattern, label in EMERGENCY
            if any(not re.search(r"\b(?:no|not|without|denies|deny)\s+(?:any\s+)?$",
                                 text[:m.start()], re.I)
                   for m in re.finditer(pattern, text, re.I))]


def place_name(place):
    side = {"LEFT": "left ", "RIGHT": "right "}.get(place.get("side"), "")
    return side + PLACES[place["region"]][0]


def screen(state):
    flags = red_flags(state["symptoms"])
    # Marking the chest as severe says the same as writing "chest pain".
    if "chest pain" not in flags and any(
            p["region"] == "chest" and p["severity"] == "SEVERE" for p in state.get("places", [])):
        flags.append("chest pain")
    return {"red_flags": flags}


def emergency(state):
    return {"result": {
        "emergency": True, "red_flags": state["red_flags"], "recommendations": [],
        "message": "Your description includes signs that can need emergency care. Call your local "
                   "emergency number or go to the nearest emergency department now."}}


def classify(state):
    text, scores = state["symptoms"].lower(), {}
    for specialty, words in SPECIALTIES.items():
        matched = [w for w in words if re.search(rf"\b{re.escape(w)}", text)]
        if matched:
            scores[specialty] = {"score": float(len(matched)), "matched": matched, "history": []}
    for place in state.get("places", []):
        for specialty, weight in PLACES[place["region"]][1].items():
            entry = scores.setdefault(specialty, {"score": 0.0, "matched": [], "history": []})
            entry["score"] += weight
            entry.setdefault("places", []).append(place_name(place))
    if state.get("age") is not None and state["age"] < 16:
        entry = scores.setdefault("PEDIATRICIAN", {"score": 0.0, "matched": [], "history": []})
        entry["score"] += 2
        entry["history"].append("The patient is under 16")
    return {"scores": scores}


def add_history(state):
    scores = state["scores"]
    for specialty, pattern in HISTORY.items():
        related = [f"{text} ({source})" for text, source in state.get("history", [])
                   if re.search(pattern, text, re.I)]
        # History strengthens a match; on its own it is not a reason for a referral.
        if related and specialty in scores:
            scores[specialty]["score"] += 0.5
            scores[specialty]["history"] += related[:3]
    return {"scores": scores}


def recommend(state):
    ranked = sorted(state["scores"].items(), key=lambda i: -i[1]["score"])[:3]
    total = sum(entry["score"] for _, entry in ranked) or 1
    options = []
    for specialty, entry in ranked:
        parts = []
        if entry["matched"]:
            parts.append("You described: " + ", ".join(entry["matched"]))
        if entry.get("places"):
            parts.append("You marked: " + ", ".join(entry["places"]))
        if entry["history"]:
            parts.append("From the record: " + "; ".join(entry["history"]))
        share = entry["score"] / total
        options.append({"specialty": specialty, "rationale": ". ".join(parts) + ".",
                        "match": round(share, 2),
                        "strength": "STRONG" if entry["score"] >= 2 and share >= 0.5
                        else "MODERATE" if entry["score"] >= 1.5 or share >= 0.5 else "WEAK"})
    if not options:
        options = [{"specialty": "PHYSICIAN", "match": 0.0, "strength": "WEAK", "rationale":
                    "Nothing matched one specialty, so a general physician is the place to start."}]
    return {"result": {"emergency": False, "red_flags": [], "recommendations": options,
                       "message": "This suggests who to see. It is not a diagnosis; a clinician "
                                  "decides what is wrong and what to do."}}


def _build():
    graph = StateGraph(State)
    for name, step in (("screen", screen), ("emergency", emergency), ("classify", classify),
                       ("add_history", add_history), ("recommend", recommend)):
        graph.add_node(name, step)
    graph.add_edge(START, "screen")
    graph.add_conditional_edges("screen", lambda s: "emergency" if s["red_flags"] else "classify",
                                ["emergency", "classify"])
    graph.add_edge("classify", "add_history")
    graph.add_edge("add_history", "recommend")
    graph.add_edge("emergency", END)
    graph.add_edge("recommend", END)
    return graph.compile()


workflow = _build()


def analyze(symptoms, age=None, history=(), places=()):
    return workflow.invoke({"symptoms": symptoms, "age": age, "history": list(history),
                            "places": list(places)})["result"]
