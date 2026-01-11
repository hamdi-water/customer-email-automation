import os
from pathlib import Path
import random
import spacy
from spacy.language import Language
from spacy.tokens import DocBin, Span
from spacy.training import Example
from spacy.util import filter_spans, minibatch, compounding
from rapidfuzz import process

# === 1) Labels ===
LABELS = [
    "CLIENT_NAME","COMPANY","SALES_ORDER","QUOTATION","DELIVERY_NOTE","SALES_INVOICE",
    "PURCHASE_ORDER","STOCK_ENTRY","PAYMENT_ENTRY","MATERIAL_REQUEST","JOURNAL_ENTRY","ISSUE",
    "ORDER_REF","ORDER_DATE","DELIVERY_DATE","INVOICE_DATE","DATE",
    "SHIPPING_ADDRESS","BILLING_ADDRESS","ITEM_CODE","ITEM_NAME","QUANTITY",
    "MONEY","TOTAL","TAX","PAYMENT_TERMS","EMAIL","PHONE_NUMBER"
]
# === Liste de tous les matériaux ===
materials = [
    "Acier", "Aluminium", "Cuivre", "Inox", "Laiton", "Zinc", "Plomb", "Fer",
    "Métal", "Plastique", "Bois", "Verre", "Titane", "Étain", "Graphite",
    "Bronze", "Nylon", "PVC", "Silicone", "Caoutchouc", "Céramique", "Béton",
    "Composite", "Polypropylène", "Acrylique", "Polycarbonate", "Bambou",
    "Porcelaine", "Époxy", "Bakélite", "Magnésium", "Tungstène", "Carbon",
    "Ivoire", "Corail", "Kevlar"
]

