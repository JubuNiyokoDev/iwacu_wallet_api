import logging
from decimal import Decimal
from wallet.models import Wallet

logger = logging.getLogger(__name__)


class BlockchainSyncService:
    """Service unifié pour synchronisation blockchain"""

    @classmethod
    def get_real_btc_balance(cls, address: str) -> tuple[Decimal, bool]:
        """
        Obtenir le vrai solde BTC depuis Blockstream (rapide, pas de limite)
        Returns: (balance, success)
        """
        try:
            from core.services.btc_transaction_service import BTCTransactionService

            balance = BTCTransactionService.get_real_balance(address)
            return (balance, True)
        except Exception as e:
            logger.error(f"Erreur récupération solde BTC {address}: {e}")
            return (Decimal("0"), False)

    @classmethod
    def get_real_eth_balance(cls, address: str) -> tuple[Decimal, bool]:
        """
        Obtenir le vrai solde ETH depuis Sepolia testnet
        Returns: (balance, success)
        """
        try:
            import requests

            url = f"https://api-sepolia.etherscan.io/api?module=account&action=balance&address={address}&tag=latest"

            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                result = response.json()
                if result.get("status") == "1":
                    balance_wei = int(result.get("result", "0"))
                    balance_eth = Decimal(balance_wei) / Decimal("1e18")
                    return (balance_eth, True)
        except Exception as e:
            logger.error(f"Erreur récupération solde ETH {address}: {e}")

        return (Decimal("0"), False)

    @classmethod
    def sync_wallet_balance(cls, wallet: Wallet) -> bool:
        """Synchroniser le solde d'un wallet depuis la blockchain"""
        try:
            # Skip pool wallets entirely - they use internal balance management
            from django.db.models import Q
            from accounts.models import User

            is_pool_wallet = (
                User.objects.filter(
                    Q(email__icontains="pool")
                    | Q(username__in=["pool", "admin", "liquidity_pool"])
                )
                .filter(pk=wallet.user.pk)
                .exists()
            )

            if is_pool_wallet:
                logger.info(
                    f"[SYNC] Skipping pool wallet {wallet.currency} for user {wallet.user.email}"
                )
                return True  # Return success to avoid errors

            old_balance = wallet.balance

            if wallet.currency == "BTC":
                real_balance, success = cls.get_real_btc_balance(wallet.address)
            elif wallet.currency == "ETH":
                real_balance, success = cls.get_real_eth_balance(wallet.address)
            else:
                return True

            # Ne mettre à jour QUE si la requête a réussi
            if not success:
                logger.warning(
                    f"[SYNC] Échec récupération solde {wallet.currency} {wallet.address[:20]}... - Balance NON mise à jour (reste {old_balance})"
                )
                return False

            # Mettre à jour seulement si différent
            if wallet.balance != real_balance:
                wallet.balance = real_balance
                wallet.save()
                logger.info(
                    f"[SYNC] {wallet.currency} {wallet.address[:20]}... : {old_balance} -> {real_balance}"
                )

            return True
        except Exception as e:
            logger.error(f"Erreur sync wallet {wallet.id}: {e}")
            return False

    @classmethod
    def sync_all_wallets(cls):
        """Synchroniser tous les wallets BTC et ETH (excluant les wallets pool)"""
        from django.db.models import Q

        # Identifier les utilisateurs pool (par email ou username)
        pool_wallets = Wallet.objects.filter(
            Q(user__email__icontains="pool")
            | Q(user__username__in=["pool", "admin", "liquidity_pool"]),
            currency__in=["BTC", "ETH"],
            is_active=True,
        ).select_related("user")

        pool_user_ids = pool_wallets.values_list("user_id", flat=True).distinct()
        logger.info(
            f"[SYNC_ALL] Found {len(pool_user_ids)} pool users to exclude: {[w.user.email for w in pool_wallets]}"
        )

        # Exclure les wallets des utilisateurs pool
        btc_wallets = (
            Wallet.objects.filter(currency="BTC", is_active=True)
            .exclude(user_id__in=pool_user_ids)
            .select_related("user")
        )

        eth_wallets = (
            Wallet.objects.filter(currency="ETH", is_active=True)
            .exclude(user_id__in=pool_user_ids)
            .select_related("user")
        )

        logger.info(
            f"[SYNC_ALL] Will sync {btc_wallets.count()} BTC and {eth_wallets.count()} ETH wallets"
        )

        # Log all BTC wallets being processed
        for wallet in btc_wallets:
            logger.info(
                f"[SYNC_ALL] Processing BTC wallet {wallet.address[:20]}... (user: {wallet.user.email})"
            )
            cls.sync_wallet_balance(wallet)

        for wallet in eth_wallets:
            logger.info(
                f"[SYNC_ALL] Processing ETH wallet {wallet.address[:20]}... (user: {wallet.user.email})"
            )
            cls.sync_wallet_balance(wallet)
