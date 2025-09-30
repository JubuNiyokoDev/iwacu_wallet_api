from rest_framework import status, generics, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.db.models import Sum
from .models import Wallet, UTXO, ExchangeRate
from .serializers import (
    WalletSerializer, WalletCreateSerializer, UTXOSerializer,
    ExchangeRateSerializer, WalletBalanceSerializer, SendCryptoSerializer
)
from .services import BlockchainService, ExchangeService
from transactions.models import Transaction
from decimal import Decimal

class WalletListCreateView(generics.ListCreateAPIView):
    serializer_class = WalletSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return Wallet.objects.filter(user=self.request.user, is_active=True)
    
    def create(self, request, *args, **kwargs):
        serializer = WalletCreateSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        
        currency = serializer.validated_data['currency']
        
        try:
            if currency == 'BCT':
                # Créer un wallet Bitcoin avec le service blockchain
                blockchain_service = BlockchainService()
                wallet = blockchain_service.create_wallet(request.user, currency)
            else:
                # Créer un wallet simple pour FBU/USDT
                wallet = Wallet.objects.create(
                    user=request.user,
                    currency=currency,
                    address=f"{currency.lower()}_{request.user.id}_{len(request.user.wallets.all()) + 1}",
                    private_key_encrypted="",
                    public_key=""
                )
            
            return Response({
                'message': f'Wallet ya {currency} yarakozwe neza',
                'wallet': WalletSerializer(wallet).data
            }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            return Response({
                'error': f'Ikosa mu gukora wallet: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def wallet_balance(request):
    """Récupérer le solde total de l'utilisateur"""
    wallets = request.user.wallets.filter(is_active=True)
    
    # Mettre à jour les soldes Bitcoin depuis la blockchain
    blockchain_service = BlockchainService()
    for wallet in wallets.filter(currency='BCT'):
        try:
            blockchain_service.update_wallet_utxos(wallet)
        except Exception:
            pass  # Continuer même si une mise à jour échoue
    
    # Calculer les totaux
    totals = {
        'total_bct': wallets.filter(currency='BCT').aggregate(Sum('balance'))['balance__sum'] or Decimal('0'),
        'total_fbu': wallets.filter(currency='FBU').aggregate(Sum('balance'))['balance__sum'] or Decimal('0'),
        'total_usdt': wallets.filter(currency='USDT').aggregate(Sum('balance'))['balance__sum'] or Decimal('0'),
    }
    
    serializer = WalletBalanceSerializer(totals)
    return Response(serializer.data)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def wallet_detail(request, wallet_id):
    """Détails d'un wallet spécifique"""
    try:
        wallet = Wallet.objects.get(id=wallet_id, user=request.user)
        
        # Mettre à jour le solde si c'est un wallet Bitcoin
        if wallet.currency == 'BCT':
            blockchain_service = BlockchainService()
            blockchain_service.update_wallet_utxos(wallet)
        
        return Response({
            'wallet': WalletSerializer(wallet).data,
            'utxos': UTXOSerializer(wallet.utxos.filter(is_spent=False), many=True).data
        })
    except Wallet.DoesNotExist:
        return Response({
            'error': 'Wallet ntiboneka'
        }, status=status.HTTP_404_NOT_FOUND)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def send_crypto(request):
    """Envoyer des cryptomonnaies"""
    serializer = SendCryptoSerializer(data=request.data)
    if serializer.is_valid():
        try:
            currency = serializer.validated_data['currency']
            amount = serializer.validated_data['amount']
            to_address = serializer.validated_data['to_address']
            memo = serializer.validated_data.get('memo', '')
            
            # Récupérer le wallet de l'utilisateur
            wallet = request.user.wallets.get(currency=currency, is_active=True)
            
            if wallet.balance < amount:
                return Response({
                    'error': 'Amafaranga ntahagije'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            if currency == 'BCT':
                # Utiliser le service blockchain pour Bitcoin
                blockchain_service = BlockchainService()
                txid = blockchain_service.create_transaction(wallet, to_address, amount)
                
                if txid:
                    # Créer l'enregistrement de transaction
                    transaction = Transaction.objects.create(
                        user=request.user,
                        from_wallet=wallet,
                        to_address=to_address,
                        amount=amount,
                        currency=currency,
                        txid=txid,
                        transaction_type='SEND',
                        status='PENDING',
                        memo=memo
                    )
                    
                    return Response({
                        'message': 'Transaction yoherejwe neza',
                        'txid': txid,
                        'transaction_id': transaction.id
                    })
                else:
                    return Response({
                        'error': 'Ikosa mu kohereza transaction'
                    }, status=status.HTTP_400_BAD_REQUEST)
            else:
                # Pour USDT et autres (simulation)
                transaction = Transaction.objects.create(
                    user=request.user,
                    from_wallet=wallet,
                    to_address=to_address,
                    amount=amount,
                    currency=currency,
                    transaction_type='SEND',
                    status='CONFIRMED',  # Simulation: confirmé immédiatement
                    memo=memo
                )
                
                # Déduire du solde
                wallet.balance -= amount
                wallet.save()
                
                return Response({
                    'message': 'Transaction yoherejwe neza',
                    'transaction_id': transaction.id
                })
                
        except Wallet.DoesNotExist:
            return Response({
                'error': f'Ntufise wallet ya {currency}'
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({
                'error': f'Ikosa: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def exchange_rates(request):
    """Récupérer les taux de change"""
    exchange_service = ExchangeService()
    
    rates_data = []
    currencies = ['BCT', 'FBU', 'USDT']
    
    for from_curr in currencies:
        for to_curr in currencies:
            if from_curr != to_curr:
                rate = exchange_service.get_exchange_rate(from_curr, to_curr)
                rates_data.append({
                    'from_currency': from_curr,
                    'to_currency': to_curr,
                    'rate': rate,
                    'timestamp': None
                })
    
    return Response(rates_data)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def refresh_balance(request, wallet_id):
    """Actualiser le solde d'un wallet"""
    try:
        wallet = Wallet.objects.get(id=wallet_id, user=request.user)
        
        if wallet.currency == 'BCT':
            blockchain_service = BlockchainService()
            blockchain_service.update_wallet_utxos(wallet)
            
            return Response({
                'message': 'Solde yaravuguruwe',
                'balance': wallet.balance
            })
        else:
            return Response({
                'message': 'Solde ntikenewe kuvugururwa',
                'balance': wallet.balance
            })
            
    except Wallet.DoesNotExist:
        return Response({
            'error': 'Wallet ntiboneka'
        }, status=status.HTTP_404_NOT_FOUND)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def wallet_utxos(request, wallet_id):
    """Récupérer les UTXO d'un wallet Bitcoin"""
    try:
        wallet = Wallet.objects.get(id=wallet_id, user=request.user, currency='BCT')
        utxos = wallet.utxos.filter(is_spent=False)
        
        return Response({
            'utxos': UTXOSerializer(utxos, many=True).data,
            'total_utxos': utxos.count(),
            'total_amount': sum(utxo.amount for utxo in utxos)
        })
        
    except Wallet.DoesNotExist:
        return Response({
            'error': 'Wallet ya Bitcoin ntiboneka'
        }, status=status.HTTP_404_NOT_FOUND)