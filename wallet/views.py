from rest_framework import status, generics, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.db.models import Sum
from .models import Wallet, UTXO, ExchangeRate
import time
from .serializers import (
    WalletSerializer, WalletCreateSerializer, UTXOSerializer,
    ExchangeRateSerializer, WalletBalanceSerializer, SendCryptoSerializer
)
from transactions.models import Transaction
from core.services.exchange_service import ExchangeService
from core.services.yadio_service import YadioService
from core.services.blockchain_service import BlockchainService
from core.services.blockchain_sync_service import BlockchainSyncService
from transactions.models import Transaction
from decimal import Decimal

class WalletListCreateView(generics.ListCreateAPIView):
    serializer_class = WalletSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return Wallet.objects.filter(user=self.request.user, is_active=True)
    
    def list(self, request, *args, **kwargs):
        # Synchroniser les soldes depuis la blockchain avant d'afficher
        wallets = self.get_queryset()
        for wallet in wallets:
            if wallet.currency in ['BTC', 'ETH']:
                try:
                    BlockchainSyncService.sync_wallet_balance(wallet)
                except Exception as e:
                    print(f"[WALLET_LIST] Error syncing {wallet.currency}: {e}")
        
        return super().list(request, *args, **kwargs)
    
    def create(self, request, *args, **kwargs):
        print(f"DEBUG: Creating wallet with data: {request.data}")
        
        serializer = WalletCreateSerializer(data=request.data, context={'request': request})
        
        if not serializer.is_valid():
            print(f"DEBUG: Serializer errors: {serializer.errors}")
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        currency = serializer.validated_data['currency']
        print(f"DEBUG: Creating wallet for currency: {currency}")
        
        try:
            # Créer le wallet avec une vraie adresse blockchain
            print(f"DEBUG: Calling BlockchainService.create_wallet_address for {currency}")
            wallet_data = BlockchainService.create_wallet_address(currency, request.user.id)
            print(f"DEBUG: Wallet data received: {wallet_data}")
            
            if not wallet_data:
                print(f"DEBUG: No wallet data returned for {currency}")
                return Response({
                    'error': f'Ikosa mu gukora wallet ya {currency}'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            print(f"DEBUG: Creating Wallet object in database")
            wallet = Wallet.objects.create(
                user=request.user,
                currency=currency,
                address=wallet_data['address'],
                private_key_encrypted=wallet_data.get('private_key_encrypted', ''),
                public_key=wallet_data.get('public_key', ''),
                network=wallet_data.get('network', 'mainnet')
            )
            print(f"DEBUG: Wallet created successfully: {wallet.id} with balance: {wallet.balance}")
            
            return Response({
                'message': f'Wallet ya {currency} yarakozwe neza',
                'wallet': WalletSerializer(wallet).data
            }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            print(f"DEBUG: Exception in wallet creation: {str(e)}")
            import traceback
            traceback.print_exc()
            return Response({
                'error': f'Ikosa mu gukora wallet: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def wallet_balance(request):
    """Récupérer le solde total de l'utilisateur"""
    wallets = request.user.wallets.filter(is_active=True)
    
    # Calculer les totaux (Celery sync automatiquement)
    totals = {
        'total_btc': wallets.filter(currency='BTC').aggregate(Sum('balance'))['balance__sum'] or Decimal('0'),
        'total_fbu': wallets.filter(currency='FBU').aggregate(Sum('balance'))['balance__sum'] or Decimal('0'),
        'total_usdt': wallets.filter(currency='USDT').aggregate(Sum('balance'))['balance__sum'] or Decimal('0'),
        'total_eth': wallets.filter(currency='ETH').aggregate(Sum('balance'))['balance__sum'] or Decimal('0'),
        'total_usdc': wallets.filter(currency='USDC').aggregate(Sum('balance'))['balance__sum'] or Decimal('0'),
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
    """Envoyer des cryptomonnaies avec vraie transaction blockchain"""
    print(f"[SEND_CRYPTO] Received data: {request.data}")
    print(f"[SEND_CRYPTO] User: {request.user.email}")
    
    serializer = SendCryptoSerializer(data=request.data)
    if not serializer.is_valid():
        print(f"[SEND_CRYPTO] Validation errors: {serializer.errors}")
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    if serializer.is_valid():
        try:
            currency = serializer.validated_data['currency']
            amount = serializer.validated_data['amount']
            to_address = serializer.validated_data['to_address']
            memo = serializer.validated_data.get('memo', '')
            
            # Récupérer le wallet de l'utilisateur
            wallet = request.user.wallets.get(currency=currency, is_active=True)
            
            print(f"[SEND_CRYPTO] Wallet address: {wallet.address}")
            print(f"[SEND_CRYPTO] DB balance: {wallet.balance} {currency}")
            
            # Variable pour stocker l'ancien solde
            old_balance = wallet.balance
            
            # Vérifier le solde DISPONIBLE (en tenant compte des pending)
            available_balance = wallet.get_available_balance()
            if available_balance < amount:
                return Response({
                    'error': f'Amafaranga ntahagije. Disponible: {available_balance} {currency}, Usaba: {amount} {currency}',
                    'balance': str(available_balance),
                    'required': str(amount)
                }, status=status.HTTP_400_BAD_REQUEST)
            
            if currency == 'BTC':
                # Vraie transaction Bitcoin testnet
                try:
                    print(f"[BTC] Starting BTC transaction...")
                    
                    # Utiliser BlockchainService pour obtenir les UTXOs rapidement
                    from core.services.blockchain_sync_service import BlockchainSyncService
                    from core.services.btc_transaction_service import BTCTransactionService
                    
                    # Vérifier rapidement le solde réel
                    real_balance = BlockchainSyncService.get_real_btc_balance(wallet.address)
                    print(f"[BTC] Real balance: {real_balance} BTC, Requested: {amount} BTC")
                    
                    # Estimer les frais
                    fee = BTCTransactionService.estimate_fee(
                        wallet.address, 
                        to_address, 
                        int(float(amount) * 1e8)
                    )
                    
                    # Vérifier si le solde est suffisant (montant + frais)
                    total_needed = float(amount) + float(fee)
                    
                    if real_balance < total_needed:
                        # Message d'erreur
                        if real_balance == 0:
                            error_msg = (
                                f'Wallet yawe nta BTC ifite kuri blockchain. '
                                f'Ugomba kubanza kwakira BTC testnet. '
                                f'Faucet: https://testnet-faucet.mempool.co/ '
                                f'Aderesi: {wallet.address}'
                            )
                        else:
                            error_msg = (
                                f'Amafaranga ntahagije kuri blockchain. '
                                f'Disponible: {real_balance} BTC, Usaba: {amount} BTC + {fee} BTC (frais) = {total_needed} BTC'
                            )
                        
                        return Response({
                            'error': error_msg,
                            'balance': str(real_balance),
                            'required': str(total_needed),
                            'amount': str(amount),
                            'fee': str(fee),
                            'address': wallet.address
                        }, status=status.HTTP_400_BAD_REQUEST)
                    
                    # Récupérer la clé privée
                    private_key_hex = wallet.private_key_encrypted.replace('encrypted_', '')
                    
                    # ✅ Envoyer la vraie transaction à la blockchain
                    success, txid, error_msg = BTCTransactionService.send_btc_transaction(
                        from_address=wallet.address,
                        to_address=to_address,
                        amount_btc=amount,
                        private_key_hex=private_key_hex
                    )
                    
                    if not success:
                        print(f"[BTC] Transaction failed: {error_msg}")
                        return Response({
                            'error': f'Ikosa mu kohereza transaction: {error_msg}'
                        }, status=status.HTTP_400_BAD_REQUEST)
                    
                    print(f"[BTC] Transaction sent successfully: {txid}")
                    
                    # Créer l'enregistrement de transaction
                    transaction = Transaction.objects.create(
                        user=request.user,
                        from_wallet=wallet,
                        to_address=to_address,
                        amount=amount,
                        currency=currency,
                        transaction_type='SEND',
                        status='PENDING',
                        memo=memo,
                        txid=txid,
                        fee=fee
                    )
                    
                    # ✅ NE PAS déduire le solde maintenant - la sync blockchain le fera
                    # Le solde disponible sera calculé dynamiquement (balance - pending)
                    print(f"[BTC] Transaction created in DB: {txid}")
                    print(f"[BTC] Balance blockchain: {wallet.balance}, Available: {wallet.get_available_balance()}")
                    
                    # Vérifier si le destinataire est un utilisateur interne
                    try:
                        receiver_wallet = Wallet.objects.get(address=to_address, currency=currency)
                        Transaction.objects.create(
                            user=receiver_wallet.user,
                            to_wallet=receiver_wallet,
                            from_address=wallet.address,
                            amount=amount,
                            currency=currency,
                            transaction_type='RECEIVE',
                            status='PENDING',
                            txid=txid,
                            memo=memo
                        )
                    except Wallet.DoesNotExist:
                        pass  # Destinataire externe
                    
                    # Rafraîchir le wallet pour obtenir les nouvelles valeurs
                    wallet.refresh_from_db()
                    
                    return Response({
                        'message': 'Transaction yoherejwe kuri blockchain neza',
                        'transaction_id': str(transaction.id),
                        'txid': txid,
                        'status': 'PENDING',
                        'fee': str(fee),
                        'new_balance': str(wallet.balance),
                        'available_balance': str(wallet.get_available_balance()),
                        'pending_amount': str(amount + fee),
                        'explorer_url': f'https://blockstream.info/testnet/tx/{txid}'
                    })
                        
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    print(f"[BTC] Error: {str(e)}")
                    
                    return Response({
                        'error': f'Ikosa mu kohereza Bitcoin: {str(e)}'
                    }, status=status.HTTP_400_BAD_REQUEST)
            
            elif currency == 'ETH':
                # Vraie transaction Ethereum
                try:
                    from web3 import Web3
                    from eth_account import Account
                    
                    # Connexion au testnet Sepolia
                    w3 = Web3(Web3.HTTPProvider('https://sepolia.infura.io/v3/YOUR_INFURA_KEY'))
                    
                    if not w3.is_connected():
                        return Response({
                            'error': 'Impossible de se connecter au réseau Ethereum'
                        }, status=status.HTTP_400_BAD_REQUEST)
                    
                    # Récupérer la clé privée
                    private_key = wallet.private_key_encrypted.replace('encrypted_', '')
                    account = Account.from_key(private_key)
                    
                    # Vérifier le solde réel sur blockchain
                    balance_wei = w3.eth.get_balance(account.address)
                    balance_eth = w3.from_wei(balance_wei, 'ether')
                    
                    if balance_eth < float(amount):
                        return Response({
                            'error': f'Solde insuffisant sur blockchain. Disponible: {balance_eth} ETH'
                        }, status=status.HTTP_400_BAD_REQUEST)
                    
                    # Préparer la transaction
                    nonce = w3.eth.get_transaction_count(account.address)
                    gas_price = w3.eth.gas_price
                    
                    transaction_data = {
                        'to': to_address,
                        'value': w3.to_wei(float(amount), 'ether'),
                        'gas': 21000,
                        'gasPrice': gas_price,
                        'nonce': nonce,
                    }
                    
                    # ⚠️ IMPORTANT: Signer et envoyer sur blockchain AVANT de toucher la DB
                    signed_txn = w3.eth.account.sign_transaction(transaction_data, private_key)
                    tx_hash = w3.eth.send_raw_transaction(signed_txn.rawTransaction)
                    txid = tx_hash.hex()
                    
                    # ✅ Transaction blockchain réussie, maintenant mettre à jour la DB
                    fee_eth = w3.from_wei(gas_price * 21000, 'ether')
                    
                    transaction = Transaction.objects.create(
                        user=request.user,
                        from_wallet=wallet,
                        to_address=to_address,
                        amount=amount,
                        currency=currency,
                        transaction_type='SEND',
                        status='PENDING',
                        memo=memo,
                        txid=txid,
                        fee=Decimal(str(fee_eth))
                    )
                    
                    # ✅ NE PAS déduire le solde - la sync le fera
                    print(f"[ETH] Balance blockchain: {wallet.balance}, Available: {wallet.get_available_balance()}")
                    
                    # Rafraîchir le wallet
                    wallet.refresh_from_db()
                    
                    return Response({
                        'message': 'Transaction ETH yoherejwe kuri blockchain',
                        'transaction_id': str(transaction.id),
                        'txid': txid,
                        'status': 'PENDING',
                        'fee': str(fee_eth),
                        'new_balance': str(wallet.balance),
                        'available_balance': str(wallet.get_available_balance()),
                        'pending_amount': str(Decimal(str(amount)) + Decimal(str(fee_eth))),
                        'explorer_url': f'https://sepolia.etherscan.io/tx/{txid}'
                    })
                    
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    return Response({
                        'error': f'Ikosa mu kohereza Ethereum: {str(e)}'
                    }, status=status.HTTP_400_BAD_REQUEST)
            
            else:
                # Pour FBU et autres (transactions internes)
                # Ces transactions sont instantanées et confirmées
                transaction = Transaction.objects.create(
                    user=request.user,
                    from_wallet=wallet,
                    to_address=to_address,
                    amount=amount,
                    currency=currency,
                    transaction_type='SEND',
                    status='CONFIRMED',
                    memo=memo,
                    fee=Decimal('0')
                )
                
                # Déduire du solde
                new_balance = wallet.balance - amount
                wallet.balance = new_balance
                wallet.save()
                
                print(f"[{currency}] Balance updated: {old_balance} → {new_balance}")
                
                # Ajouter au destinataire si interne
                try:
                    receiver_wallet = Wallet.objects.get(address=to_address, currency=currency)
                    receiver_old_balance = receiver_wallet.balance
                    receiver_new_balance = receiver_wallet.balance + amount
                    
                    Transaction.objects.create(
                        user=receiver_wallet.user,
                        to_wallet=receiver_wallet,
                        from_address=wallet.address,
                        amount=amount,
                        currency=currency,
                        transaction_type='RECEIVE',
                        status='CONFIRMED',
                        memo=memo
                    )
                    
                    receiver_wallet.balance = receiver_new_balance
                    receiver_wallet.save()
                    
                    print(f"[{currency}] Receiver balance updated: {receiver_old_balance} → {receiver_new_balance}")
                except Wallet.DoesNotExist:
                    pass
            
                return Response({
                    'message': f'Transaction {currency} yoherejwe neza',
                    'transaction_id': str(transaction.id),
                    'status': 'CONFIRMED'
                })
                
        except Wallet.DoesNotExist:
            return Response({
                'error': f'Ntufise wallet ya {currency}'
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            import traceback
            traceback.print_exc()
            return Response({
                'error': f'Ikosa: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def exchange_rates(request):
    """Récupérer les taux de change en temps réel depuis YADIO"""
    try:
        # Obtenir les taux USD depuis YADIO
        usd_rates = YadioService.get_latest_rates("USD")
        
        if not usd_rates:
            # Fallback vers les taux statiques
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
                            'rate': str(rate),
                            'timestamp': None
                        })
            return Response(rates_data)
        
        rates_data = []
        timestamp = usd_rates.get('timestamp')
        
        # BCT (Bitcoin) vers autres devises
        btc_usd_rate = usd_rates.get('BTC', 0)
        if btc_usd_rate > 0:
            rates_data.extend([
                {
                    'from_currency': 'BCT',
                    'to_currency': 'USD',
                    'rate': str(btc_usd_rate),
                    'timestamp': timestamp
                },
                {
                    'from_currency': 'USD',
                    'to_currency': 'BCT',
                    'rate': str(1 / btc_usd_rate),
                    'timestamp': timestamp
                }
            ])
        
        # FBU (Franc Burundais) - utiliser les données YADIO si disponibles
        fbu_data = YadioService.get_specific_rate('BIF', 'USD')
        if fbu_data:
            fbu_usd_rate = fbu_data.get('rate', 0.00035)
            rates_data.extend([
                {
                    'from_currency': 'FBU',
                    'to_currency': 'USD',
                    'rate': str(fbu_usd_rate),
                    'timestamp': fbu_data.get('timestamp', timestamp)
                },
                {
                    'from_currency': 'USD',
                    'to_currency': 'FBU',
                    'rate': str(1 / fbu_usd_rate),
                    'timestamp': fbu_data.get('timestamp', timestamp)
                }
            ])
            
            # BCT vers FBU
            if btc_usd_rate > 0:
                bcr_fbu_rate = btc_usd_rate / fbu_usd_rate
                rates_data.extend([
                    {
                        'from_currency': 'BCT',
                        'to_currency': 'FBU',
                        'rate': str(bcr_fbu_rate),
                        'timestamp': timestamp
                    },
                    {
                        'from_currency': 'FBU',
                        'to_currency': 'BCT',
                        'rate': str(1 / bcr_fbu_rate),
                        'timestamp': timestamp
                    }
                ])
        
        # USDT vers autres devises (USDT ≈ USD)
        rates_data.extend([
            {
                'from_currency': 'USDT',
                'to_currency': 'USD',
                'rate': '1.0',
                'timestamp': timestamp
            },
            {
                'from_currency': 'USD',
                'to_currency': 'USDT',
                'rate': '1.0',
                'timestamp': timestamp
            }
        ])
        
        if btc_usd_rate > 0:
            rates_data.extend([
                {
                    'from_currency': 'BCT',
                    'to_currency': 'USDT',
                    'rate': str(btc_usd_rate),
                    'timestamp': timestamp
                },
                {
                    'from_currency': 'USDT',
                    'to_currency': 'BCT',
                    'rate': str(1 / btc_usd_rate),
                    'timestamp': timestamp
                }
            ])
        
        return Response(rates_data)
        
    except Exception as e:
        return Response({
            'error': f'Erreur lors de la récupération des taux: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def refresh_balance(request, wallet_id):
    """Actualiser le solde d'un wallet"""
    try:
        wallet = Wallet.objects.get(id=wallet_id, user=request.user)
        
        if wallet.currency in ['BTC', 'ETH']:
            from core.services.blockchain_sync_service import BlockchainSyncService
            BlockchainSyncService.sync_wallet_balance(wallet)
            
        return Response({
            'message': 'Solde yaravuguruwe',
            'balance': str(wallet.balance),
            'currency': wallet.currency
        })
            
    except Wallet.DoesNotExist:
        return Response({
            'error': 'Wallet ntiboneka'
        }, status=status.HTTP_404_NOT_FOUND)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def refresh_all_balances(request):
    """Actualiser tous les soldes depuis la blockchain"""
    from core.services.blockchain_sync_service import BlockchainSyncService
    
    user_wallets = request.user.wallets.filter(is_active=True)
    synced_count = 0
    errors = []
    
    for wallet in user_wallets.filter(currency__in=['BTC', 'ETH']):
        try:
            print(f"[REFRESH] Syncing {wallet.currency} wallet {wallet.address}")
            old_balance = wallet.balance
            success = BlockchainSyncService.sync_wallet_balance(wallet)
            wallet.refresh_from_db()
            
            if success:
                synced_count += 1
                print(f"[REFRESH] {wallet.currency}: {old_balance} → {wallet.balance}")
            else:
                errors.append(f"{wallet.currency}: sync failed")
        except Exception as e:
            error_msg = f"{wallet.currency}: {str(e)}"
            errors.append(error_msg)
            print(f"[REFRESH] Error sync wallet {wallet.id}: {e}")
    
    # Rafraîchir les données
    user_wallets = request.user.wallets.filter(is_active=True)
    
    response_data = {
        'message': f'{synced_count} wallets synchronisés',
        'synced_count': synced_count,
        'total_wallets': user_wallets.count(),
        'wallets': WalletSerializer(user_wallets, many=True).data
    }
    
    if errors:
        response_data['errors'] = errors
    
    return Response(response_data)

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

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def transaction_history(request):
    """Obtenir l'historique des transactions de l'utilisateur"""
    from transactions.models import Transaction
    from transactions.serializers import TransactionSerializer
    
    transactions = Transaction.objects.filter(
        user=request.user
    ).order_by('-created_at')
    
    # Filtres optionnels
    currency = request.GET.get('currency')
    if currency:
        transactions = transactions.filter(currency=currency)
    
    transaction_type = request.GET.get('type')
    if transaction_type:
        transactions = transactions.filter(transaction_type=transaction_type)
    
    status_filter = request.GET.get('status')
    if status_filter:
        transactions = transactions.filter(status=status_filter)
    
    # Pagination
    from django.core.paginator import Paginator
    paginator = Paginator(transactions, 20)
    page = request.GET.get('page', 1)
    transactions_page = paginator.get_page(page)
    
    return Response({
        'transactions': TransactionSerializer(transactions_page, many=True).data,
        'total_count': paginator.count,
        'page': int(page),
        'total_pages': paginator.num_pages,
        'has_next': transactions_page.has_next(),
        'has_previous': transactions_page.has_previous()
    })

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def transaction_detail(request, transaction_id):
    """Détails d'une transaction spécifique"""
    from transactions.models import Transaction
    from transactions.serializers import TransactionSerializer
    
    try:
        transaction = Transaction.objects.get(id=transaction_id, user=request.user)
        return Response({
            'transaction': TransactionSerializer(transaction).data
        })
    except Transaction.DoesNotExist:
        return Response({
            'error': 'Transaction ntiboneka'
        }, status=status.HTTP_404_NOT_FOUND)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def recent_transactions(request):
    """Obtenir les transactions récentes (5 dernières)"""
    from transactions.models import Transaction
    from transactions.serializers import TransactionSerializer
    
    recent = Transaction.objects.filter(
        user=request.user
    ).order_by('-created_at')[:5]
    
    return Response({
        'transactions': TransactionSerializer(recent, many=True).data
    })

# Endpoints de synchronisation blockchain unifiés


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def get_real_balance(request, address):
    """Obtenir le solde réel d'une adresse"""
    try:
        currency = request.GET.get('currency', 'BTC')
        
        if currency == 'BTC':
            balance = BlockchainSyncService.get_real_btc_balance(address)
        elif currency == 'ETH':
            balance = BlockchainSyncService.get_real_eth_balance(address)
        else:
            return Response({
                'success': False,
                'error': f'Currency {currency} not supported'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        return Response({
            'success': True,
            'address': address,
            'currency': currency,
            'balance': str(balance)
        })
        
    except Exception as e:
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def sync_blockchain_balances_endpoint(request):
    """Endpoint unifié pour synchroniser tous les wallets blockchain"""
    try:
        user_wallets = Wallet.objects.filter(user=request.user, is_active=True)
        synced_wallets = []
        
        for wallet in user_wallets:
            if wallet.currency in ['BTC', 'ETH']:
                success = BlockchainSyncService.sync_wallet_balance(wallet)
                synced_wallets.append({
                    'wallet_id': str(wallet.id),
                    'currency': wallet.currency,
                    'address': wallet.address,
                    'balance': str(wallet.balance),
                    'synced': success
                })
        
        # Notifier via WebSocket
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync
        
        channel_layer = get_channel_layer()
        if channel_layer:
            async_to_sync(channel_layer.group_send)(
                f'wallet_{request.user.id}',
                {
                    'type': 'balance_update',
                    'message': f'{len(synced_wallets)} wallets synchronisés'
                }
            )
        
        return Response({
            'success': True,
            'message': f'{len(synced_wallets)} wallets synchronisés',
            'wallets': synced_wallets
        })
        
    except Exception as e:
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)