# === 2) Raw annotated examples ===
# (exhaustive list of your example texts and annotations)
RAW_EXAMPLES = [
    (
        "Commande SO-12345 reçue le 10 avril 2025, livraison attendue le 20-04-2025. "
        "Client : ACME Corp (client@acme.fr), paiement sous 30 jours, total 1200 EUR, TVA 19.6%.",
        {
            "ORDER_REF":     ["SO-12345"],
            "ORDER_DATE":    ["10 avril 2025"],
            "DELIVERY_DATE": ["20-04-2025"],
            "CLIENT_NAME":   ["ACME Corp"],
            "EMAIL":         ["client@acme.fr"],
            "PAYMENT_TERMS": ["paiement sous 30 jours"],
            "TOTAL":         ["1200 EUR"],
            "TAX":           ["19.6%"],
        }
    ),
    (
        "Devis SAL-QTN-2025-00002 établi le 05/04/2025. Adresse facturation : "
        "10 avenue des Champs-Élysées, Paris.",
        {
            "ORDER_REF":       ["SAL-QTN-2025-00002"],
            "INVOICE_DATE":    ["05/04/2025"],
            "BILLING_ADDRESS": ["10 avenue des Champs-Élysées, Paris"],
        }
    ),
    (
        "Bon de livraison SAL-ORD-2025-54321 généré le 2025-06-12. "
        "Contact : +216 71 234 567.",
        {
            "ORDER_REF":    ["SAL-ORD-2025-54321"],
            "ORDER_DATE":   ["2025-06-12"],
            "PHONE_NUMBER": ["+216 71 234 567"],
        }
    ),
    (
        "Facture SAL-INV-2025-98765 datée du 2025/07/01, paiement sous 45 jours, TVA : 18%.",
        {
            "ORDER_REF":     ["SAL-INV-2025-98765"],
            "INVOICE_DATE":  ["2025/07/01"],
            "PAYMENT_TERMS": ["paiement sous 45 jours"],
            "TAX":           ["18"],
        }
    ),
    (
        "Bon de commande PO-98765 reçu le 15-06-2025, total 5000 TND.",
        {
            "ORDER_REF": ["PO-98765"],
            "ORDER_DATE":["15-06-2025"],
            "TOTAL":     ["5000 TND"],
        }
    ),
    (
        "Entrée de stock SE-000123 effectuée le 20/07/2025 dans l'entrepôt central.",
        {
            "ORDER_REF": ["SE-000123"],
            "ORDER_DATE":["20/07/2025"],
        }
    ),
    (
        "Règlement PE-2025-11111 effectué le 22 juillet 2025, montant 250.50 EUR.",
        {
            "ORDER_REF": ["PE-2025-11111"],
            "ORDER_DATE":["22 juillet 2025"],
            "MONEY":     ["250.50 EUR"],
        }
    ),
    (
        "Requête MR-2025-22222 soumise le 25.07.2025 par BetaTech SAS.",
        {
            "ORDER_REF": ["MR-2025-22222"],
            "ORDER_DATE":["25.07.2025"],
            "COMPANY":   ["BetaTech SAS"],
        }
    ),
    (
        "Écriture comptable JE-2025-33333 validée le 30-07-2025 par le service finance.",
        {
            "ORDER_REF": ["JE-2025-33333"],
            "ORDER_DATE":["30-07-2025"],
        }
    ),
    (
        "Issue IS-2025-44444 créée le 01-08-2025 concernant la commande SO-12345.",
        {
            "ORDER_REF":   ["IS-2025-44444", "SO-12345"],
            "ORDER_DATE":  ["01-08-2025"],
        }
    ),
    (
        "Assistance : 01.23.45.67.89 / +216 71 234 567 / 00216 98 765 432",
        {
            "PHONE_NUMBER": ["01.23.45.67.89", "+216 71 234 567", "00216 98 765 432"],
        }
    ),
    (
        "Expédier à : 123 rue de la République, 1000 Tunis. Email : service@exemple.tn",
        {
            "SHIPPING_ADDRESS": ["123 rue de la République, 1000 Tunis"],
            "EMAIL":            ["service@exemple.tn"],
        }
    ),
    (
        "Paiement sous 45 jours, total 3500 TND, TVA : 18%",
        {
            "PAYMENT_TERMS": ["Paiement sous 45 jours"],
            "TOTAL":         ["3500 TND"],
            "TAX":           ["18"],
        }
    ),
    (
        "Réf : PIN-BE15 – Boîte de 100 pins Béton, Quantité 1 boîte, Prix 60.0 EUR.",
        {
            "ITEM_CODE": ["PIN-BE15"],
            "ITEM_NAME": ["Boîte de 100 pins Béton"],
            "QUANTITY":  ["1 boîte"],
            "MONEY":     ["60.0 EUR"],
        }
    ),
    # Variantes “Boîte de 100 pins <Matériau>”
    *[
        (
            f"ARTICLE {code} : Boîte de 100 pins {mat}, Qté 100 pcs, Tarif {price} EUR",
            {
                "ITEM_CODE": [code],
                "ITEM_NAME": [f"Boîte de 100 pins {mat}"],
                "QUANTITY":  ["100 pcs"],
                "MONEY":     [f"{price} EUR"],
            }
        )
        for code, mat, _, price in [
            ("PIN-AC123","Acier",1,55.0),   ("PIN-AL456","Aluminium",1,52.5),
            ("PIN-CU789","Cuivre",1,58.0), ("PIN-IN321","Inox",1,62.0),
            ("PIN-LA654","Laiton",1,57.0), ("PIN-ZI111","Zinc",1,54.0),
            ("PIN-ET222","Étain",1,56.0),  ("PIN-GR333","Graphite",1,59.0),
            ("PIN-NY444","Nylon",1,53.0),  ("PIN-PVC555","PVC",1,51.0),
            ("PIN-SI666","Silicone",1,60.0),("PIN-CA777","Caoutchouc",1,65.0),
            ("PIN-CE888","Céramique",1,70.0),("PIN-BM999","Bambou",1,45.0),
            ("PIN-BOI000","Bois",1,48.0),   ("PIN-VER111","Verre",1,50.0),
            ("PIN-POR222","Porcelaine",1,68.0),("PIN-EPX333","Époxy",1,54.0),
            ("PIN-BKL444","Bakélite",1,62.0),("PIN-MGZ555","Magnésium",1,75.0),
            ("PIN-TNG666","Tungstène",1,85.0),("PIN-CBN777","Carbon",1,65.0),
            ("PIN-IVO888","Ivoire",1,95.0),  ("PIN-COR999","Corail",1,90.0),
            ("PIN-KVL000","Kevlar",1,120.0),
        ]
    ],
    (
        "Dates : 1 janvier 2025, 01/01/2025, 01-01-2025, 2025/01/01, 2025-01-01, Janvier 1, 2025",
        {
            "DATE": [
                "1 janvier 2025", "01/01/2025", "01-01-2025",
                "2025/01/01", "2025-01-01", "Janvier 1, 2025"
            ]
        }
    ),
    # --- Positive cases ---
    (
        "Commande SO-12345 reçue le 10 avril 2025, livraison attendue le 20-04-2025. "
        "Client : ACME Corp (client@acme.fr), paiement sous 30 jours, total 1200 EUR, TVA 19.6%.",
        {"ORDER_REF":["SO-12345"],"ORDER_DATE":["10 avril 2025"],"DELIVERY_DATE":["20-04-2025"],
         "CLIENT_NAME":["ACME Corp"],"EMAIL":["client@acme.fr"],"PAYMENT_TERMS":["paiement sous 30 jours"],
         "TOTAL":["1200 EUR"],"TAX":["19.6%"]}
    ),
    # ... other existing examples ...
    # --- Negative cases: texts without any target entities ---
    ("Ceci est un texte sans aucun numéro de commande, date, ou montant.", {}),
    ("Bonjour, comment ça va aujourd'hui ?", {})
]

