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

# Cette tâche n'est plus nécessaire car les transactions sont envoyées immédiatement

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
                    # Vérifier sur Blockstream (pas de limite API)
                    url = f"https://blockstream.info/testnet/api/tx/{tx.txid}"
                    response = requests.get(url, timeout=10)
                    
                    if response.status_code == 200:
                        data = response.json()
                        
                        # Vérifier si la transaction est confirmée
                        if data.get('status', {}).get('confirmed'):
                            confirmations = data.get('status', {}).get('block_height', 0)
                            
                            tx.status = 'CONFIRMED'
                            tx.confirmations = confirmations
                            tx.block_height = data.get('status', {}).get('block_height')
                            tx.save()
                            
                            logger.info(f"✅ Transaction BTC {tx.txid} confirmée")
                            
                            # Synchroniser le solde depuis la blockchain
                            if tx.from_wallet:
                                BlockchainSyncService.sync_wallet_balance(tx.from_wallet)
                                logger.info(f"💰 Solde expéditeur synchronisé: {tx.from_wallet.balance}")
                            
                            if tx.to_wallet:
                                BlockchainSyncService.sync_wallet_balance(tx.to_wallet)
                                logger.info(f"💰 Solde destinataire synchronisé: {tx.to_wallet.balance}")
                            
                            updated_count += 1
                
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
                            
                            logger.info(f"✅ Transaction ETH {tx.txid} confirmée")
                            
                            # Synchroniser le solde depuis la blockchain pour les deux wallets
                            if tx.from_wallet:
                                BlockchainSyncService.sync_wallet_balance(tx.from_wallet)
                                logger.info(f"💰 Solde expéditeur synchronisé: {tx.from_wallet.balance}")
                            
                            if tx.to_wallet:
                                BlockchainSyncService.sync_wallet_balance(tx.to_wallet)
                                logger.info(f"💰 Solde destinataire synchronisé: {tx.to_wallet.balance}")
                            
                            updated_count += 1
                            
            except Exception as e:
                logger.error(f"❌ Erreur vérification transaction {tx.id}: {e}")
                continue
        
        result_msg = f"✅ Vérifié {len(pending_txs)} transactions, {updated_count} confirmées"
        logger.info(result_msg)
        return result_msg
        
    except Exception as e:
        error_msg = f"❌ Erreur vérification transactions: {e}"
        logger.error(error_msg)
        return error_msg