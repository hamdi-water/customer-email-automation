import re, spacy
from spacy.pipeline import EntityRuler

materials = [
    "Acier","Aluminium","Cuivre","Inox","Laiton","Titane","Zinc","Étain","Graphite",
    "Bronze","Nylon","PVC","Silicone","Caoutchouc","Céramique","Béton","Composite",
    "Polypropylène","Acrylique","Polycarbonate","Bambou","Bois","Verre","Porcelaine",
    "Époxy","Bakélite","Magnésium","Tungstène","Carbon","Ivoire","Corail","Kevlar",
    "SpécialA","SpécialB","SpécialC","SpécialD","SpécialE","SpécialF","SpécialG","SpécialH",
    "SpécialI","SpécialJ","SpécialK","SpécialL","SpécialM","SpécialN","SpécialO","SpécialP",
    "SpécialQ","SpécialR","Métal","Service d'installation de pins","Boîte vide (test rupture)",
    "Ancien modèle désactivé"
]

CLIENTS = [
    "Grant Plastics Ltd","West View Software Ltd.","Palmer Productions Ltd",
    "AlphaTech SARL","BetaCom Services","GammaBuild","DeltaConsulting","EpsilonMedia"
]

DOC_TYPES = [
    "Sales Order","Quotation","Delivery Note","Sales Invoice","Purchase Order",
    "Purchase Receipt","Supplier Quotation","Purchase Invoice","Material Request",
    "Stock Entry","Stock Reconciliation","Payment Entry","Journal Entry","Work Order",
    "BOM","Issue"
]

