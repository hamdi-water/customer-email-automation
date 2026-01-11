from config.settings import HF_LLM_MODEL, HF_TOKEN           # <-- import ajouté
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch

MODEL = AutoModelForCausalLM.from_pretrained(
    HF_LLM_MODEL,  device_map="auto",token=HF_TOKEN,trust_remote_code=True
)
TOKENIZER = AutoTokenizer.from_pretrained(HF_LLM_MODEL)

def generate_structured_data(text: str, fields: list) -> dict:
    prompt = (
        f"Extract the following fields as JSON: {fields}\n\n"
        f"Email content:\n{text}\n\nJSON:"
    )
    inputs = TOKENIZER(prompt, return_tensors="pt").to(MODEL.device)
    out = MODEL.generate(**inputs, max_new_tokens=256)
    decoded = TOKENIZER.decode(out[0], skip_special_tokens=True)
    # simple parsing JSON
    try:
        import json
        return json.loads(decoded.strip().split("```")[-1])
    except:
        return {}