# === 3) Rule-based & regex patterns ===
rule_patterns = [
    {"label": "CLIENT_NAME", "pattern": [{"TEXT": {"REGEX": r"\b[A-Z][\w '&.-]{2,}\b"}}]},
    {"label": "COMPANY", "pattern": [{"TEXT": {"REGEX": r"\b[A-Z][\w '&.-]+(?:\s+(?:Ltd\.?|SARL|SAR|SAS|EURL))\b"}}]},
    {"label": "SALES_ORDER", "pattern": [{"TEXT": {"REGEX": r"\bSO[- ]?\d+\b"}}]},
    {"label": "QUOTATION", "pattern": [{"TEXT": {"REGEX": r"\bSAL[- ]?QTN[- ]?\d{4}[- ]?\d+\b"}}]},
    {"label": "DELIVERY_NOTE", "pattern": [{"TEXT": {"REGEX": r"\bSAL[- ]?ORD[- ]?\d{4}[- ]?\d+\b"}}]},
    {"label": "SALES_INVOICE", "pattern": [{"TEXT": {"REGEX": r"\bSAL[- ]?INV[- ]?\d{4}[- ]?\d+\b"}}]},
    {"label": "PURCHASE_ORDER", "pattern": [{"TEXT": {"REGEX": r"\bPO[- ]?\d+\b"}}]},
    {"label": "STOCK_ENTRY", "pattern": [{"TEXT": {"REGEX": r"\bSE[- ]?\d+\b"}}]},
    {"label": "PAYMENT_ENTRY", "pattern": [{"TEXT": {"REGEX": r"\bPE[- ]?\d{4}[- ]?\d+\b"}}]},
    {"label": "MATERIAL_REQUEST", "pattern": [{"TEXT": {"REGEX": r"\bMR[- ]?\d{4}[- ]?\d+\b"}}]},
    {"label": "JOURNAL_ENTRY", "pattern": [{"TEXT": {"REGEX": r"\bJE[- ]?\d{4}[- ]?\d+\b"}}]},
    {"label": "ISSUE", "pattern": [{"TEXT": {"REGEX": r"\bIS[- ]?\d{4}[- ]?\d+\b"}}]},
    {"label": "ORDER_REF", "pattern": [{"TEXT": {"REGEX": r"\b(?:SO|PO|SAL[- ]?QTN|SAL[- ]?ORD|SAL[- ]?INV|SE|PE|MR|JE|IS)[- ]?\d+(?:[- ]?\d+)?\b"}}]},
    {"label": "ORDER_DATE", "pattern": [{"TEXT": {"REGEX": r"\b(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|(?:0?[1-9]|[12]\d|3[01])\s+(?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\s+\d{4})\b"}}]},
    {"label": "DELIVERY_DATE", "pattern": [{"TEXT": {"REGEX": r"\b(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|(?:0?[1-9]|[12]\d|3[01])\s+(?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\s+\d{4})\b"}}]},
    {"label": "INVOICE_DATE", "pattern": [{"TEXT": {"REGEX": r"\b(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|(?:0?[1-9]|[12]\d|3[01])\s+(?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\s+\d{4})\b"}}]},
    {"label": "DATE", "pattern": [{"TEXT": {"REGEX": r"\b(?:(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})|(?:(?:0?[1-9]|[12]\d|3[01])\s+(?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\s+\d{4}))\b"}}]},

    # Adresses enrichies avec support code postal et ville
    {"label": "SHIPPING_ADDRESS", "pattern": [{"TEXT": {"REGEX": r"\d{1,4}\s+(?:rue|avenue|cité|bd|impasse)?\.?\s*[\wéèàêâûç'-]+(?:\s+[\wéèàêâûç'-]+)*[,.]?\s*(?:\d{4,5})?\s*[\wéèàêâûç'-]*"}}]},
    {"label": "BILLING_ADDRESS", "pattern": [{"TEXT": {"REGEX": r"\d{1,4}\s+(?:rue|avenue|cité|bd|impasse)?\.?\s*[\wéèàêâûç'-]+(?:\s+[\wéèàêâûç'-]+)*[,.]?\s*(?:\d{4,5})?\s*[\wéèàêâûç'-]*"}}]},

    {"label": "ITEM_CODE", "pattern": [{"TEXT": {"REGEX": r"\bPIN-[A-Z0-9]{3,}\b"}}]},
    {"label": "ITEM_NAME", "pattern": [{"TEXT": {"REGEX": r"\bBoîte\s+de\s+\d+\s+pins\s+[\wéèàû'-]+\b"}}]},
    {"label": "QUANTITY", "pattern": [{"TEXT": {"REGEX": r"\b\d+\s*(?:pcs|pièces|boîtes?)\b"}}]},
    {"label": "MONEY", "pattern": [{"TEXT": {"REGEX": r"\b\d+(?:[.,]\d+)?\s*(?:EUR|TND|USD|€|\$|DT)\b"}}]},
    {"label": "TOTAL", "pattern": [
        {"TEXT": {"REGEX": r"(?i)\btotal\b"}},
        {"TEXT": {"REGEX": r"\d+(?:[.,]\d+)?\s*(?:EUR|TND|USD|€|\$|DT)"}}
    ]},
    {"label": "TAX", "pattern": [{"TEXT": {"REGEX": r"\b\d{1,2}(?:[.,]\d+)?\s*%?\b"}}]},
    {"label": "PAYMENT_TERMS", "pattern": [{"TEXT": {"REGEX": r"(?i)\bpaiement\s+sous\s+\d+\s+jours\b"}}]},
    {"label": "EMAIL", "pattern": [{"TEXT": {"REGEX": r"\b[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}\b"}}]},
    {"label": "PHONE_NUMBER", "pattern": [{"TEXT": {"REGEX": r"(?:(?:\+|00)\d{1,3})?[ .]?\(?\d{1,4}\)?(?:[ .]?\d{2,4}){2,4}"}}]}
]


