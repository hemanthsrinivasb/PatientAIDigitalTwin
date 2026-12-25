import json
import torch

from pathlib import Path
from transformers import AutoTokenizer, AutoModelForCausalLM


# =====================================
# MODEL PATH CONFIGURATION
# =====================================

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = BASE_DIR / "data" / "model" / "Model"

print("Model path:", MODEL_PATH)


# =====================================
# DEVICE CONFIGURATION
# =====================================

device = "cuda" if torch.cuda.is_available() else "cpu"

print("Device:", device)


# =====================================
# LOAD TOKENIZER
# =====================================

tokenizer = AutoTokenizer.from_pretrained(
    str(MODEL_PATH),
    local_files_only=True
)


# =====================================
# LOAD NUEXTRACT MODEL
# =====================================

model = AutoModelForCausalLM.from_pretrained(
    str(MODEL_PATH),
    local_files_only=True,
    torch_dtype=torch.float32
)

model = model.to(device)
model.eval()

print("NuExtract 1.5 Tiny loaded successfully!")


# =====================================
# MEDICAL TEXT
# =====================================

medical_text = """
Mr. Rajesh Kumar Reddy, aged 54 years, was
admitted to Sri Sai Multispeciality Hospital
on 13 February 2025.

He complained of severe weakness, vomiting,
breathlessness and confusion.

His blood pressure was 86/54 mmHg,
heart rate was 124 beats per minute,
and oxygen saturation was 88%.

Laboratory investigations showed blood
glucose of 486 mg/dL, HbA1c of 12.8%,
creatinine of 3.8 mg/dL and potassium
of 6.1 mmol/L.

The physician suspected diabetic ketoacidosis,
sepsis and acute kidney injury.

The patient received intravenous fluids,
insulin infusion and antibiotics.
"""


# =====================================
# JSON EXTRACTION TEMPLATE
# =====================================

template = {
    "patient_name": "",
    "age": "",
    "hospital": "",
    "admission_date": "",
    "symptoms": [],
    "vitals": {
        "blood_pressure": "",
        "heart_rate": "",
        "oxygen_saturation": ""
    },
    "laboratory_results": {
        "blood_glucose": "",
        "hba1c": "",
        "creatinine": "",
        "potassium": ""
    },
    "suspected_diagnoses": [],
    "treatments": []
}


# =====================================
# PREPARE PROMPT
# =====================================

prompt = f"""<|input|>
### Template:
{json.dumps(template, indent=4)}

### Text:
{medical_text}

<|output|>"""


# =====================================
# TOKENIZATION
# =====================================

inputs = tokenizer(
    prompt,
    return_tensors="pt",
    truncation=True,
    max_length=4096
)

inputs = {
    key: value.to(device)
    for key, value in inputs.items()
}


# =====================================
# MODEL INFERENCE
# =====================================

with torch.inference_mode():

    outputs = model.generate(
        **inputs,
        max_new_tokens=512,
        do_sample=False,
        pad_token_id=tokenizer.eos_token_id
    )


# =====================================
# EXTRACT GENERATED TEXT
# =====================================

input_length = inputs["input_ids"].shape[1]

generated_tokens = outputs[0][input_length:]

result = tokenizer.decode(
    generated_tokens,
    skip_special_tokens=True
).strip()


# =====================================
# PRINT OUTPUT
# =====================================

print("\nEXTRACTED JSON:\n")

try:
    parsed = json.loads(result)
    print(json.dumps(parsed, indent=4))

except json.JSONDecodeError:
    print(result)