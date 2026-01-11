import requests
import json
from datetime import datetime, timedelta

# Configuration ERPNext
ERP_URL    = "https://hamdi.erpnext.com/"
API_KEY    = "d5cc3bbf1a3caea"
API_SECRET = "4cf5b52c11b15e3"
# Liste des items pour lesquels on ne doit PAS ajouter de stock automatiquement
EXCLUDED_FROM_AUTO_STOCK = ["PIN-STOCK0"]

# Session persistante avec en-têtes d'authentification
session = requests.Session()
session.headers.update({
    "Authorization": f"token {API_KEY}:{API_SECRET}",
    "Content-Type": "application/json",
    "X-Requested-With": "XMLHttpRequest"
})

def upsert_warehouse(session, name="Stores - WH", company="nnn (Demo)"):
    params = {
        "filters": json.dumps([["Warehouse", "warehouse_name", "=", name]]),
        "fields": json.dumps(["name"])
    }
    r = session.get(f"{ERP_URL}/api/resource/Warehouse", params=params)
    r.raise_for_status()
    data = r.json().get("data", [])
    if data:
        print(f"✅ Entrepôt existant récupéré: {data[0]['name']}")
        return data[0]["name"]

    payload = {
        "doctype": "Warehouse",
        "warehouse_name": name,
        "is_group": 0,
        "company": company
    }
    r = session.post(f"{ERP_URL}/api/resource/Warehouse", json=payload)
    if r.status_code in (200, 201):
        print(f"✅ Entrepôt créé: {name}")
        return name

    if r.status_code == 409:
        r2 = session.get(f"{ERP_URL}/api/resource/Warehouse", params=params)
        r2.raise_for_status()
        data2 = r2.json().get("data", [])
        if data2:
            print(f"✅ Entrepôt récupéré après conflit: {data2[0]['name']}")
            return data2[0]["name"]

    r.raise_for_status()

def upsert_price_list(session, name="Standard Selling", currency="TND"):
    url = f"{ERP_URL}/api/resource/Price List/{name}"
    r = session.get(url)
    if r.status_code == 200:
        print(f"✅ Price List existante: {name}")
        return name

    data = {
        "doctype": "Price List",
        "price_list_name": name,
        "currency": currency,
        "selling": 1,
        "buying": 0
    }
    r = session.post(f"{ERP_URL}/api/resource/Price List", json=data)
    r.raise_for_status()
    print(f"✅ Price List créée: {name}")
    return name

def upsert_payment_terms_template(session, name="Standard"):
    url = f"{ERP_URL}/api/resource/Payment Terms Template/{name}"
    r = session.get(url)
    if r.status_code == 200:
        print(f"✅ Payment Terms Template existant: {name}")
        return name

    data = {
        "doctype": "Payment Terms Template",
        "template_name": name,
        "allocate_payment_based_on_payment_terms": 1,
        "terms": [{
            "doctype": "Payment Terms",
            "payment_term": "J+0",
            "invoice_portion": 100,
            "due_date_based_on": "Invoice Date",
            "credit_days": 0
        }]
    }
    r = session.post(f"{ERP_URL}/api/resource/Payment Terms Template", json=data)
    r.raise_for_status()
    print(f"✅ Payment Terms Template créé: {name}")
    return name

