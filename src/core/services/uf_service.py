import requests
import json
import datetime
import os
import threading
from decimal import Decimal

class UfService:
    def __init__(self, cache_file_path=None):
        if cache_file_path:
            self.cache_file = cache_file_path
        else:
            
            self.cache_file = os.path.join(os.path.dirname(__file__), 'uf_cache.json')
            
        self.api_url = "https://mindicador.cl/api/uf"
        self.lock = threading.Lock()
        self.data_cache = self._load_from_file()

    def _load_from_file(self):
        try:
            with open(self.cache_file, 'r') as f:
                data = json.load(f)
                return {
                    "date": datetime.date.fromisoformat(data["date"]),
                    "value": Decimal(data["value"])
                }
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            return {
                "date": datetime.date.today(),
                "value": Decimal('37000.00') 
            }

    def _save_to_file(self):
        with open(self.cache_file, 'w') as f:
            json.dump({
                "date": str(self.data_cache["date"]), 
                "value": str(self.data_cache["value"])
            }, f)

    def update_from_api(self):
        try:
            response = requests.get(self.api_url, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            uf_entry = data['serie'][0]
            uf_value = Decimal(str(uf_entry['valor']))
            date_str = uf_entry['fecha'].split('T')[0]
            uf_date = datetime.date.fromisoformat(date_str)

            with self.lock:
                self.data_cache["date"] = uf_date
                self.data_cache["value"] = uf_value
                self._save_to_file()
            
            return True, f"UF actualizada: {uf_value}"
        except Exception as e:
            return False, str(e)

    def get_current_data(self):
        with self.lock:
            return {
                'uf_value': self.data_cache['value'],
                'date': self.data_cache['date']
            }
