"""
Service pour gérer les swaps entre cryptomonnaies incluant FBU
"""

from decimal import Decimal
from typing import Dict, Optional
from django.db import transaction
from django.utils import timezone
import logging

logger = logging.getLogger(__name__)


class SwapService:
    """Service pour gérer les swaps de cryptomonnaies"""

    # Frais de swap (0.5%)
    SWAP_FEE_PERCENTAGE = Decimal("0.005")

    @classmethod
    def calculate_swap(
        cls,
        from_currency: str,
        to_currency: str,
        from_amount: Decimal,
        exchange_rates: Dict,
    ) -> Dict:
        """
        Calculer le montant de swap et les frais

        Args:
            from_currency: Devise source
            to_currency: Devise destination
            from_amount: Montant à swapper
            exchange_rates: Taux de change actuels

        Returns:
            Dict avec to_amount, exchange_rate, fee
        """
        try:
            # Obtenir le taux de change
            if from_currency == to_currency:
                return {
                    "to_amount": from_amount,
                    "exchange_rate": Decimal("1"),
                    "fee": Decimal("0"),
                    "fee_currency": from_currency,
                }

            # Calculer via USD comme devise intermédiaire
            from_price_usd = cls._get_price_in_usd(from_currency, exchange_rates)
            to_price_usd = cls._get_price_in_usd(to_currency, exchange_rates)

            if from_price_usd == 0 or to_price_usd == 0:
                raise ValueError(f"Prix invalide pour {from_currency} ou {to_currency}")

            # Calculer le taux de change
            exchange_rate = from_price_usd / to_price_usd

            # Calculer le montant avant frais
            to_amount_before_fee = from_amount * exchange_rate

            # Calculer les frais (en devise de destination)
            fee = to_amount_before_fee * cls.SWAP_FEE_PERCENTAGE

            # Montant final
            to_amount = to_amount_before_fee - fee

            return {
                "to_amount": to_amount,
                "exchange_rate": exchange_rate,
                "fee": fee,
                "fee_currency": to_currency,
                "from_price_usd": from_price_usd,
                "to_price_usd": to_price_usd,
            }

        except Exception as e:
            logger.error(f"Erreur calcul swap: {e}")
            raise

    @classmethod
    def _get_price_in_usd(cls, currency: str, exchange_rates: Dict) -> Decimal:
        """Obtenir le prix d'une devise en USD"""
        if currency == "USD":
            return Decimal("1")

        # Pour FBU, utiliser le taux de change direct
        if currency == "FBU":
            # 1 USD = X FBU, donc 1 FBU = 1/X USD
            fbu_per_usd = exchange_rates.get("USD_FBU", 7100)
            return Decimal("1") / Decimal(str(fbu_per_usd))

        # Pour SATS, convertir via BTC
        if currency == "SATS":
            btc_price = exchange_rates.get("BTC_USD", 45000)
            return Decimal(str(btc_price)) / Decimal("100000000")

        # Pour les autres cryptos
        rate_key = f"{currency}_USD"
        price = exchange_rates.get(rate_key, 0)
        return Decimal(str(price))

    @classmethod
    @transaction.atomic
    def execute_swap(
        cls, user, from_currency: str, to_currency: str, from_amount: Decimal
    ) -> Dict:
        """
        Exécuter un swap entre deux devises

        LOGIQUE DU SWAP:
        1. Si FBU impliqué: utiliser le Pool de Liquidité
           - User FBU → BTC: FBU va au pool, BTC vient du pool
           - User BTC → FBU: BTC va au pool, FBU vient du pool

        2. Si pas de FBU (BTC↔ETH): swap blockchain direct

        Returns:
            Dict avec les détails du swap
        """
        from wallet.models import Wallet, LiquidityPool
        from transactions.models import SwapTransaction, Transaction
        from core.services.blockchain_service import BlockchainService

        try:
            # Vérifier les wallets user
            from_wallet = Wallet.objects.select_for_update().get(
                user=user, currency=from_currency, is_active=True
            )
            to_wallet = Wallet.objects.select_for_update().get(
                user=user, currency=to_currency, is_active=True
            )

            # Vérifier le solde disponible user
            available_balance = from_wallet.get_available_balance()
            if available_balance < from_amount:
                raise ValueError(
                    f"Solde insuffisant. Disponible: {available_balance} {from_currency}"
                )

            # Obtenir les taux de change actuels
            exchange_rates = cls._get_current_exchange_rates()

            # Calculer le swap
            swap_calc = cls.calculate_swap(
                from_currency, to_currency, from_amount, exchange_rates
            )
            to_amount = swap_calc["to_amount"]

            # Déterminer si c'est un swap FBU (géré via pool)
            is_fbu_swap = "FBU" in [from_currency, to_currency]

            if is_fbu_swap:
                # SWAP AVEC FBU - Utiliser le Pool de Liquidité

                # Obtenir ou créer les pools
                from_pool, _ = LiquidityPool.objects.select_for_update().get_or_create(
                    currency=from_currency, defaults={"balance": Decimal("0")}
                )
                to_pool, _ = LiquidityPool.objects.select_for_update().get_or_create(
                    currency=to_currency, defaults={"balance": Decimal("0")}
                )

                # Vérifier la liquidité du pool destination
                if not to_pool.has_sufficient_liquidity(to_amount):
                    raise ValueError(
                        f"Liquidité insuffisante dans le pool {to_currency}. "
                        f"Disponible: {to_pool.get_available_balance()} {to_currency}"
                    )

                # Créer la transaction de swap
                swap = SwapTransaction.objects.create(
                    user=user,
                    from_wallet=from_wallet,
                    to_wallet=to_wallet,
                    from_currency=from_currency,
                    to_currency=to_currency,
                    from_amount=from_amount,
                    to_amount=to_amount,
                    exchange_rate=swap_calc["exchange_rate"],
                    fee=swap_calc["fee"],
                    fee_currency=swap_calc["fee_currency"],
                    is_fbu_swap=True,
                    status="PENDING",
                )

                # ÉTAPE 1: Débiter le wallet user source
                from_wallet.balance -= from_amount
                from_wallet.save()

                # ÉTAPE 2: Créditer le pool source (l'app reçoit la crypto)
                from_pool.balance += from_amount
                from_pool.total_swaps_in += from_amount
                from_pool.save()

                # ÉTAPE 3: Débiter le pool destination (l'app donne la crypto)
                to_pool.balance -= to_amount
                to_pool.total_swaps_out += to_amount
                to_pool.save()

                # ÉTAPE 4: Créditer le wallet user destination
                to_wallet.balance += to_amount
                to_wallet.save()

                logger.info(
                    f"Swap FBU: User {user.id} swap {from_amount} {from_currency} → {to_amount} {to_currency}. "
                    f"Pool {from_currency}: {from_pool.balance}, Pool {to_currency}: {to_pool.balance}"
                )

            else:
                # SWAP SANS FBU (BTC↔ETH, etc.) - Swap blockchain direct
                # TODO: Implémenter le swap blockchain via DEX ou bridge

                # Implémentation temporaire pour les swaps crypto-to-crypto
                # ÉTAPE 1: Débiter le wallet user source
                from_wallet.balance -= from_amount
                from_wallet.save()

                # ÉTAPE 2: Créditer le pool source (l'app reçoit la crypto)
                from_pool.balance += from_amount
                from_pool.total_swaps_in += from_amount
                from_pool.save()

                # ÉTAPE 3: Débiter le pool destination (l'app donne la crypto)
                to_pool.balance -= to_amount
                to_pool.total_swaps_out += to_amount
                to_pool.save()

                # ÉTAPE 4: Créditer le wallet user destination
                to_wallet.balance += to_amount
                to_wallet.save()

                logger.info(
                    f"Swap Crypto-to-Crypto: User {user.id} swap {from_amount} {from_currency} → {to_amount} {to_currency}. "
                    f"Pool {from_currency}: {from_pool.balance}, Pool {to_currency}: {to_pool.balance}"
                )

            # Créer les transactions correspondantes
            Transaction.objects.create(
                user=user,
                from_wallet=from_wallet,
                amount=from_amount,
                currency=from_currency,
                transaction_type="SWAP",
                status="CONFIRMED",
                memo=f"Swap vers {to_currency}",
            )

            Transaction.objects.create(
                user=user,
                to_wallet=to_wallet,
                amount=swap_calc["to_amount"],
                currency=to_currency,
                transaction_type="SWAP",
                status="CONFIRMED",
                memo=f"Swap depuis {from_currency}",
            )

            # Marquer le swap comme complété
            swap.status = "CONFIRMED"
            swap.completed_at = timezone.now()
            swap.save()

            return {
                "success": True,
                "swap_id": str(swap.id),
                "from_amount": str(from_amount),
                "to_amount": str(swap_calc["to_amount"]),
                "exchange_rate": str(swap_calc["exchange_rate"]),
                "fee": str(swap_calc["fee"]),
                "fee_currency": swap_calc["fee_currency"],
            }

        except Wallet.DoesNotExist:
            raise ValueError(f"Wallet {from_currency} ou {to_currency} introuvable")
        except Exception as e:
            logger.error(f"Erreur lors du swap: {e}")
            raise

    @classmethod
    def _get_current_exchange_rates(cls) -> Dict:
        """Obtenir les taux de change actuels depuis la base de données"""
        from wallet.models import ExchangeRate
        from core.services.blockchain_service import BlockchainService

        rates = {}

        # Obtenir les taux depuis la DB
        for rate in ExchangeRate.objects.all():
            key = f"{rate.from_currency}_{rate.to_currency}"
            rates[key] = float(rate.rate)

        # Obtenir les prix des cryptos
        try:
            cryptos = BlockchainService.get_supported_cryptocurrencies()
            for crypto in cryptos:
                symbol = crypto["symbol"]
                price = crypto.get("current_price", 0)
                if price > 0:
                    rates[f"{symbol}_USD"] = price
                    rates[f"USD_{symbol}"] = 1 / price
        except Exception as e:
            logger.error(f"Erreur récupération prix cryptos: {e}")

        return rates