# === 4) Client Gazetteer ===
CLIENTS = [
    "Grant Plastics Ltd","West View Software Ltd.","Palmer Productions Ltd",
    "AlphaTech SARL","BetaCom Services","GammaBuild",
    "DeltaConsulting","EpsilonMedia"
]

# 5) Création du pipeline spaCy
# --- 2) Construction du pipeline ---
nlp = spacy.load("fr_core_news_sm")

# 2.1 EntityRuler AVANT l'entraînement
ruler = nlp.add_pipe("entity_ruler", before="ner", config={"overwrite_ents": True})
ruler.add_patterns(rule_patterns)

# 2.2 Fuzzy gazetteer (nécessite parser pour noun_chunks)
@Language.component("fuzzy_gazetteer")
def fuzzy_gazetteer(doc):
    ents = list(doc.ents)
    for span in doc.noun_chunks:
        match = process.extractOne(span.text, CLIENTS, score_cutoff=75)
        if match:
            ents.append(Span(doc, span.start, span.end, label="CLIENT_NAME"))
    doc.ents = filter_spans(ents)
    return doc

nlp.add_pipe("fuzzy_gazetteer", after="entity_ruler")

# 2.3 Transformer + réutilisation du NER existant
nlp.add_pipe("transformer", config={
    "model": {
        "@architectures": "spacy-transformers.TransformerModel.v3",
        "name": "camembert-base"
    },
    "max_batch_items": 4096,
    "set_extra_annotations": {
        "@annotation_setters": "spacy-transformers.null_annotation_setter.v1"
    }
})
ner = nlp.get_pipe("ner")
for lbl in LABELS:
    ner.add_label(lbl)

