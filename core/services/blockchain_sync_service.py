import requests
import logging
from decimal import Decimal
from wallet.models import Wallet
from django.core.cache import cache
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

logger = logging.getLogger(__name__)

class BlockchainSyncService:
    """Service unifié pour blockchain: sync + notifications temps réel"""
    
    @classmethod
    def get_real_btc_balance(cls, address: str) -> Decimal:
        """Obtenir le vrai solde BTC depuis BlockCypher API testnet"""
        try:
            # Utiliser BlockCypher API pour Bitcoin testnet
            url = f"https://api.blockcypher.com/v1/btc/test3/addrs/{address}/balance"
            
            response = requests.get(url, timeout=15)
            if response.status_code == 200:
                data = response.json()
                balance_satoshi = data.get('balance', 0)
                # Convertir satoshi en BTC
                balance_btc = Decimal(balance_satoshi) / Decimal('100000000')
                return balance_btc
        except Exception as e:
            logger.error(f"Erreur récupération solde BTC {address}: {e}")
        
        # Fallback: essayer avec blockstream
        try:
            url = f"https://blockstream.info/testnet/api/address/{address}"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                funded_txo_sum = data.get('chain_stats', {}).get('funded_txo_sum', 0)
                spent_txo_sum = data.get('chain_stats', {}).get('spent_txo_sum', 0)
                balance_satoshi = funded_txo_sum - spent_txo_sum
                return Decimal(balance_satoshi) / Decimal('100000000')
        except Exception as e:
            logger.error(f"Erreur fallback BTC {address}: {e}")
        
        return Decimal('0')
    
    @classmethod
    def get_real_eth_balance(cls, address: str) -> Decimal:
        """Obtenir le vrai solde ETH depuis Sepolia testnet"""
        try:
            # Utiliser API publique Sepolia sans clé
            url = f"https://api-sepolia.etherscan.io/api?module=account&action=balance&address={address}&tag=latest"
            
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                result = response.json()
                if result.get('status') == '1':
                    balance_wei = int(result.get('result', '0'))
                    balance_eth = Decimal(balance_wei) / Decimal('1000000000000000000')
                    return balance_eth
        except Exception as e:
            logger.error(f"Erreur récupération solde ETH {address}: {e}")
        
        return Decimal('0')
    
    @classmethod
    def get_btc_utxos(cls, address: str) -> list:
        """Obtenir les UTXOs BTC depuis BlockCypher"""
        try:
            url = f"https://api.blockcypher.com/v1/btc/test3/addrs/{address}?unspentOnly=true"
            response = requests.get(url, timeout=15)
            if response.status_code == 200:
                data = response.json()
                return data.get('txrefs', [])
        except Exception as e:
            logger.error(f"Erreur récupération UTXOs {address}: {e}")
        return []
    
    @classmethod
    def sync_wallet_balance(cls, wallet: Wallet) -> bool:
        """Synchroniser le solde d'un wallet depuis la blockchain"""
        try:
            old_balance = wallet.balance
            
            if wallet.currency == 'BTC':
                real_balance = cls.get_real_btc_balance(wallet.address)
                # Synchroniser aussi les UTXOs
                cls.sync_btc_utxos(wallet)
            elif wallet.currency == 'ETH':
                real_balance = cls.get_real_eth_balance(wallet.address)
            else:
                return True
            
            # Mettre à jour si différent
            if wallet.balance != real_balance:
                wallet.balance = real_balance
                wallet.save()
                print(f"[SYNC] {wallet.currency} {wallet.address[:20]}... : {old_balance} -> {real_balance}")
                
                # Notifier via WebSocket directement
                cls._notify_balance_update(
                    wallet.user.id,
                    wallet.id, 
                    wallet.currency,
                    real_balance,
                    old_balance
                )
            
            return True
        except Exception as e:
            logger.error(f"Erreur sync wallet {wallet.id}: {e}")
            return False
    
    @classmethod
    def sync_btc_utxos(cls, wallet: Wallet):
        """Synchroniser les UTXOs BTC"""
        try:
            from wallet.models import UTXO
            utxos = cls.get_btc_utxos(wallet.address)
            
            # Marquer tous les UTXOs existants comme potentiellement dépensés
            wallet.utxos.all().update(is_spent=True)
            
            # Ajouter/mettre à jour les UTXOs actuels
            for utxo_data in utxos:
                txid = utxo_data.get('tx_hash')
                vout = utxo_data.get('tx_output_n')
                value_satoshi = utxo_data.get('value', 0)
                value_btc = Decimal(value_satoshi) / Decimal('100000000')
                
                UTXO.objects.update_or_create(
                    wallet=wallet,
                    txid=txid,
                    vout=vout,
                    defaults={
                        'amount': value_btc,
                        'is_spent': False
                    }
                )
        except Exception as e:
            logger.error(f"Erreur sync UTXOs {wallet.id}: {e}")
    
    @classmethod
    def sync_all_wallets(cls):
        """Synchroniser tous les wallets BTC et ETH"""
        btc_wallets = Wallet.objects.filter(currency='BTC', is_active=True)
        eth_wallets = Wallet.objects.filter(currency='ETH', is_active=True)
        
        for wallet in btc_wallets:
            cls.sync_wallet_balance(wallet)
        

    
    @classmethod
    def _notify_balance_update(cls, user_id, wallet_id, currency, new_balance, old_balance):
        """Notifier mise à jour de solde via WebSocket"""
        try:
            channel_layer = get_channel_layer()
            if channel_layer:
                async_to_sync(channel_layer.group_send)(
                    f'wallet_{user_id}',
                    {
                        'type': 'balance_update',
                        'wallet_id': str(wallet_id),
                        'currency': currency,
                        'new_balance': str(new_balance),
                        'old_balance': str(old_balance)
                    }
                )
        except Exception as e:
            logger.error(f"Erreur notification WebSocket: {e}")
    
    @classmethod
    def notify_transaction_update(cls, user_id, transaction_id, status, message=""):
        """Notifier mise à jour de transaction"""
        try:
            channel_layer = get_channel_layer()
            if channel_layer:
                async_to_sync(channel_layer.group_send)(
                    f'wallet_{user_id}',
                    {
                        'type': 'transaction_update',
                        'transaction_id': str(transaction_id),
                        'status': status,
                        'message': message
                    }
                )
        except Exception as e:
            logger.error(f"Erreur notification transaction: {e}")