nlp = spacy.load("fr_core_news_sm", disable=["ner","textcat"])
patterns = [
    # Doctype multi‑token
    {"id":"doctype_sales_order","label":"doctype","pattern":[{"LOWER":"sales"},{"LOWER":"order"}]},
    {"id":"doctype_quotation","label":"doctype","pattern":[{"LOWER":"quotation"}]},
    {"id":"doctype_delivery_note","label":"doctype","pattern":[{"LOWER":"delivery"},{"LOWER":"note"}]},
    {"id":"doctype_sales_invoice","label":"doctype","pattern":[{"LOWER":"sales"},{"LOWER":"invoice"}]},
    {"id":"doctype_purchase_order","label":"doctype","pattern":[{"LOWER":"purchase"},{"LOWER":"order"}]},
    {"id":"doctype_purchase_receipt","label":"doctype","pattern":[{"LOWER":"purchase"},{"LOWER":"receipt"}]},
    {"id":"doctype_supplier_quotation","label":"doctype","pattern":[{"LOWER":"supplier"},{"LOWER":"quotation"}]},
    {"id":"doctype_purchase_invoice","label":"doctype","pattern":[{"LOWER":"purchase"},{"LOWER":"invoice"}]},
    {"id":"doctype_material_request","label":"doctype","pattern":[{"LOWER":"material"},{"LOWER":"request"}]},
    {"id":"doctype_stock_entry","label":"doctype","pattern":[{"LOWER":"stock"},{"LOWER":"entry"}]},
    {"id":"doctype_stock_reconciliation","label":"doctype","pattern":[{"LOWER":"stock"},{"LOWER":"reconciliation"}]},
    {"id":"doctype_payment_entry","label":"doctype","pattern":[{"LOWER":"payment"},{"LOWER":"entry"}]},
    {"id":"doctype_journal_entry","label":"doctype","pattern":[{"LOWER":"journal"},{"LOWER":"entry"}]},
    {"id":"doctype_work_order","label":"doctype","pattern":[{"LOWER":"work"},{"LOWER":"order"}]},
    {"id":"doctype_bom","label":"doctype","pattern":[{"LOWER":"bom"}]},
    {"id":"doctype_issue","label":"doctype","pattern":[{"LOWER":"issue"}]},

    # order_ref (autorise un tiret OU un deux‑points avant l’année)
    {"id":"order_ref","label":"order_ref","pattern":[
        {"TEXT":{"REGEX":"^(?i)(?:SAL[-–]?ORD|PO|SAL[-–]?QTN|ACC[-–]?SINV|MAT[-–]?DN|PR[-–]?RECEIPT)[-:]?\\d{4}-\\d{5}$"}}
    ]},

    # order_date : Date commande : 02/05/2025
    {"id":"order_date","label":"order_date","pattern":[
        {"LOWER":"date"},{"LOWER":"commande"},{"TEXT":{"REGEX":"^commande:$"}}, # on accepte "commande:"
        {"TEXT":{"REGEX":"^\\d{1,2}[./-]\\d{1,2}[./-]\\d{4}$"}}
    ]},

    # delivery_date : Livraison prévue : 20 juin 2025
    {"id":"delivery_date","label":"delivery_date","pattern":[
        {"LOWER":"livraison"},{"TEXT":{"REGEX":"^prévue:$"}}, # accepte "prévue:"
        {"TEXT":{"REGEX":"^\\d{1,2}$"}},{"LOWER":{"IN":["janvier","février","mars","avril","mai","juin","juillet","août","septembre","octobre","novembre","décembre"]}},{"TEXT":{"REGEX":"^\\d{4}$"}}
    ]},

    # invoice_date : Date facture : 10/05/2025
    {"id":"invoice_date","label":"invoice_date","pattern":[
        {"LOWER":"date"},{"TEXT":{"REGEX":"^(?i)(facture|émise):$"}}, # accepte "facture:" ou "émise:"
        {"TEXT":{"REGEX":"^\\d{1,2}[./-]\\d{1,2}[./-]\\d{4}$"}}
    ]},

    # item_line en trois tokens : chiffre / "x" / PIN‑XXXX
    {"id":"item_line","label":"item_line","pattern":[
        {"TEXT":{"REGEX":"^\\d+$"}},{"LOWER":"x"},{"TEXT":{"REGEX":"^PIN[-–][A-Z0-9]+$"}}
    ]},

    # item_code : PIN-AC1, PIN-CU2, …
    {"id":"item_code","label":"item_code","pattern":[
        {"TEXT":{"REGEX":"^PIN[-–][A-Z0-9]+$"}}
    ]},

    # item_name : Boîte de 100 pins Acier (avec matériau parmi la liste)
    {"id":"item_name","label":"item_name","pattern":[
        {"LOWER":"boîte"},{"LOWER":"de"},{"TEXT":{"REGEX":"^100$"}},{"LOWER":"pins"},{"TEXT":{"REGEX":"^(" + "|".join(re.escape(m) for m in materials) + ")$"}}
    ]},

    # qty : 1, 2, 3, …
    {"id":"qty","label":"qty","pattern":[
        {"TEXT":{"REGEX":"^\\d+$"}}
    ]},

    # rate : "15,50 EUR/unité" ou "20,00 USD/pcs" (matcher en un seul token)
    {"id":"rate","label":"rate","pattern":[
        {"TEXT":{"REGEX":"^\\d+(?:[.,]\\d{1,2})\\s*(?:TND|EUR|USD)?/\\s*(?:unité|unités|pcs|nos)$"}}
    ]},

    # stock_uom : unité, unités, pcs, Nos (dans le même token que rate si slash)
    {"id":"stock_uom","label":"stock_uom","pattern":[
        {"TEXT":{"REGEX":".*/(unité|unités|pcs|nos)$"}}
    ]},

    # amount (montant global) : "12 345,67 EUR" ou "789,00 USD" (un seul token)
    {"id":"amount","label":"amount","pattern":[
        {"TEXT":{"REGEX":"^\\d{1,3}(?:[ \\u202F]\\d{3})*(?:[.,]\\d{1,2})(?:\\s*(?:TND|EUR|USD))?$"}}
    ]},

    # total : "Total : 2 300,50 TND"
    {"id":"total","label":"total","pattern":[
        {"LOWER":"total"},{"TEXT":":"},{"TEXT":{"REGEX":"^\\d{1,3}(?:[ \\u202F]\\d{3})*(?:[.,]\\d{1,2})$"}},{"TEXT":{"REGEX":"^(?:TND|EUR|USD)$"}}
    ]},

    # tax : "TVA : 20 %"
    {"id":"tax","label":"tax","pattern":[
        {"LOWER":"tva"},{"TEXT":":"},{"TEXT":{"REGEX":"^\\d+(?:[.,]\\d+)?$"}},{"TEXT":"%"}
    ]},

    # payment_terms : "sous 45 jours"
    {"id":"payment_terms","label":"payment_terms","pattern":[
        {"LOWER":{"IN":["sous","à"]}},{"TEXT":{"REGEX":"^\\d+$"}},{"LOWER":"jours"}
    ]},

    # address : "Adresse :" ou "Adresse de facturation :"
    {"id":"address","label":"address","pattern":[
        {"LOWER":{"IN":["adresse","adresse"]}},{"TEXT":":"},{"OP":"+" ,"TEXT":{"REGEX":".+"}}
    ]},

    # email (format standard)
    {"id":"email","label":"email","pattern":[
        {"TEXT":{"REGEX":"^[\\w\\.-]+@[\\w\\.-]+\\.\\w+$"}}
    ]},

    # phone (indicatif + au moins deux blocs, ex. "+33 1 23 45 67")
    {"id":"phone","label":"phone","pattern":[
        {"TEXT":{"REGEX":"^(?:\\+\\d{1,3}|0\\d{1,3})(?:[\\s\\.-]\\d{1,4}){2,}$"}}
    ]},
] + [
    # chaque CLIENTS → entité "customer"
    {"id":f"customer_exact_{c.lower().replace(' ','_')}", "label":"customer", "pattern":[{"TEXT":tok} for tok in c.split()]}
    for c in CLIENTS
]

nlp.add_pipe("entity_ruler", config={"overwrite_ents": True}, before="parser")
nlp.get_pipe("entity_ruler").add_patterns(patterns)

LABELS = [
    "doctype","order_ref","item_line","item_name","item_code","qty","rate","stock_uom",
    "amount","total","tax","payment_terms","order_date","delivery_date","invoice_date",
    "address","email","phone","customer"
]
