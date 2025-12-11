import requests
import logging
from django.core.cache import cache
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)

class YadioService:
    BASE_URL = "https://api.yadio.io"
    CACHE_TIMEOUT = 300  # 5 minutes
    
    @classmethod
    def get_latest_rates(cls, base_currency: str = "USD") -> Optional[Dict[str, Any]]:
        """Récupérer les taux de change en temps réel"""
        cache_key = f"yadio_rates_{base_currency}"
        cached_data = cache.get(cache_key)
        
        if cached_data:
            return cached_data
            
        try:
            if base_currency == "USD":
                url = f"{cls.BASE_URL}/exrates"
            else:
                url = f"{cls.BASE_URL}/exrates/{base_currency}"
                
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            cache.set(cache_key, data, cls.CACHE_TIMEOUT)
            return data
            
        except requests.RequestException as e:
            logger.error(f"Erreur YADIO API: {e}")
            return None
    
    @classmethod
    def get_specific_rate(cls, quote: str, base: str) -> Optional[Dict[str, Any]]:
        """Obtenir un taux spécifique entre deux devises"""
        cache_key = f"yadio_rate_{quote}_{base}"
        cached_data = cache.get(cache_key)
        
        if cached_data:
            return cached_data
            
        try:
            url = f"{cls.BASE_URL}/rate/{quote}/{base}"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            cache.set(cache_key, data, cls.CACHE_TIMEOUT)
            return data
            
        except requests.RequestException as e:
            logger.error(f"Erreur YADIO rate API: {e}")
            return None
    
    @classmethod
    def convert_currency(cls, amount: float, from_currency: str, to_currency: str) -> Optional[Dict[str, Any]]:
        """Convertir un montant entre devises"""
        cache_key = f"yadio_convert_{amount}_{from_currency}_{to_currency}"
        cached_data = cache.get(cache_key)
        
        if cached_data:
            return cached_data
            
        try:
            url = f"{cls.BASE_URL}/convert/{amount}/{from_currency}/{to_currency}"
            response = requests.get(url, timeout=3)  # Timeout réduit
            response.raise_for_status()
            
            data = response.json()
            cache.set(cache_key, data, cls.CACHE_TIMEOUT)
            return data
            
        except requests.RequestException as e:
            logger.warning(f"YADIO convert API timeout/error: {e}")
            return None
    
    @classmethod
    def get_today_rates(cls, currency: str, hours: int = 24) -> Optional[List[Dict[str, Any]]]:
        """Obtenir les taux d'aujourd'hui"""
        try:
            url = f"{cls.BASE_URL}/today/{hours}/{currency}"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            return response.json()
            
        except requests.RequestException as e:
            logger.error(f"Erreur YADIO today API: {e}")
            return None