from rest_framework import status, generics, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.db import models
from django.db.models import Q, Sum
from .models import Transaction, Exchange
from .serializers import (
    TransactionSerializer, TransactionDetailSerializer,
    ExchangeSerializer, CreateExchangeSerializer
)
from wallet.services import ExchangeService
from wallet.models import Wallet

class TransactionListView(generics.ListAPIView):
    serializer_class = TransactionSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        queryset = Transaction.objects.filter(user=user).order_by('-created_at')
        
        # Filtres optionnels
        currency = self.request.query_params.get('currency')
        transaction_type = self.request.query_params.get('type')
        status_filter = self.request.query_params.get('status')
        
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

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def create_exchange(request):
    """Créer un échange entre devises"""
    serializer = CreateExchangeSerializer(data=request.data)
    if serializer.is_valid():
        try:
            from_currency = serializer.validated_data['from_currency']
            to_currency = serializer.validated_data['to_currency']
            amount = serializer.validated_data['amount']
            
            # Vérifier que l'utilisateur a les wallets nécessaires
            try:
                from_wallet = request.user.wallets.get(currency=from_currency, is_active=True)
                to_wallet = request.user.wallets.get(currency=to_currency, is_active=True)
            except Wallet.DoesNotExist:
                return Response({
                    'error': 'Ugomba kugira wallets zombi'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Exécuter l'échange
            exchange_service = ExchangeService()
            exchange = exchange_service.execute_exchange(
                request.user, from_currency, to_currency, amount
            )
            
            # Créer les transactions correspondantes
            Transaction.objects.create(
                user=request.user,
                from_wallet=from_wallet,
                amount=amount,
                currency=from_currency,
                transaction_type='EXCHANGE',
                status='CONFIRMED',
                memo=f'Échange vers {to_currency}'
            )
            
            Transaction.objects.create(
                user=request.user,
                to_wallet=to_wallet,
                amount=exchange.to_amount,
                currency=to_currency,
                transaction_type='EXCHANGE',
                status='CONFIRMED',
                memo=f'Échange depuis {from_currency}'
            )
            
            return Response({
                'message': 'Échange yakorwe neza',
                'exchange': ExchangeSerializer(exchange).data
            })
            
        except Exception as e:
            return Response({
                'error': f'Ikosa mu guhindura: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def exchange_history(request):
    """Historique des échanges"""
    exchanges = Exchange.objects.filter(user=request.user).order_by('-created_at')
    serializer = ExchangeSerializer(exchanges, many=True)
    return Response(serializer.data)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def transaction_stats(request):
    """Statistiques des transactions"""
    user = request.user
    
    # Statistiques par type
    stats = {
        'total_transactions': user.transactions.count(),
        'pending_transactions': user.transactions.filter(status='PENDING').count(),
        'confirmed_transactions': user.transactions.filter(status='CONFIRMED').count(),
        'failed_transactions': user.transactions.filter(status='FAILED').count(),
        
        'sent_transactions': user.transactions.filter(transaction_type='SEND').count(),
        'received_transactions': user.transactions.filter(transaction_type='RECEIVE').count(),
        'exchange_transactions': user.transactions.filter(transaction_type='EXCHANGE').count(),
        
        'total_exchanges': user.exchanges.count(),
        'completed_exchanges': user.exchanges.filter(status='CONFIRMED').count(),
    }
    
    # Montants par devise
    for currency in ['BCT', 'FBU', 'USDT']:
        sent_amount = user.transactions.filter(
            transaction_type='SEND', 
            currency=currency, 
            status='CONFIRMED'
        ).aggregate(total=models.Sum('amount'))['total'] or 0
        
        received_amount = user.transactions.filter(
            transaction_type='RECEIVE', 
            currency=currency, 
            status='CONFIRMED'
        ).aggregate(total=models.Sum('amount'))['total'] or 0
        
        stats[f'sent_{currency.lower()}'] = sent_amount
        stats[f'received_{currency.lower()}'] = received_amount
    
    return Response(stats)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def cancel_transaction(request, transaction_id):
    """Annuler une transaction en attente"""
    try:
        transaction = Transaction.objects.get(
            id=transaction_id, 
            user=request.user, 
            status='PENDING'
        )
        
        # Seules les transactions en attente peuvent être annulées
        if transaction.status != 'PENDING':
            return Response({
                'error': 'Ntushobora guhagarika transaction yemejwe'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        transaction.status = 'CANCELLED'
        transaction.save()
        
        # Rembourser le montant si c'était un envoi
        if transaction.transaction_type == 'SEND' and transaction.from_wallet:
            transaction.from_wallet.balance += transaction.amount
            transaction.from_wallet.save()
        
        return Response({
            'message': 'Transaction yahagaritswe'
        })
        
    except Transaction.DoesNotExist:
        return Response({
            'error': 'Transaction ntiboneka'
        }, status=status.HTTP_404_NOT_FOUND)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def recent_transactions(request):
    """Transactions récentes (dernières 10)"""
    transactions = Transaction.objects.filter(
        user=request.user
    ).order_by('-created_at')[:10]
    
    serializer = TransactionSerializer(transactions, many=True)
    return Response(serializer.data)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def check_transaction_status(request, txid):
    """Vérifier le statut d'une transaction sur la blockchain"""
    try:
        transaction = Transaction.objects.get(txid=txid, user=request.user)
        
        if transaction.currency == 'BCT':
            from wallet.services import BlockchainService
            blockchain_service = BlockchainService()
            
            status_info = blockchain_service.get_transaction_status(txid)
            if status_info:
                if status_info['confirmations']:
                    transaction.status = 'CONFIRMED'
                    transaction.confirmations = 1  # Simplifié
                    transaction.block_height = status_info.get('block_height')
                    transaction.save()
                
                return Response({
                    'status': transaction.status,
                    'confirmations': transaction.confirmations,
                    'block_height': transaction.block_height
                })
        
        return Response({
            'status': transaction.status,
            'confirmations': transaction.confirmations
        })
        
    except Transaction.DoesNotExist:
        return Response({
            'error': 'Transaction ntiboneka'
        }, status=status.HTTP_404_NOT_FOUND)