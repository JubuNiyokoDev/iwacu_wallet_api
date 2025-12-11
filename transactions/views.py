from rest_framework import status, generics, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.db import models
from django.db.models import Q, Sum

from core.services.blockchain_service import BlockchainService
from .models import Transaction, Exchange
from .serializers import (
    TransactionSerializer,
    TransactionDetailSerializer,
    ExchangeSerializer,
    CreateExchangeSerializer,
)

from wallet.models import Wallet


class TransactionListView(generics.ListAPIView):
    serializer_class = TransactionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = Transaction.objects.filter(user=user).order_by("-created_at")

        # Filtres optionnels
        currency = self.request.query_params.get("currency")
        transaction_type = self.request.query_params.get("type")
        status_filter = self.request.query_params.get("status")

        if currency:
            queryset = queryset.filter(currency=currency)
        if transaction_type:
            queryset = queryset.filter(transaction_type=transaction_type)
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        return queryset


class TransactionDetailView(generics.RetrieveAPIView):
    serializer_class = TransactionDetailSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Transaction.objects.filter(user=self.request.user)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def create_exchange(request):
    """
    Créer un swap entre devises

    Supporte 2 modes:
    1. Swap avec pool interne (FBU ↔ Crypto) - Custodial
    2. Swap cross-chain décentralisé via SwapKit/THORChain - Non-custodial

    POST /api/transactions/exchange/
    {
        "from_currency": "BTC",
        "to_currency": "ETH",
        "amount": "0.001",
        "swap_type": "thorchain" (optionnel, auto-détecté),
        "destination_address": "0x..." (optionnel pour THORChain),
        "memo": "..." (généré automatiquement pour THORChain)
    }
    """
    serializer = CreateExchangeSerializer(data=request.data)
    if serializer.is_valid():
        try:
            from_currency = serializer.validated_data["from_currency"]
            to_currency = serializer.validated_data["to_currency"]
            amount = serializer.validated_data["amount"]

            swap_type = request.data.get("swap_type", "auto")
            destination_address = request.data.get("destination_address")

            # Vérifier que l'utilisateur a les wallets nécessaires
            try:
                from_wallet = request.user.wallets.get(
                    currency=from_currency, is_active=True
                )
                to_wallet = request.user.wallets.get(
                    currency=to_currency, is_active=True
                )
            except Wallet.DoesNotExist:
                return Response(
                    {"error": "Ugomba kugira wallets zombi"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Déterminer le type de swap
            is_fbu_swap = from_currency == "FBU" or to_currency == "FBU"

            if is_fbu_swap:
                # ========================================
                # MODE 1: SWAP AVEC POOL INTERNE (CUSTODIAL)
                # ========================================
                from core.services.liquidity_pool_service import LiquidityPoolService

                if from_currency == "FBU" and to_currency != "FBU":
                    # Swap FBU → Crypto (envoie de VRAIS crypto depuis le pool)
                    success, swap, error = (
                        LiquidityPoolService.execute_swap_fbu_to_crypto(
                            user=request.user,
                            from_currency=from_currency,
                            to_currency=to_currency,
                            fbu_amount=amount,
                        )
                    )

                    if not success:
                        return Response(
                            {"error": error}, status=status.HTTP_400_BAD_REQUEST
                        )

                    return Response(
                        {
                            "message": f"Swap yakorwe neza! Wakiriye {swap.to_amount} {to_currency} (transférable sur blockchain)",
                            "swap_type": "internal_pool",
                            "is_custodial": True,
                            "swap": {
                                "id": str(swap.id),
                                "from_amount": str(swap.from_amount),
                                "from_currency": swap.from_currency,
                                "to_amount": str(swap.to_amount),
                                "to_currency": swap.to_currency,
                                "exchange_rate": str(swap.exchange_rate),
                                "fee": str(swap.fee),
                                "txid": swap.blockchain_txid,
                                "status": swap.status,
                                "explorer_url": (
                                    f"https://blockstream.info/testnet/tx/{swap.blockchain_txid}"
                                    if swap.blockchain_txid and to_currency == "BTC"
                                    else None
                                ),
                            },
                        }
                    )

                elif from_currency != "FBU" and to_currency == "FBU":
                    # Swap Crypto → FBU (envoie crypto au pool)
                    success, swap, error = (
                        LiquidityPoolService.execute_swap_crypto_to_fbu(
                            user=request.user,
                            from_currency=from_currency,
                            to_currency=to_currency,
                            crypto_amount=amount,
                        )
                    )

                    if not success:
                        return Response(
                            {"error": error}, status=status.HTTP_400_BAD_REQUEST
                        )

                    return Response(
                        {
                            "message": f"Swap yakorwe neza! Wakiriye {swap.to_amount} FBU",
                            "swap_type": "internal_pool",
                            "is_custodial": True,
                            "swap": {
                                "id": str(swap.id),
                                "from_amount": str(swap.from_amount),
                                "from_currency": swap.from_currency,
                                "to_amount": str(swap.to_amount),
                                "to_currency": swap.to_currency,
                                "exchange_rate": str(swap.exchange_rate),
                                "fee": str(swap.fee),
                                "txid": swap.blockchain_txid,
                                "status": swap.status,
                            },
                        }
                    )

            else:
                # ========================================
                # MODE 2: SWAP CROSS-CHAIN DÉCENTRALISÉ (NON-CUSTODIAL)
                # Via SwapKit/THORChain - TEMPORAIREMENT DÉSACTIVÉ
                # ========================================
                return Response(
                    {
                        "error": "Swap cross-chain temporairement indisponible. Utilisez uniquement les swaps FBU ↔ Crypto pour le moment.",
                        "available_swap_types": ["FBU_to_BTC", "BTC_to_FBU"],
                        "note": "THORChain/SwapKit API est bloqué par Cloudflare",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        except Exception as e:
            import traceback

            traceback.print_exc()
            return Response(
                {"error": f"Ikosa mu guhindura: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def exchange_history(request):
    """Historique des échanges"""
    exchanges = Exchange.objects.filter(user=request.user).order_by("-created_at")
    serializer = ExchangeSerializer(exchanges, many=True)
    return Response(serializer.data)


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def transaction_stats(request):
    """Statistiques des transactions"""
    user = request.user

    # Statistiques par type
    stats = {
        "total_transactions": user.transactions.count(),
        "pending_transactions": user.transactions.filter(status="PENDING").count(),
        "confirmed_transactions": user.transactions.filter(status="CONFIRMED").count(),
        "failed_transactions": user.transactions.filter(status="FAILED").count(),
        "sent_transactions": user.transactions.filter(transaction_type="SEND").count(),
        "received_transactions": user.transactions.filter(
            transaction_type="RECEIVE"
        ).count(),
        "exchange_transactions": user.transactions.filter(
            transaction_type="EXCHANGE"
        ).count(),
        "total_exchanges": user.exchanges.count(),
        "completed_exchanges": user.exchanges.filter(status="CONFIRMED").count(),
    }

    # Montants par devise
    for currency in ["BCT", "FBU", "USDT"]:
        sent_amount = (
            user.transactions.filter(
                transaction_type="SEND", currency=currency, status="CONFIRMED"
            ).aggregate(total=models.Sum("amount"))["total"]
            or 0
        )

        received_amount = (
            user.transactions.filter(
                transaction_type="RECEIVE", currency=currency, status="CONFIRMED"
            ).aggregate(total=models.Sum("amount"))["total"]
            or 0
        )

        stats[f"sent_{currency.lower()}"] = sent_amount
        stats[f"received_{currency.lower()}"] = received_amount

    return Response(stats)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def cancel_transaction(request, transaction_id):
    """Annuler une transaction en attente"""
    try:
        transaction = Transaction.objects.get(
            id=transaction_id, user=request.user, status="PENDING"
        )

        # Seules les transactions en attente peuvent être annulées
        if transaction.status != "PENDING":
            return Response(
                {"error": "Ntushobora guhagarika transaction yemejwe"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        transaction.status = "CANCELLED"
        transaction.save()

        # Rembourser le montant si c'était un envoi
        if transaction.transaction_type == "SEND" and transaction.from_wallet:
            transaction.from_wallet.balance += transaction.amount
            transaction.from_wallet.save()

        return Response({"message": "Transaction yahagaritswe"})

    except Transaction.DoesNotExist:
        return Response(
            {"error": "Transaction ntiboneka"}, status=status.HTTP_404_NOT_FOUND
        )


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def recent_transactions(request):
    """Transactions récentes (dernières 10)"""
    transactions = Transaction.objects.filter(user=request.user).order_by(
        "-created_at"
    )[:10]

    serializer = TransactionSerializer(transactions, many=True)
    return Response(serializer.data)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def get_swap_quote(request):
    """
    Obtenir un devis pour un swap avant de l'exécuter

    Supporte 2 modes:
    1. Swap avec pool interne (FBU ↔ Crypto)
    2. Swap cross-chain décentralisé via SwapKit/THORChain

    POST /api/transactions/swap-quote/
    {
        "from_currency": "BTC",
        "to_currency": "ETH",
        "amount": "0.001",
        "destination_address": "0x..." (optionnel, pour SwapKit)
    }
    """
    from core.services.liquidity_pool_service import LiquidityPoolService
    from core.services.swapkit_service import SwapKitService
    from decimal import Decimal

    from_currency = request.data.get("from_currency")
    to_currency = request.data.get("to_currency")
    amount = request.data.get("amount")
    destination_address = request.data.get("destination_address")

    if not all([from_currency, to_currency, amount]):
        return Response(
            {"error": "from_currency, to_currency et amount sont requis"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        amount_decimal = Decimal(str(amount))

        # Déterminer le type de swap
        is_fbu_swap = from_currency == "FBU" or to_currency == "FBU"

        if is_fbu_swap:
            # Swap avec pool interne (custodial)
            quote = LiquidityPoolService.get_swap_quote(
                from_currency=from_currency,
                to_currency=to_currency,
                amount=amount_decimal,
            )
            quote["swap_type"] = "internal_pool"
            quote["is_custodial"] = True
        else:
            # Swap cross-chain décentralisé via SwapKit/THORChain (non-custodial)
            if not destination_address:
                # Utiliser l'adresse du wallet de l'utilisateur
                try:
                    to_wallet = request.user.wallets.get(
                        currency=to_currency, is_active=True
                    )
                    destination_address = to_wallet.address
                except Wallet.DoesNotExist:
                    return Response(
                        {"error": f"Vous devez créer un wallet {to_currency} d'abord"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            quote = SwapKitService.estimate_swap_output(
                from_currency=from_currency,
                to_currency=to_currency,
                amount=amount_decimal,
                destination_address=destination_address,
            )

            if quote:
                quote["swap_type"] = "thorchain_crosschain"
                quote["is_custodial"] = False
                quote["from_currency"] = from_currency
                quote["to_currency"] = to_currency
                quote["from_amount"] = str(amount_decimal)
            else:
                return Response(
                    {"error": "Impossible d'obtenir un devis SwapKit/THORChain"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        return Response(quote)

    except Exception as e:
        import traceback

        traceback.print_exc()
        return Response(
            {"error": f"Erreur: {str(e)}"}, status=status.HTTP_400_BAD_REQUEST
        )


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def pool_status(request):
    """
    Obtenir le statut de tous les pools de liquidité

    GET /api/transactions/pool-status/
    """
    from core.services.liquidity_pool_service import LiquidityPoolService
    from wallet.models import LiquidityPool

    pools = LiquidityPool.objects.all()

    pool_statuses = []
    for pool in pools:
        health = LiquidityPoolService.check_pool_health(pool.currency)
        pool_statuses.append(health)

    return Response({"pools": pool_statuses, "total_pools": len(pool_statuses)})


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def check_transaction_status(request, txid):
    """Vérifier le statut d'une transaction sur la blockchain"""
    try:
        transaction = Transaction.objects.get(txid=txid, user=request.user)

        if transaction.currency == "BCT":
            blockchain_service = BlockchainService()

            status_info = blockchain_service.get_transaction_status(txid)
            if status_info:
                if status_info["confirmations"]:
                    transaction.status = "CONFIRMED"
                    transaction.confirmations = 1  # Simplifié
                    transaction.block_height = status_info.get("block_height")
                    transaction.save()

                return Response(
                    {
                        "status": transaction.status,
                        "confirmations": transaction.confirmations,
                        "block_height": transaction.block_height,
                    }
                )

        return Response(
            {"status": transaction.status, "confirmations": transaction.confirmations}
        )

    except Transaction.DoesNotExist:
        return Response(
            {"error": "Transaction ntiboneka"}, status=status.HTTP_404_NOT_FOUND
        )