# --- 3) Préparation et entraînement ---
train_db = DocBin()
for text, annots in RAW_EXAMPLES:
    doc = nlp.make_doc(text)
    spans = []
    for label, snippets in annots.items():
        for snip in snippets:
            start = text.find(snip)
            if start < 0:
                continue
            span = doc.char_span(start, start+len(snip), label=label)
            if span:
                spans.append(span)
    doc.ents = filter_spans(spans)
    train_db.add(doc)
train_db.to_disk("train.spacy")

docs = DocBin().from_disk("train.spacy").get_docs(nlp.vocab)
examples = [Example.from_dict(doc, {"entities": [(e.start_char, e.end_char, e.label_) for e in doc.ents]})
            for doc in docs]
optimizer = nlp.initialize(lambda: examples)
for ep in range(20):
    random.shuffle(examples)
    losses = {}
    for batch in minibatch(examples, size=compounding(4, 32, 1.001)):
        nlp.update(batch, sgd=optimizer, drop=0.2, losses=losses)
    print(f"Epoch {ep+1}: {losses}")

# --- 4) Sauvegarde du modèle et des patterns ---
out_dir = Path("models/ner_model")
out_dir.mkdir(parents=True, exist_ok=True)
nlp.to_disk(out_dir)  
ruler.to_disk(out_dir / "ruler_patterns.jsonl")
print("Model and patterns saved to", out_dir)

# --- 5) Test & rechargement des patterns ---
if __name__ == "__main__":
    nlp_test = spacy.load(out_dir)
    ruler_test = nlp_test.get_pipe("entity_ruler")
    ruler_test.from_disk(out_dir / "ruler_patterns.jsonl")
    print("Patterns loaded:", len(ruler_test.patterns))

    tests = [
        "Commande SO-12345 reçue le 10 avril 2025, client : ACME Corp.",
        "Livraison pour SAL-ORD-2025-54321 prévue le 15 mai 2025.",
        "Adresse de facturation : 10 avenue des Champs-Élysées, Paris. Email : demo@exemple.com",
        "Total de la facture : 340 EUR, paiement sous 30 jours."
        "Bon de livraison SAL-ORD-2025-54321 généré le 2025-06-12. "
        "Contact : +216 71 234 567."
        "Commande SO-12345 reçue le 10 avril 2025, livraison souhaitée avant le 20 avril 2025."
        " Client : ACME Corp (contact@acme.com), paiement sous 30 jours, total 1200 EUR, TVA 19.6%.",
        "Livraison prévue le 15 mai 2025 pour SAL-ORD-2025-54321."
        " Article: Boîte de 50 pins Aluminium, Quantité: 50 pcs, Prix: 250.00 EUR",
        "Devis SAL-QTN-2025-00002 établi le 05-04-2025."
        " À expédier à 25 rue Dupont, Lyon. Email facturation: facturation@demo.com",
        "Nous proposons 3 x ABC-123 et 2 x XYZ-456, total 4500 USD, paiement sous 15 jours.",
        "Référence: PIN-SERV. Service d'installation de pins inclus."
        " Date de réception: 12 juin 2025, Contact: install@services.com",
        "PIN-STOCK0 – Boîte vide (test rupture), Quantité: 0 pcs, Prix: 0 EUR",
        "Client: BetaTech SAS, Référence SO-99999, reçu 01 février 2025,"
        " Boîte de 100 pins Béton, 100 pcs, 5000 TND, TVA 18%.",
        "Facturation à 30 jours. Adresse facturation: 10 avenue des Champs-Élysées, Paris."
        " Total: 340 EUR, TVA 20%.",
        "Commande SO-77777 pour Jean Dupont reçue le 03 mars 2025."
        " Livraison prévue le 10 mars 2025.",
        "Devis SAL-INV-2025-12345 émis le 12/04/2025. Client: Société Générale SA, Email: contact@sg.fr",
        "Commande SO-88888 réceptionnée le 05 mai 2025. Client: O'Neill-Industries EURL (sales@oneill.com)",
        "Référence: SO-99900, Client: Île-de-France Céramique SAS. Livraison: 20/06/2025.",
        "ACME Corp a passé la commande SO-55555. Réception: 01 juin 2025.",
        "Bonjour, je suis Marie-Claude Bernard et je souhaite un devis pour 10 pcs."    ]
    for txt in tests:
        doc = nlp_test(txt)
        print(f"\nTexte: {txt}")
        for ent in doc.ents:
            print(f"  - {ent.text} ({ent.label_})")
