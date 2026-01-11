import requests
import json

# Configuration API ERPNext
ERP_API_URL = "https://erpnext-hamdi.erpnext.com"
ERP_API_KEY = "08ba235cf7ff6d6"
ERP_API_SECRET = "9d2bb4290db7000"

# Fonction pour récupérer les clients et leurs informations liées aux emails
def get_customer_emails():
    # Endpoint pour récupérer les informations des clients
    url = f"{ERP_API_URL}/api/resource/Customer"
    
    # Paramètres pour filtrer les champs spécifiques liés à l'email
    params = {
        "fields": '["customer_name", "email_id", "customer_primary_contact", "contact_html"]',  # Champs liés à l'email
        "limit_page_length": 100  # Limiter à 100 clients pour la pagination
    }
    
    # Authentification via API Key
    headers = {
        "Authorization": f"token {ERP_API_KEY}:{ERP_API_SECRET}"
    }

    # Requête API pour récupérer les clients
    response = requests.get(url, headers=headers, params=params)

    if response.status_code == 200:
        customers = response.json().get("data", [])
        
        # Affichage des informations liées à l'email pour chaque client
        for customer in customers:
            customer_name = customer.get("customer_name", "Nom non disponible")
            email_id = customer.get("email_id", "Email non disponible")
            primary_contact = customer.get("customer_primary_contact", "Pas de contact principal")
            contact_html = customer.get("contact_html", "Pas d'info HTML")
            
            print(f"Nom du client : {customer_name}")
            print(f"Email principal : {email_id}")
            print(f"Contact principal : {primary_contact}")
            print(f"Contact HTML : {contact_html}")
            print("-" * 50)
    else:
        print(f"Erreur de récupération des données : {response.status_code} - {response.text}")

# Appel de la fonction
get_customer_emails()
