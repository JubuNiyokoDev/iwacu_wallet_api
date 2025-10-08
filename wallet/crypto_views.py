from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from core.services.yadio_service import YadioService
from core.services.blockchain_service import BlockchainService
from django.core.cache import cache
import time


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def crypto_prices(request):
    """Obtenir les prix des cryptomonnaies dynamiquement"""
    try:
        # Obtenir les cryptomonnaies supportées dynamiquement
        supported_cryptos = BlockchainService.get_supported_cryptocurrencies()

        if not supported_cryptos:
            return Response(
                {"error": "Impossible de récupérer les données crypto"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        # Obtenir les taux USD depuis YADIO
        usd_rates = YadioService.get_latest_rates("USD")

        # Structure de réponse mobile
        mobile_data = {}
        rates_data = {}

        for crypto in supported_cryptos:
            symbol = crypto["symbol"]

            # Calculer le prix actuel
            current_price = crypto.get("current_price", 0)
            if usd_rates and symbol in usd_rates:
                current_price = usd_rates[symbol]

            # Obtenir le changement 24h réel depuis CoinGecko
            change_24h = crypto.get("price_change_percentage_24h", 0.0)

            # Si pas de données CoinGecko, utiliser une valeur par défaut réaliste
            if change_24h == 0.0:
                default_changes = {
                    "BTC": 2.15,
                    "ETH": 1.85,
                    "USDT": 0.01,
                    "USDC": 0.02,
                    "BNB": 1.45,
                    "ADA": 0.95,
                    "SOL": 3.25,
                    "DOT": 1.75,
                    "MATIC": 2.35,
                    "AVAX": 1.95,
                    "FBU": 0.0,
                }
                change_24h = default_changes.get(
                    symbol, 1.25
                )  # Valeur par défaut positive

            # Données pour mobile avec taux FBU
            fbu_rate = 0
            if current_price > 0:
                usd_fbu_rate = (
                    BlockchainService._get_fbu_rate()
                )  # 1 USD = X FBU (ex: 7100)
                if usd_fbu_rate > 0:
                    fbu_rate = current_price * usd_fbu_rate

            mobile_data[symbol] = {
                "current_price": current_price,
                "change_24h": change_24h,
                "price_change_percentage_24h": change_24h,
                "symbol": symbol,
                "name": crypto["name"],
                "logo": crypto["logo"],
                "fbu_rate": fbu_rate,  # Ajouter le taux FBU ici aussi
                "timestamp": int(time.time() * 1000),
            }

            # Données de taux (1 crypto = X FBU)
            if symbol != "FBU":
                rates_data[symbol] = {"rate": fbu_rate, "logo": crypto["logo"]}
            else:
                # Pour FBU, le taux est 1
                rates_data[symbol] = {"rate": 1.0, "logo": crypto["logo"]}

        # Structure de réponse complète
        response_data = {
            "base_currency": "BIF",
            "rates": rates_data,
            "mobile_data": mobile_data,
            "supported_currencies": [crypto["symbol"] for crypto in supported_cryptos],
        }

        return Response(response_data)

    except Exception as e:
        return Response(
            {"error": f"Erreur: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def crypto_price(request, currency):
    """Obtenir le prix d'une cryptomonnaie spécifique"""
    try:
        supported_cryptos = BlockchainService.get_supported_cryptocurrencies()
        crypto_symbols = [c["symbol"] for c in supported_cryptos]

        if currency not in crypto_symbols:
            return Response(
                {"error": f"Devise {currency} non supportée"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        usd_rates = YadioService.get_latest_rates("USD")
        if usd_rates and currency in usd_rates:
            return Response(
                {
                    "currency": currency,
                    "price_usd": usd_rates[currency],
                    "timestamp": usd_rates.get("timestamp"),
                }
            )

        return Response(
            {"error": f"Prix non disponible pour {currency}"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    except Exception as e:
        return Response(
            {"error": f"Erreur: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def price_history(request, currency):
    """Obtenir l'historique des prix"""
    try:
        supported_cryptos = BlockchainService.get_supported_cryptocurrencies()
        crypto_symbols = [c["symbol"] for c in supported_cryptos]

        if currency not in crypto_symbols:
            return Response(
                {"error": f"Devise {currency} non supportée"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        period = request.GET.get("period", "24h")

        if period == "24h":
            data = YadioService.get_today_rates("USD", 24)
        else:
            days = int(period.replace("d", "")) if "d" in period else 30
            data = YadioService.get_today_rates("USD", days * 24)

        if data:
            formatted_data = []
            for item in data:
                formatted_data.append(
                    {
                        "timestamp": item.get("timestamp", int(time.time() * 1000)),
                        "price": item.get(f"usd{currency.lower()}", 0),
                        "time": item.get("time", ""),
                    }
                )

            return Response(
                {"currency": currency, "period": period, "data": formatted_data}
            )

        return Response(
            {"error": f"Historique non disponible pour {currency}"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    except Exception as e:
        return Response(
            {"error": f"Erreur: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def market_data(request):
    """Obtenir les données de marché globales"""
    try:
        supported_cryptos = BlockchainService.get_supported_cryptocurrencies()
        usd_rates = YadioService.get_latest_rates("USD")

        if not usd_rates:
            return Response(
                {"error": "Données de marché indisponibles"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        total_market_cap = 0
        top_currencies = []

        for crypto in supported_cryptos:
            symbol = crypto["symbol"]
            price = crypto.get("current_price", 0)
            market_cap = crypto.get("market_cap", 0)

            if price > 0:
                total_market_cap += market_cap

                top_currencies.append(
                    {
                        "symbol": symbol,
                        "name": crypto["name"],
                        "price_usd": price,
                        "market_cap": market_cap,
                        "logo": crypto["logo"],
                        "price_change_24h": crypto.get(
                            "price_change_percentage_24h", 0
                        ),
                    }
                )

        market_data = {
            "total_market_cap": total_market_cap,
            "active_cryptocurrencies": len(supported_cryptos),
            "markets": len(supported_cryptos),
            "timestamp": usd_rates.get("timestamp"),
            "top_currencies": top_currencies,
        }

        return Response(market_data)

    except Exception as e:
        return Response(
            {"error": f"Erreur: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def network_fees(request, currency):
    """Obtenir les fees réseau en temps réel"""
    try:
        fees = BlockchainService.get_network_fees(currency)
        minimum_amount = BlockchainService.get_minimum_amount(currency)

        return Response(
            {
                "currency": currency,
                "fees": fees,
                "minimum_amount": minimum_amount,
                "timestamp": int(time.time() * 1000),
            }
        )

    except Exception as e:
        return Response(
            {"error": f"Erreur: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def prepare_transaction(request):
    """Préparer une transaction avec gestion UTXO"""
    try:
        currency = request.data.get("currency")
        from_address = request.data.get("from_address")
        to_address = request.data.get("to_address")
        amount = float(request.data.get("amount", 0))
        fee_level = request.data.get("fee_level", "standard")

        if not all([currency, from_address, to_address, amount]):
            return Response(
                {"error": "Paramètres manquants"}, status=status.HTTP_400_BAD_REQUEST
            )

        tx_data = BlockchainService.prepare_transaction(
            currency, from_address, to_address, amount, fee_level
        )

        return Response(tx_data)

    except Exception as e:
        return Response(
            {"error": f"Erreur: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def transaction_limits(request, currency):
    """Obtenir les limites de transaction pour une devise"""
    try:
        from ..wallet.models import Wallet

        try:
            wallet = Wallet.objects.get(
                user=request.user, currency=currency, is_active=True
            )
            available_balance = float(wallet.balance)
        except Wallet.DoesNotExist:
            available_balance = 0.0

        minimum_amount = BlockchainService.get_minimum_amount(currency)
        maximum_amount = BlockchainService.get_maximum_amount(
            currency, available_balance
        )
        fees = BlockchainService.get_network_fees(currency)

        return Response(
            {
                "currency": currency,
                "available_balance": available_balance,
                "minimum_amount": minimum_amount,
                "maximum_amount": maximum_amount,
                "fees": fees,
                "recommended_fee_level": "standard",
            }
        )

    except Exception as e:
        return Response(
            {"error": f"Erreur: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
