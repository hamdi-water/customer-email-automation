from modules.integrations.erpnext_connector import extract_all_data_regex 
from pprint import pprint

email_tests = [
    {
        "name": "Sales Order complet avec tous les champs de vente",
        "content": (
            "Bonjour,\n"
            "Sales Order : SAL-ORD-2025-00456\n"
            "Date commande : 02/05/2025\n"
            "1 x PIN-AC1 Boîte de 100 pins Acier\n"
            "2 x PIN-CU2 Boîte de 100 pins Cuivre\n"
            "3 x PIN-PVC3 Boîte de 100 pins PVC\n"
            "Taux unitaire : 15,50 EUR/unité\n"
            "Conditions de paiement : virement sous 45 jours\n"
            "Livraison prévue : 20 juin 2025\n"
            "Adresse : 123 Rue des Entrepreneurs, 75010 Paris\n"
            "Contact email : contact@alphatech.fr\n"
            "Téléphone : +33 1 23 45 67 89\n"
            "AlphaTech SARL\n"
            "Merci de votre attention."
        ),
        "expected_labels": [
            "doctype",
            "order_ref",
            "order_date",
            "items",
            "rate",
            "stock_uom",
            "payment_terms",
            "delivery_date",
            "address",
            "email",
            "phone",
            "customer"
        ]
    },
    {
        "name": "Quotation avancée avec montant et TVA",
        "content": (
            "Bonjour,\n"
            "Quotation : SAL-QTN-2025-00789\n"
            "5 x PIN-BE15 Boîte de 100 pins Béton\n"
            "7 x PIN-AB1234 Boîte de 100 pins\n"
            "Prix estimé : 12\u202f345,67 EUR\n"
            "TVA : 20 %\n"
            "GammaBuild\n"
            "Cordialement"
        ),
        "expected_labels": [
            "doctype",
            "order_ref",
            "items",
            "amount",
            "tax",
            "customer"
        ]
    },
    {
        "name": "Sales Invoice avec facturation et contact",
        "content": (
            "Bonjour,\n"
            "Sales Invoice : ACC-SINV-2025-00234\n"
            "Date facture : 10/05/2025\n"
            "2 x PIN-AC1 Boîte de 100 pins Acier\n"
            "Montant TTC : 789,00 USD\n"
            "Conditions de facturation : virement sous 30 jours\n"
            "Contact email : facturation@westview.com\n"
            "Téléphone : +216 71 234 567\n"
            "West View Software Ltd.\n"
            "Cordialement"
        ),
        "expected_labels": [
            "doctype",
            "order_ref",
            "invoice_date",
            "items",
            "amount",
            "payment_terms",
            "email",
            "phone",
            "customer"
        ]
    },
    {
        "name": "Purchase Receipt avec montant, TVA et adresse facturation",
        "content": (
            "Bonjour,\n"
            "Purchase Receipt : PR-RECEIPT-2025-00567\n"
            "Réception : 12/08/2025\n"
            "8 x PIN-BE15 Boîte de 100 pins Béton\n"
            "Total : 2\u202f300,50 TND\n"
            "TVA : 18 %\n"
            "Adresse de facturation : 5 Impasse des Entrepreneurs, 4023 Sfax\n"
            "Palmer Productions Ltd\n"
            "Merci"
        ),
        "expected_labels": [
            "doctype",
            "order_ref",
            "delivery_date",
            "items",
            "total",
            "tax",
            "address",
            "customer"
        ]
    },
    {
        "name": "Purchase Order complet (PO) avec tous les champs d’achat",
        "content": (
            "Bonjour,\n"
            "Purchase Order : PO-2025-00999\n"
            "Date commande : 15/04/2025\n"
            "3 x PIN-AB1234 Boîte de 100 pins\n"
            "Taux unitaire : 20,00 USD/pcs\n"
            "Quantité en stock : 100 pcs\n"
            "Adresse : 50 Avenue de l’Industrie, 13002 Marseille\n"
            "Contact email : achats@betacom.com\n"
            "Téléphone : +33 4 91 23 45 67\n"
            "BetaCom Services\n"
            "Cordialement"
        ),
        "expected_labels": [
            "doctype",
            "order_ref",
            "order_date",
            "items",
            "rate",
            "stock_uom",
            "address",
            "email",
            "phone",
            "customer"
        ]
    }
]

if __name__ == "__main__":
    for test in email_tests:
        print(f"\n=== {test['name']} ===")
        print("Email content:")
        print(test["content"])
        result = extract_all_data_regex(test["content"])
        print("\nRaw extract_all_data output:")
        pprint(result)
        sd = result.get("structured_data", {})
        print("\nExtracted structured_data:")
        pprint(sd)
        print("Expected labels:", test["expected_labels"])
        missing = [lbl for lbl in test["expected_labels"] if lbl not in sd]
        unexpected = [lbl for lbl in sd if lbl not in test["expected_labels"]]
        if missing:
            print(f"[FAIL] Labels manquants: {missing}")
        if unexpected:
            print(f"[WARN] Labels inattendus extraits: {unexpected}")
        if not missing and not unexpected:
            print("[PASS] Correspondance exacte des labels.")