def upsert_item(session, item_code, name, is_stock_item, standard_rate, warehouse):
    """Crée ou met à jour un article dans ERPNext et initialise son stock et prix."""
    # 1. Créer ou mettre à jour l'article
    item_data = {
        "item_code": item_code,
        "item_name": name,
        "stock_uom": "Nos",
        "item_group": "Products",
        "description": name,
        "is_stock_item": is_stock_item,
    }

    r_item = session.put(f"{ERP_URL}/api/resource/Item/{item_code}", json=item_data)
    if r_item.status_code == 404:
        r_item = session.post(f"{ERP_URL}/api/resource/Item", json=item_data)
    r_item.raise_for_status()
    print(f"✅ Item existant ou créé : {item_code}")

    # 2. Créer ou mettre à jour le prix
    price_data = {
        "price_list": "Standard Selling",
        "item_code": item_code,
        "uom": "Nos",
        "price_list_rate": standard_rate,
    }

    # Vérification existence du Item Price
    check_price = session.get(
        f"{ERP_URL}/api/resource/Item Price",
        params={
            "filters": json.dumps([
                ["Item Price", "item_code", "=", item_code],
                ["Item Price", "price_list", "=", "Standard Selling"]
            ]),
            "fields": json.dumps(["name"])
        }
    )

    if check_price.status_code == 200 and check_price.json().get("data"):
        existing_name = check_price.json()["data"][0]["name"]
        r_price = session.put(
            f"{ERP_URL}/api/resource/Item Price/{existing_name}",
            json=price_data
        )
    else:
        r_price = session.post(
            f"{ERP_URL}/api/resource/Item Price",
            json=price_data
        )

    r_price.raise_for_status()
    print(f"✅ Prix mis à jour pour {item_code}")

    # 3. Ajouter stock si article stockable
    if is_stock_item:
        # Vérifier le stock existant
        r_stock = session.get(
            f"{ERP_URL}/api/resource/Bin?fields=[\"actual_qty\"]&filters=[[\"item_code\",\"=\",\"{item_code}\"],[\"warehouse\",\"=\",\"{warehouse}\"]]"
        )
        r_stock.raise_for_status()
        stock_data = r_stock.json().get("data", [])
        total_quantity = sum(entry.get("actual_qty", 0) for entry in stock_data)
        print(f"📦 Stock actuel pour {item_code}: {total_quantity}")

        # Si c'est un article de test (PIN-STOCK0), on met directement le stock à 0 mais sans ajouter
        if item_code == "PIN-STOCK0":
            total_quantity = 0
            print(f"📉 Stock forcé à 0 pour {item_code} (article de test)")
            
            # Ne pas ajouter de stock et rester avec 0
            if total_quantity >= 100:
                print(f"✅ Pas besoin d'ajouter du stock pour {item_code} (déjà {total_quantity})")
                return
        else:
            # Si stock insuffisant pour les autres articles, ajouter du stock
            if total_quantity >= 100:
                print(f"✅ Pas besoin d'ajouter du stock pour {item_code} (déjà {total_quantity})")
                return

            qty_to_add = 100 - total_quantity

            stock_entry_data = {
                "stock_entry_type": "Material Receipt",
                "company": "nnn (Demo)",
                "to_warehouse": warehouse,
                "items": [{
                    "item_code": item_code,
                    "qty": qty_to_add,
                    "uom": "Nos",
                    "stock_uom": "Nos",
                    "conversion_factor": 1,
                    "basic_rate": standard_rate,
                    "expense_account": "Stock Adjustment - ND",
                    "cost_center": "Main - ND"
                }]
            }

            r_create = session.post(f"{ERP_URL}/api/resource/Stock Entry", json=stock_entry_data)
            r_create.raise_for_status()
            stock_entry = r_create.json()["data"]
            stock_entry_name = stock_entry["name"]
            print(f"✅ Stock ajouté pour {item_code} (Brouillon {stock_entry_name})")

            try:
                r_submit = session.post(
                    f"{ERP_URL}/api/method/frappe.client.submit",
                    json={"doc": stock_entry},
                )
                r_submit.raise_for_status()
            except requests.exceptions.HTTPError as e:
                print(f"❌ Erreur lors de la soumission : {e}")
                print(f"Réponse : {r_submit.text}")

        # Récupérer à nouveau le stock seulement si l'article n'est pas un test
        if item_code != "PIN-STOCK0":
            try:
                r_stock = session.get(
                    f"{ERP_URL}/api/resource/Bin?fields=[\"actual_qty\"]&filters=[[\"item_code\",\"=\",\"{item_code}\"],[\"warehouse\",\"=\",\"{warehouse}\"]]"
                )
                r_stock.raise_for_status()
                stock_data = r_stock.json().get("data", [])
                total_quantity = sum(entry.get("actual_qty", 0) for entry in stock_data)
                print(f"📦 Stock disponible pour {item_code}: {total_quantity}")
            except requests.exceptions.HTTPError as e:
                print(f"⚠️ Erreur récupération stock : {e}")





if __name__ == "__main__":
    wh = upsert_warehouse(session)
    upsert_price_list(session)
    upsert_payment_terms_template(session)

    test_items = [
        ("PIN-BE15",  "Boîte de 100 pins Béton",        1, 60.0),
        ("PIN-SERV",  "Service d'installation de pins", 0, 100.0),
        ("PIN-MET8",  "Boîte de 100 pins Métal",         1, 50.0),
        ("PIN-STOCK0","Boîte vide (test rupture)",       1, 40.0),
    ]

    for code, label, stockable, rate in test_items:
        upsert_item(session, code, label, stockable, rate, wh)

    print("✅ Initialisation ERPNext terminée.")
