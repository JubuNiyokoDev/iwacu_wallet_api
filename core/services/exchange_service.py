from decimal import Decimal
from .yadio_service import YadioService

class ExchangeService:
    """Service pour gérer les échanges entre devises avec données YADIO"""

    def get_exchange_rate(self, from_currency, to_currency):
        """Obtenir le taux de change entre deux devises depuis YADIO"""
        if from_currency == to_currency:
            return Decimal("1")
        
        try:
            usd_rates = YadioService.get_latest_rates("USD")
            if not usd_rates:
                return self._get_fallback_rate(from_currency, to_currency)
            
            from_usd_rate = self._get_currency_usd_rate(from_currency, usd_rates)
            to_usd_rate = self._get_currency_usd_rate(to_currency, usd_rates)
            
            if from_usd_rate > 0 and to_usd_rate > 0:
                return Decimal(str(from_usd_rate / to_usd_rate))
            
            return self._get_fallback_rate(from_currency, to_currency)
            
        except Exception:
            return self._get_fallback_rate(from_currency, to_currency)
    
    def _get_currency_usd_rate(self, currency, usd_rates):
        """Obtenir le taux USD pour une devise"""
        if currency == 'BTC':
            return usd_rates.get('BTC', 0)
        elif currency == 'FBU':
            fbu_data = YadioService.get_specific_rate('BIF', 'USD')
            return fbu_data.get('rate', 0.00035) if fbu_data else 0.00035
        elif currency == 'USDT':
            return 1.0
        return 0
    
    def _get_fallback_rate(self, from_currency, to_currency):
        """Taux de secours si YADIO indisponible"""
        fallback_rates = {
            "BTC_FBU": Decimal("128571428"),
            "FBU_BTC": Decimal("0.00000000778"),
            "USDT_FBU": Decimal("2857"),
            "FBU_USDT": Decimal("0.00035"),
            "BTC_USDT": Decimal("45000"),
            "USDT_BTC": Decimal("0.0000222"),
        }
        rate_key = f"{from_currency}_{to_currency}"
        return fallback_rates.get(rate_key, Decimal("1"))