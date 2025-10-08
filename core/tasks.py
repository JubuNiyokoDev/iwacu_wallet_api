from celery import shared_task
from core.services.blockchain_sync_service import BlockchainSyncService
from wallet.models import Wallet
import logging

logger = logging.getLogger(__name__)

@shared_task
def sync_all_blockchain_balances():
    """Tâche Celery pour synchroniser tous les wallets avec la blockchain"""
    try:
        logger.info("Début synchronisation blockchain...")
        BlockchainSyncService.sync_all_wallets()
        logger.info("Synchronisation blockchain terminée")
        return "Synchronisation réussie"
    except Exception as e:
        logger.error(f"Erreur synchronisation blockchain: {e}")
        return f"Erreur: {e}"

@shared_task
def sync_user_wallets(user_id):
    """Synchroniser les wallets d'un utilisateur spécifique"""
    try:
        wallets = Wallet.objects.filter(user_id=user_id, is_active=True)
        synced_count = 0
        
        for wallet in wallets:
            if wallet.currency in ['BTC', 'ETH']:
                success = BlockchainSyncService.sync_wallet_balance(wallet)
                if success:
                    synced_count += 1
        
        logger.info(f"Synchronisé {synced_count} wallets pour utilisateur {user_id}")
        return f"Synchronisé {synced_count} wallets"
        
    except Exception as e:
        logger.error(f"Erreur sync user {user_id}: {e}")
        return f"Erreur: {e}"

@shared_task
def check_pending_transactions():
    """Vérifier le statut des transactions en attente sur la blockchain"""
    try:
        from transactions.models import Transaction
        import requests
        
        pending_txs = Transaction.objects.filter(status='PENDING')
        updated_count = 0
        
        for tx in pending_txs:
            if not tx.txid:
                continue
                
            try:
                if tx.currency == 'BTC':
                    # Vérifier sur BlockCypher testnet
                    url = f"https://api.blockcypher.com/v1/btc/test3/txs/{tx.txid}"
                    response = requests.get(url, timeout=10)
                    
                    if response.status_code == 200:
                        data = response.json()
                        confirmations = data.get('confirmations', 0)
                        
                        if confirmations >= 1:
                            tx.status = 'CONFIRMED'
                            tx.confirmations = confirmations
                            tx.block_height = data.get('block_height')
                            tx.save()
                            
                            # Notifier l'utilisateur
                            BlockchainSyncService.notify_transaction_update(
                                tx.user.id,
                                tx.id,
                                'CONFIRMED',
                                f'Transaction BTC confirmée: {tx.amount} BTC'
                            )
                            
                            # Si c'est une réception, mettre à jour le solde du destinataire
                            if tx.transaction_type == 'RECEIVE' and tx.to_wallet:
                                old_balance = tx.to_wallet.balance
                                tx.to_wallet.balance += tx.amount
                                tx.to_wallet.save()
                                
                                BlockchainSyncService._notify_balance_update(
                                    tx.user.id,
                                    tx.to_wallet.id,
                                    tx.currency,
                                    tx.to_wallet.balance,
                                    old_balance
                                )
                            
                            updated_count += 1
                            logger.info(f"Transaction BTC {tx.txid} confirmée")
                
                elif tx.currency == 'ETH':
                    # Vérifier sur Etherscan Sepolia
                    url = f"https://api-sepolia.etherscan.io/api"
                    params = {
                        'module': 'transaction',
                        'action': 'gettxreceiptstatus',
                        'txhash': tx.txid
                    }
                    response = requests.get(url, params=params, timeout=10)
                    
                    if response.status_code == 200:
                        data = response.json()
                        if data.get('status') == '1' and data.get('result', {}).get('status') == '1':
                            tx.status = 'CONFIRMED'
                            tx.confirmations = 1
                            tx.save()
                            
                            # Notifier l'utilisateur
                            BlockchainSyncService.notify_transaction_update(
                                tx.user.id,
                                tx.id,
                                'CONFIRMED',
                                f'Transaction ETH confirmée: {tx.amount} ETH'
                            )
                            
                            # Si c'est une réception, mettre à jour le solde du destinataire
                            if tx.transaction_type == 'RECEIVE' and tx.to_wallet:
                                old_balance = tx.to_wallet.balance
                                tx.to_wallet.balance += tx.amount
                                tx.to_wallet.save()
                                
                                BlockchainSyncService._notify_balance_update(
                                    tx.user.id,
                                    tx.to_wallet.id,
                                    tx.currency,
                                    tx.to_wallet.balance,
                                    old_balance
                                )
                            
                            updated_count += 1
                            logger.info(f"Transaction ETH {tx.txid} confirmée")
                            
            except Exception as e:
                logger.error(f"Erreur vérification transaction {tx.id}: {e}")
                continue
        
        logger.info(f"Vérifié {len(pending_txs)} transactions, {updated_count} confirmées")
        return f"Vérifié {len(pending_txs)} transactions, {updated_count} confirmées"
        
    except Exception as e:
        logger.error(f"Erreur vérification transactions: {e}")
        return f"Erreur: {e}"