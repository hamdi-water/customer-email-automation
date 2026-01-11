import requests
from config.settings import ERP_API_URL, ERP_API_KEY, ERP_API_SECRET

HEADERS = {'Authorization': f'token {ERP_API_KEY}:{ERP_API_SECRET}'}

def list_items(filters=None, fields=None, limit=20, start=0):
    params = {'limit_page_length': limit, 'limit_start': start}
    if filters: params['filters'] = filters
    if fields:  params['fields'] = fields
    r = requests.get(f"{ERP_API_URL}/api/resource/Item", headers=HEADERS, params=params, timeout=10)
    return r.json().get('data', [])

def get_item_details(item_code, fields=None):
    params = {'fields': fields} if fields else {}
    r = requests.get(f"{ERP_API_URL}/api/resource/Item/{item_code}", headers=HEADERS, params=params, timeout=10)
    return r.json().get('data', {})
