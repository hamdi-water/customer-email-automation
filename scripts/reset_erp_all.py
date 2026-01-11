import requests

# Configuration ERPNext Hamdi
ERP_URL = "https://erpnext-hamdi.erpnext.com"
API_KEY = "08ba235cf7ff6d6"
API_SECRET = "9d2bb4290db7000"

HEADERS = {
    "Authorization": f"token {API_KEY}:{API_SECRET}",
    "Content-Type": "application/json"
}

# Ordre de suppression en fonction des dépendances
DOCTYPES_TO_DELETE = [
    "Stock Entry",       # Mouvement de stock
    "Purchase Receipt",  # Réceptions (si utilisées)
    "Delivery Note",     # Bons de livraison
    "Sales Invoice",     # Factures
    "Sales Order",       # Commandes
    "Quotation",         # Devis
    "Customer",          # Clients
    "Supplier",          # Fournisseurs (si utilisés)
    "Item",              # Produits
    "Warehouse"          # Entrepôts
]


def delete_all_docs(doctype):
    print(f"\n🔸 Suppression des documents : {doctype}")
    url = f"{ERP_URL}/api/resource/{doctype}"
    response = requests.get(url, headers=HEADERS, params={"limit_page_length": 1000})

    if response.status_code == 200:
        docs = response.json().get("data", [])
        for doc in docs:
            name = doc.get("name")
            delete_url = f"{ERP_URL}/api/resource/{doctype}/{name}"
            del_response = requests.delete(delete_url, headers=HEADERS)
            if del_response.status_code in (200, 202):
                print(f"✅ Supprimé : {doctype} → {name}")
            else:
                print(f"❌ Erreur {doctype} {name} : {del_response.text}")
    else:
        print(f"❌ Erreur récupération {doctype} : {response.text}")


def reset_erp_completely():
    print("🚨 Réinitialisation complète de l'instance ERP...")
    for doctype in DOCTYPES_TO_DELETE:
        delete_all_docs(doctype)
    print("\n✅ Réinitialisation terminée.")


if __name__ == "__main__":
    reset_erp_completely()
