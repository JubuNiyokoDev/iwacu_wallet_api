"""
Service de gestion des pools de liquidité pour les swaps FBU ↔ Crypto.

PRINCIPE:
- Vous (l'admin) alimentez les pools avec de VRAIS BTC/ETH/etc.
- Quand un user swap FBU → BTC, on lui envoie de VRAIS BTC depuis le pool
- Ces BTC sont 100% transférables sur la blockchain
- Le pool doit toujours avoir assez de liquidité

SÉCURITÉ:
- Alertes si liquidité faible
- Limites de swap par transaction
- Monitoring en temps réel
"""

import logging
from decimal import Decimal
from typing import Dict, Optional, Tuple
from django.db import transaction as db_transaction

from django.utils import timezone


from wallet.models import Wallet, LiquidityPool
from transactions.models import SwapTransaction, Transaction
from core.services.exchange_service import ExchangeService
from core.services.btc_transaction_service import BTCTransactionService

logger = logging.getLogger(__name__)


class LiquidityPoolService:
    """Service professionnel de gestion des pools de liquidité"""

    # Limites de sécurité
    MAX_SWAP_BTC = Decimal("0.01")  # Max 0.01 BTC par swap (testnet)
    MAX_SWAP_ETH = Decimal("0.1")  # Max 0.1 ETH par swap (testnet)
    MIN_POOL_RESERVE_BTC = Decimal("0.05")  # Alerte si < 0.05 BTC
    MIN_POOL_RESERVE_ETH = Decimal("0.5")  # Alerte si < 0.5 ETH

    SWAP_FEE_PERCENTAGE = Decimal("0.005")  # 0.5% de frais

    @classmethod
    def get_or_create_pool(cls, currency: str) -> LiquidityPool:
        """Obtenir ou créer un pool de liquidité"""
        pool, created = LiquidityPool.objects.get_or_create(
            currency=currency, defaults={"balance": Decimal("0")}
        )

        if created:
            logger.info(f"[POOL] Nouveau pool créé pour {currency}")
            cls._send_admin_alert(
                f"⚠️ Nouveau pool {currency} créé. Alimentez-le avec de vrais fonds!"
            )

        return pool

    @classmethod
    def check_pool_health(cls, currency: str) -> Dict:
        """Vérifier la santé d'un pool"""
        pool = cls.get_or_create_pool(currency)

        available = pool.get_available_balance()
        min_reserve = cls._get_min_reserve(currency)

        health_status = {
            "currency": currency,
            "total_balance": str(pool.balance),
            "reserved_balance": str(pool.reserved_balance),
            "available_balance": str(available),
            "min_reserve": str(min_reserve),
            "is_healthy": available >= min_reserve,
            "health_percentage": (
                float(available / min_reserve * 100) if min_reserve > 0 else 0
            ),
        }

        # Alertes
        if not health_status["is_healthy"]:
            cls._send_admin_alert(
                f"🚨 URGENT: Pool {currency} en liquidité critique!\n"
                f"Disponible: {available} {currency}\n"
                f"Minimum requis: {min_reserve} {currency}"
            )
        elif health_status["health_percentage"] < 150:
            cls._send_admin_alert(
                f"⚠️ Pool {currency} en liquidité faible\n"
                f"Disponible: {available} {currency}"
            )

        return health_status

    @classmethod
    def execute_swap_fbu_to_crypto(
        cls,
        user,
        from_currency: str,  # FBU
        to_currency: str,  # BTC, ETH, etc.
        fbu_amount: Decimal,
    ) -> Tuple[bool, Optional[SwapTransaction], Optional[str]]:
        """
        Swap FBU → Crypto (BTC, ETH, etc.)

        IMPORTANT: Envoie de VRAIS crypto depuis le pool vers le wallet user
        Ces crypto sont 100% transférables sur la blockchain
        """

        if from_currency != "FBU":
            return False, None, "Seuls les swaps depuis FBU sont supportés"

        try:
            # 1. Vérifier que l'utilisateur a assez de FBU
            fbu_wallet = user.wallets.get(currency="FBU", is_active=True)

            if fbu_wallet.balance < fbu_amount:
                return (
                    False,
                    None,
                    f"Solde FBU insuffisant. Disponible: {fbu_wallet.balance} FBU",
                )

            # 2. Calculer le montant de crypto à recevoir
            exchange_service = ExchangeService()
            rate = exchange_service.get_exchange_rate(from_currency, to_currency)

            crypto_amount = fbu_amount * rate

            # 3. Calculer les frais (0.5%)
            fee = crypto_amount * cls.SWAP_FEE_PERCENTAGE
            crypto_amount_after_fee = crypto_amount - fee

            # 4. Vérifier les limites
            max_swap = cls._get_max_swap(to_currency)
            if crypto_amount_after_fee > max_swap:
                return (
                    False,
                    None,
                    f"Montant maximum par swap: {max_swap} {to_currency}",
                )

            # 5. Vérifier la liquidité du pool
            pool = cls.get_or_create_pool(to_currency)

            if not pool.has_sufficient_liquidity(crypto_amount_after_fee):
                cls._send_admin_alert(
                    f"🚨 Swap refusé: Pool {to_currency} sans liquidité suffisante\n"
                    f"Demandé: {crypto_amount_after_fee} {to_currency}\n"
                    f"Disponible: {pool.get_available_balance()} {to_currency}"
                )
                return False, None, f"Liquidité insuffisante dans le pool {to_currency}"

            # 6. Obtenir le wallet crypto de l'utilisateur
            try:
                crypto_wallet = user.wallets.get(currency=to_currency, is_active=True)
            except Wallet.DoesNotExist:
                return False, None, f"Vous devez d'abord créer un wallet {to_currency}"

            # 7. Obtenir le wallet du pool (admin wallet)
            pool_wallet = cls._get_pool_wallet(to_currency)
            if not pool_wallet:
                return (
                    False,
                    None,
                    f"Pool {to_currency} non configuré. Contactez l'admin.",
                )

            # 8. Exécuter le swap dans une transaction DB atomique
            with db_transaction.atomic():
                # Créer le SwapTransaction
                swap = SwapTransaction.objects.create(
                    user=user,
                    from_wallet=fbu_wallet,
                    to_wallet=crypto_wallet,
                    from_currency=from_currency,
                    to_currency=to_currency,
                    from_amount=fbu_amount,
                    to_amount=crypto_amount_after_fee,
                    exchange_rate=rate,
                    fee=fee,
                    fee_currency=to_currency,
                    is_fbu_swap=True,
                    status="PENDING",
                )

                # Déduire les FBU du wallet user
                fbu_wallet.balance -= fbu_amount
                fbu_wallet.save()

                # Réserver la liquidité dans le pool
                pool.reserved_balance += crypto_amount_after_fee
                pool.save()

                logger.info(
                    f"[SWAP] User {user.email}: {fbu_amount} FBU → {crypto_amount_after_fee} {to_currency}"
                )

            # 9. Envoyer les VRAIS crypto depuis le pool vers le user
            if to_currency == "BTC":
                success, txid, error = cls._send_btc_from_pool(
                    pool_wallet, crypto_wallet.address, crypto_amount_after_fee
                )
            elif to_currency == "ETH":
                success, txid, error = cls._send_eth_from_pool(
                    pool_wallet, crypto_wallet.address, crypto_amount_after_fee
                )
            else:
                # Pour autres cryptos (pas encore implémenté)
                success = False
                txid = None
                error = f"Swap vers {to_currency} pas encore supporté"

            # 10. Mettre à jour le swap selon le résultat
            with db_transaction.atomic():
                if success:
                    swap.status = "COMPLETED"
                    swap.blockchain_txid = txid
                    swap.completed_at = timezone.now()
                    swap.save()

                    # Déduire du pool et libérer la réserve
                    pool.balance -= crypto_amount_after_fee
                    pool.reserved_balance -= crypto_amount_after_fee
                    pool.total_swaps_out += crypto_amount_after_fee
                    pool.save()

                    # Créer les transactions pour l'historique
                    Transaction.objects.create(
                        user=user,
                        from_wallet=fbu_wallet,
                        amount=fbu_amount,
                        currency="FBU",
                        transaction_type="SWAP",
                        status="CONFIRMED",
                        memo=f"Swap vers {crypto_amount_after_fee} {to_currency}",
                    )

                    Transaction.objects.create(
                        user=user,
                        to_wallet=crypto_wallet,
                        amount=crypto_amount_after_fee,
                        currency=to_currency,
                        transaction_type="SWAP",
                        status="CONFIRMED",
                        txid=txid,
                        memo=f"Swap depuis {fbu_amount} FBU",
                    )

                    logger.info(f"[SWAP] ✅ Swap réussi: {txid}")

                    # Vérifier la santé du pool
                    cls.check_pool_health(to_currency)

                    return True, swap, None
                else:
                    # Échec: rembourser et annuler
                    swap.status = "FAILED"
                    swap.save()

                    fbu_wallet.balance += fbu_amount
                    fbu_wallet.save()

                    pool.reserved_balance -= crypto_amount_after_fee
                    pool.save()

                    logger.error(f"[SWAP] ❌ Échec swap: {error}")

                    return False, None, f"Échec de l'envoi blockchain: {error}"

        except Exception as e:
            logger.error(f"[SWAP] Erreur: {e}")
            import traceback

            traceback.print_exc()
            return False, None, f"Erreur interne: {str(e)}"

    @classmethod
    def execute_swap_crypto_to_fbu(
        cls,
        user,
        from_currency: str,  # BTC, ETH, etc.
        to_currency: str,  # FBU
        crypto_amount: Decimal,
    ) -> Tuple[bool, Optional[SwapTransaction], Optional[str]]:
        """
        Swap Crypto → FBU

        L'utilisateur envoie des crypto au pool, reçoit des FBU
        """

        if to_currency != "FBU":
            return False, None, "Seuls les swaps vers FBU sont supportés"

        try:
            # Vérifier si c'est un utilisateur pool
            from django.db.models import Q
            from accounts.models import User

            is_pool_user = (
                User.objects.filter(
                    Q(email__icontains="pool")
                    | Q(username__in=["pool", "admin", "liquidity_pool"])
                )
                .filter(pk=user.pk)
                .exists()
            )

            # 1. Vérifier que l'utilisateur a assez de crypto
            crypto_wallet = user.wallets.get(currency=from_currency, is_active=True)

            if crypto_wallet.get_available_balance() < crypto_amount:
                return False, None, f"Solde {from_currency} insuffisant"

            # 2. Récupérer le taux de change depuis l'API
            exchange_service = ExchangeService()
            rate = exchange_service.get_exchange_rate(from_currency, to_currency)

            if rate is None:
                return False, None, "Impossible de récupérer le taux de change"

            fbu_amount = crypto_amount * rate

            # 3. Calculer les frais (0.5% en FBU)
            fee = fbu_amount * cls.SWAP_FEE_PERCENTAGE
            fbu_amount_after_fee = round(fbu_amount - fee, 2)  # Arrondir à 2 décimales

            # 4. Obtenir les wallets
            fbu_wallet = user.wallets.get(currency="FBU", is_active=True)

            # Pour les utilisateurs pool, pas besoin de wallet pool physique
            pool_wallet = None if is_pool_user else cls._get_pool_wallet(from_currency)

            if not is_pool_user and not pool_wallet:
                return False, None, f"Pool {from_currency} non configuré"

            # 5. Exécuter le swap
            with db_transaction.atomic():
                swap = SwapTransaction.objects.create(
                    user=user,
                    from_wallet=crypto_wallet,
                    to_wallet=fbu_wallet,
                    from_currency=from_currency,
                    to_currency=to_currency,
                    from_amount=crypto_amount,
                    to_amount=fbu_amount_after_fee,
                    exchange_rate=rate,
                    fee=fee,
                    fee_currency="FBU",
                    is_fbu_swap=True,
                    status="PENDING",
                )

                # Déduire les crypto du wallet user
                crypto_wallet.balance -= crypto_amount
                crypto_wallet.save()

            # 6. Pour les utilisateurs pool, pas de transaction blockchain
            if is_pool_user:
                success = True
                txid = f"pool_internal_{swap.id}"
                error = None
                logger.info(
                    f"[POOL_SWAP] Pool user {user.email} internal swap: {crypto_amount} {from_currency} → {fbu_amount_after_fee} FBU"
                )
            else:
                # Envoyer les crypto au pool
                if from_currency == "BTC":
                    success, txid, error = cls._send_btc_to_pool(
                        crypto_wallet, pool_wallet.address, crypto_amount
                    )
                elif from_currency == "ETH":
                    success, txid, error = cls._send_eth_to_pool(
                        crypto_wallet, pool_wallet.address, crypto_amount
                    )
                else:
                    return False, None, f"Swap pour {from_currency} non supporté"

                if not success:
                    logger.error(f"[SWAP] Échec de la transaction blockchain: {error}")
                    swap.status = "FAILED"
                    swap.save()
                    return False, None, error

                # Mettre à jour le statut de la transaction
                swap.status = "COMPLETED"
                swap.blockchain_txid = txid
                swap.save()

                logger.info(
                    f"[SWAP] Transaction blockchain réussie: {crypto_amount} {from_currency} → {fbu_amount_after_fee} FBU (txid: {txid})"
                )

            return True, swap, None
        except Exception as e:
            logger.error(f"[SWAP] Erreur: {e}")
            return False, None, f"Erreur: {str(e)}"

    @classmethod
    def _send_btc_from_pool(
        cls, pool_wallet: Wallet, to_address: str, amount: Decimal
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """Envoyer des BTC depuis le pool vers un utilisateur"""

        # Récupérer la clé privée du pool
        private_key = pool_wallet.private_key_encrypted.replace("encrypted_", "")

        # Envoyer la transaction réelle
        return BTCTransactionService.send_btc_transaction(
            from_address=pool_wallet.address,
            to_address=to_address,
            amount_btc=amount,
            private_key_hex=private_key,
        )

    @classmethod
    def _send_eth_from_pool(
        cls, pool_wallet: Wallet, to_address: str, amount: Decimal
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """Envoyer des ETH depuis le pool vers un utilisateur"""
        # TODO: Implémenter avec Web3
        return False, None, "ETH swap pas encore implémenté"

    @classmethod
    def _send_btc_to_pool(
        cls, user_wallet: Wallet, pool_address: str, amount: Decimal
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """Envoyer des BTC depuis un utilisateur vers le pool"""

        private_key = user_wallet.private_key_encrypted.replace("encrypted_", "")

        return BTCTransactionService.send_btc_transaction(
            from_address=user_wallet.address,
            to_address=pool_address,
            amount_btc=amount,
            private_key_hex=private_key,
        )

    @classmethod
    def _send_eth_to_pool(
        cls, user_wallet: Wallet, pool_address: str, amount: Decimal
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """Envoyer des ETH depuis un utilisateur vers le pool"""
        # TODO: Implémenter avec Web3
        return False, None, "ETH swap pas encore implémenté"

    @classmethod
    def _get_pool_wallet(cls, currency: str) -> Optional[Wallet]:
        """
        Obtenir le wallet du pool (wallet admin)

        IMPORTANT: Ce wallet doit être créé manuellement par l'admin
        et alimenté avec de vrais fonds
        """
        try:
            # Chercher un wallet avec username 'pool' ou 'admin
            from accounts.models import User

            pool_user = User.objects.filter(
                username__in=["pool", "admin", "liquidity_pool"]
            ).first()

            if not pool_user:
                logger.error(f"[POOL] Aucun utilisateur pool trouvé pour {currency}")
                return None

            pool_wallet = pool_user.wallets.filter(
                currency=currency, is_active=True
            ).first()

            if not pool_wallet:
                logger.error(f"[POOL] Aucun wallet pool trouvé pour {currency}")

            return pool_wallet

        except Exception as e:
            logger.error(f"[POOL] Erreur récupération wallet pool: {e}")
            return None

    @classmethod
    def _get_max_swap(cls, currency: str) -> Decimal:
        """Obtenir le montant maximum par swap"""
        limits = {
            "BTC": cls.MAX_SWAP_BTC,
            "ETH": cls.MAX_SWAP_ETH,
            "USDT": Decimal("1000"),
            "USDC": Decimal("1000"),
        }
        return limits.get(currency, Decimal("1"))

    @classmethod
    def _get_min_reserve(cls, currency: str) -> Decimal:
        """Obtenir la réserve minimum du pool"""
        reserves = {
            "BTC": cls.MIN_POOL_RESERVE_BTC,
            "ETH": cls.MIN_POOL_RESERVE_ETH,
            "USDT": Decimal("5000"),
            "USDC": Decimal("5000"),
        }
        return reserves.get(currency, Decimal("10"))

    @classmethod
    def _send_admin_alert(cls, message: str):
        """Envoyer une alerte à l'admin"""
        logger.warning(f"[ADMIN_ALERT] {message}")

        # TODO: Implémenter notifications (email, Telegram, etc.)
        # Pour l'instant, juste logger

    @classmethod
    def get_swap_quote(
        cls, from_currency: str, to_currency: str, amount: Decimal
    ) -> Dict:
        """
        Obtenir un devis pour un swap

        Retourne les montants, frais, et disponibilité
        """
        try:
            exchange_service = ExchangeService()
            rate = exchange_service.get_exchange_rate(from_currency, to_currency)

            output_amount = amount * rate
            fee = output_amount * cls.SWAP_FEE_PERCENTAGE
            output_after_fee = output_amount - fee

            # Vérifier la liquidité si swap FBU → Crypto
            can_execute = True
            reason = None

            if from_currency == "FBU" and to_currency != "FBU":
                pool = cls.get_or_create_pool(to_currency)

                if not pool.has_sufficient_liquidity(output_after_fee):
                    can_execute = False
                    reason = f"Liquidité insuffisante dans le pool {to_currency}"

                max_swap = cls._get_max_swap(to_currency)
                if output_after_fee > max_swap:
                    can_execute = False
                    reason = f"Montant maximum: {max_swap} {to_currency}"

            return {
                "from_currency": from_currency,
                "to_currency": to_currency,
                "from_amount": str(amount),
                "to_amount": str(output_after_fee),
                "exchange_rate": str(rate),
                "fee": str(fee),
                "fee_percentage": str(cls.SWAP_FEE_PERCENTAGE * 100),
                "can_execute": can_execute,
                "reason": reason,
            }

        except Exception as e:
            logger.error(f"[SWAP_QUOTE] Erreur: {e}")
            return {"error": str(e), "can_execute": False}
