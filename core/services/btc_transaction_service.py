"""
Service pour créer et envoyer de vraies transactions Bitcoin testnet.
Ce service gère l'envoi réel des transactions à la blockchain.
Pour la préparation et l'estimation, voir BlockchainService.
"""
import requests
import logging
from decimal import Decimal
from typing import Dict, Optional, Tuple

logger = logging.getLogger(__name__)

class BTCTransactionService:
    """
    Service pour envoyer des transactions Bitcoin testnet réelles.
    
    Responsabilités:
    - Créer le squelette de transaction via BlockCypher
    - Signer les transactions avec les clés privées
    - Broadcaster les transactions signées à la blockchain
    - Estimer les frais de transaction
    
    Note: Pour la préparation des transactions et la gestion des UTXOs,
    voir BlockchainService.prepare_transaction()
    """
    
    BLOCKCYPHER_API = "https://api.blockcypher.com/v1/btc/test3"
    
    @classmethod
    def send_btc_transaction(cls, from_address: str, to_address: str, amount_btc: Decimal, private_key_hex: str) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Envoyer une vraie transaction Bitcoin testnet
        
        Args:
            from_address: Adresse source
            to_address: Adresse destination
            amount_btc: Montant en BTC
            private_key_hex: Clé privée (sans le préfixe 'encrypted_')
            
        Returns:
            (success, txid, error_message)
        """
        try:
            # Convertir BTC en satoshis
            amount_satoshi = int(float(amount_btc) * 1e8)
            
            logger.info(f"[BTC_TX] Sending {amount_btc} BTC ({amount_satoshi} satoshi) from {from_address} to {to_address}")
            
            # Étape 1: Créer le squelette de transaction
            tx_skeleton = cls._create_transaction_skeleton(from_address, to_address, amount_satoshi)
            if not tx_skeleton:
                return False, None, "Impossible de créer le squelette de transaction"
            
            logger.info(f"[BTC_TX] Transaction skeleton created")
            
            # Étape 2: Signer la transaction
            signed_tx = cls._sign_transaction(tx_skeleton, private_key_hex)
            if not signed_tx:
                return False, None, "Impossible de signer la transaction"
            
            logger.info(f"[BTC_TX] Transaction signed")
            
            # Étape 3: Envoyer la transaction signée
            txid = cls._broadcast_transaction(signed_tx)
            if not txid:
                return False, None, "Impossible d'envoyer la transaction"
            
            logger.info(f"[BTC_TX] Transaction broadcasted: {txid}")
            
            return True, txid, None
            
        except Exception as e:
            error_msg = f"Erreur lors de l'envoi de la transaction: {str(e)}"
            logger.error(f"[BTC_TX] {error_msg}")
            return False, None, error_msg
    
    @classmethod
    def _create_transaction_skeleton(cls, from_address: str, to_address: str, amount_satoshi: int) -> Optional[Dict]:
        """Créer le squelette de transaction via BlockCypher"""
        try:
            url = f"{cls.BLOCKCYPHER_API}/txs/new"
            
            tx_data = {
                "inputs": [{"addresses": [from_address]}],
                "outputs": [{"addresses": [to_address], "value": amount_satoshi}]
            }
            
            response = requests.post(url, json=tx_data, timeout=30)
            
            if response.status_code != 201:
                logger.error(f"[BTC_TX] Error creating skeleton: {response.text}")
                return None
            
            return response.json()
            
        except Exception as e:
            logger.error(f"[BTC_TX] Exception creating skeleton: {e}")
            return None
    
    @classmethod
    def _sign_transaction(cls, tx_skeleton: Dict, private_key_hex: str) -> Optional[Dict]:
        """Signer la transaction avec la clé privée"""
        try:
            from bitcoinlib.keys import Key
            from bitcoinlib.transactions import Transaction
            
            # Nettoyer la clé privée (enlever le préfixe 'encrypted_' si présent)
            if private_key_hex.startswith('encrypted_'):
                private_key_hex = private_key_hex.replace('encrypted_', '')
            
            # Créer l'objet Key
            key = Key(private_key_hex, network='testnet')
            
            # Signer chaque input
            tosign = tx_skeleton.get('tosign', [])
            signatures = []
            pubkeys = []
            
            for hash_to_sign in tosign:
                # Signer le hash
                signature = key.sign(bytes.fromhex(hash_to_sign))
                signatures.append(signature.hex())
                pubkeys.append(key.public_hex)
            
            # Construire la transaction signée
            signed_tx = {
                'tx': tx_skeleton['tx'],
                'tosign': tosign,
                'signatures': signatures,
                'pubkeys': pubkeys
            }
            
            return signed_tx
            
        except ImportError:
            logger.error("[BTC_TX] bitcoinlib not installed")
            return None
        except Exception as e:
            logger.error(f"[BTC_TX] Error signing transaction: {e}")
            return None
    
    @classmethod
    def _broadcast_transaction(cls, signed_tx: Dict) -> Optional[str]:
        """Envoyer la transaction signée à la blockchain"""
        try:
            url = f"{cls.BLOCKCYPHER_API}/txs/send"
            
            response = requests.post(url, json=signed_tx, timeout=30)
            
            if response.status_code != 201:
                logger.error(f"[BTC_TX] Error broadcasting: {response.text}")
                return None
            
            result = response.json()
            txid = result.get('tx', {}).get('hash')
            
            return txid
            
        except Exception as e:
            logger.error(f"[BTC_TX] Exception broadcasting: {e}")
            return None
    
    @classmethod
    def estimate_fee(cls, from_address: str, to_address: str, amount_satoshi: int) -> Decimal:
        """Estimer les frais de transaction"""
        try:
            # Créer un squelette pour estimer les frais
            tx_skeleton = cls._create_transaction_skeleton(from_address, to_address, amount_satoshi)
            
            if tx_skeleton and 'tx' in tx_skeleton:
                fee_satoshi = tx_skeleton['tx'].get('fees', 10000)  # Défaut: 0.0001 BTC
                return Decimal(fee_satoshi) / Decimal('100000000')
            
            # Frais par défaut
            return Decimal('0.00001')
            
        except Exception as e:
            logger.error(f"[BTC_TX] Error estimating fee: {e}")
            return Decimal('0.00001')