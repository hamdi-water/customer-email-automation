from modules.integrations.erpnext_connector import extract_all_data
from modules.llm_engine.hf_llm import generate_structured_data

def hybrid_extract(body_text: str) -> dict:
    extraction = extract_all_data(body_text)
    sd = extraction['structured_data']
    content = extraction['content']

    # repérer champs manquants
    missing = [k for k in ('order_ref','items','order_date') if k not in sd]
    if missing:
        # appelle un LLM libre pour compléter
        llm_sd = generate_structured_data(content, missing)
        sd.update(llm_sd)

    return {'content': content, 'structured_data': sd}
