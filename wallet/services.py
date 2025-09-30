try:
    from bitcoinlib.wallets import Wallet as BitcoinWallet
    from bitcoinlib.keys import HDKey
    from bitcoinlib.transactions import Transaction as BitcoinTransaction

    BITCOINLIB_AVAILABLE = True
except ImportError:
    BITCOINLIB_AVAILABLE = False

try:
    from cryptography.fernet import Fernet

    CRYPTOGRAPHY_AVAILABLE = True
except ImportError:
    CRYPTOGRAPHY_AVAILABLE = False

from django.conf import settings
import requests
import json
import hashlib
import secrets
from decimal import Decimal
from .models import Wallet, UTXO
from django.db import models


class BlockchainService:
    """Service pour interagir avec la blockchain Bitcoin testnet"""

    def __init__(self):
        from django.conf import settings

        self.network = settings.BLOCKCHAIN_NETWORK
        if self.network == "mainnet":
            self.api_url = settings.BTC_MAINNET_URL
        else:
            self.api_url = settings.BTC_TESTNET_URL

    def create_wallet(self, user, currency="BCT"):
        """Créer un nouveau wallet Bitcoin"""
        try:
            if BITCOINLIB_AVAILABLE:
                # Créer un wallet Bitcoin avec bitcoinlib (comme votre exemple)
                wallet_name = f"wallet_{user.id}_{currency}_{secrets.token_hex(4)}"
                btc_wallet = BitcoinWallet.create(wallet_name, network=self.network)
                
                # Récupérer l'adresse et les clés
                address = btc_wallet.get_key().address
                private_key = btc_wallet.get_key().wif
                public_key = str(btc_wallet.get_key().public())
                
                # Chiffrer la clé privée si possible
                if CRYPTOGRAPHY_AVAILABLE:
                    cipher_suite = Fernet(self._get_encryption_key())
                    encrypted_private_key = cipher_suite.encrypt(private_key.encode()).decode()
                else:
                    encrypted_private_key = private_key
                
                # Créer le wallet en base
                wallet = Wallet.objects.create(
                    user=user,
                    currency=currency,
                    address=address,
                    private_key_encrypted=encrypted_private_key,
                    public_key=public_key,
                )
            else:
                # Version simplifiée pour les tests sans bitcoinlib
                import uuid

                # Générer une adresse Bitcoin testnet valide (format P2PKH)
                private_key_bytes = secrets.token_bytes(32)
                
                # Générer une adresse testnet P2PKH (commence par m ou n)
                import base64
                hash160 = hashlib.new('ripemd160', hashlib.sha256(private_key_bytes).digest()).digest()
                # Préfixe testnet P2PKH = 0x6f
                versioned_hash = b'\x6f' + hash160
                checksum = hashlib.sha256(hashlib.sha256(versioned_hash).digest()).digest()[:4]
                
                # Encodage Base58 manuel simplifié
                alphabet = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
                num = int.from_bytes(versioned_hash + checksum, 'big')
                encoded = ''
                while num > 0:
                    num, remainder = divmod(num, 58)
                    encoded = alphabet[remainder] + encoded
                
                # Ajouter les zéros de tête
                for byte in versioned_hash + checksum:
                    if byte == 0:
                        encoded = '1' + encoded
                    else:
                        break
                
                fake_address = encoded or 'mzBc4XEFSdzCDcTxAgf6EZXgsZWpztRhef'  # Fallback valide
                
                fake_private_key = private_key_bytes.hex()

                wallet = Wallet.objects.create(
                    user=user,
                    currency=currency,
                    address=fake_address,
                    private_key_encrypted=fake_private_key,
                    public_key=hashlib.sha256(private_key_bytes).hexdigest(),
                )

            return wallet
        except Exception as e:
            raise Exception(f"Erreur lors de la création du wallet: {str(e)}")

    def get_balance(self, address):
        """Récupérer le solde d'une adresse"""
        try:
            response = requests.get(f"{self.api_url}/address/{address}")
            if response.status_code == 200:
                data = response.json()
                # Convertir de satoshis en BTC
                balance = Decimal(
                    data.get("chain_stats", {}).get("funded_txo_sum", 0)
                ) / Decimal("100000000")
                return balance
            return Decimal("0")
        except Exception:
            return Decimal("0")

    def get_utxos(self, address):
        """Récupérer les UTXO d'une adresse"""
        try:
            response = requests.get(f"{self.api_url}/address/{address}/utxo")
            if response.status_code == 200:
                return response.json()
            return []
        except Exception:
            return []

    def update_wallet_utxos(self, wallet):
        """Mettre à jour les UTXO d'un wallet"""
        utxos = self.get_utxos(wallet.address)

        # Marquer tous les UTXO existants comme potentiellement dépensés
        wallet.utxos.update(is_spent=True)

        for utxo_data in utxos:
            utxo, created = UTXO.objects.update_or_create(
                wallet=wallet,
                txid=utxo_data["txid"],
                vout=utxo_data["vout"],
                defaults={
                    "amount": Decimal(utxo_data["value"]) / Decimal("100000000"),
                    "script_pubkey": utxo_data.get("scriptpubkey", ""),
                    "is_spent": False,
                    "block_height": utxo_data.get("status", {}).get("block_height"),
                },
            )

        # Calculer le nouveau solde
        total_balance = wallet.utxos.filter(is_spent=False).aggregate(
            total=models.Sum("amount")
        )["total"] or Decimal("0")

        wallet.balance = total_balance
        wallet.save()

    def create_transaction(self, from_wallet, to_address, amount, fee=None):
        """Créer une transaction Bitcoin"""
        try:
            # Récupérer les UTXO disponibles
            available_utxos = from_wallet.utxos.filter(is_spent=False)

            if not available_utxos.exists():
                raise Exception("Nta UTXO ihari")

            # Calculer le montant total disponible
            total_available = sum(utxo.amount for utxo in available_utxos)

            # Frais par défaut (0.0001 BTC)
            if fee is None:
                fee = Decimal("0.0001")

            total_needed = amount + fee

            if total_available < total_needed:
                raise Exception("Amafaranga ntahagije")

            # Sélectionner les UTXO à utiliser
            selected_utxos = []
            selected_amount = Decimal("0")

            for utxo in available_utxos:
                selected_utxos.append(utxo)
                selected_amount += utxo.amount
                if selected_amount >= total_needed:
                    break

            # Calculer le change
            change_amount = selected_amount - total_needed

            # Déchiffrer la clé privée
            cipher_suite = Fernet(self._get_encryption_key())
            private_key_wif = cipher_suite.decrypt(
                from_wallet.private_key_encrypted.encode()
            ).decode()

            # Créer la transaction avec bitcoinlib
            wallet_lib = BitcoinWallet.create(
                "temp_wallet", keys=private_key_wif, network=self.network
            )

            # Construire les inputs
            inputs = []
            for utxo in selected_utxos:
                inputs.append(
                    {
                        "prev_txid": utxo.txid,
                        "output_n": utxo.vout,
                        "value": int(utxo.amount * 100000000),  # Convertir en satoshis
                    }
                )

            # Construire les outputs
            outputs = [
                {
                    "address": to_address,
                    "value": int(amount * 100000000),  # Convertir en satoshis
                }
            ]

            # Ajouter le change si nécessaire
            if change_amount > Decimal("0.00001"):  # Minimum dust
                outputs.append(
                    {
                        "address": from_wallet.address,
                        "value": int(change_amount * 100000000),
                    }
                )

            # Créer et signer la transaction
            tx = wallet_lib.send(outputs, fee=int(fee * 100000000))

            return tx.txid if tx else None

        except Exception as e:
            raise Exception(f"Erreur lors de la création de la transaction: {str(e)}")

    def broadcast_transaction(self, raw_tx):
        """Diffuser une transaction sur le réseau"""
        try:
            response = requests.post(
                f"{self.api_url}/tx",
                data=raw_tx,
                headers={"Content-Type": "text/plain"},
            )
            if response.status_code == 200:
                return response.text  # TXID
            else:
                raise Exception(f"Erreur de diffusion: {response.text}")
        except Exception as e:
            raise Exception(f"Erreur lors de la diffusion: {str(e)}")

    def get_transaction_status(self, txid):
        """Vérifier le statut d'une transaction"""
        try:
            response = requests.get(f"{self.api_url}/tx/{txid}")
            if response.status_code == 200:
                data = response.json()
                return {
                    "confirmations": data.get("status", {}).get("confirmed", False),
                    "block_height": data.get("status", {}).get("block_height"),
                    "fee": data.get("fee", 0),
                }
            return None
        except Exception:
            return None

    def _get_encryption_key(self):
        """Générer une clé de chiffrement basée sur SECRET_KEY"""
        if not CRYPTOGRAPHY_AVAILABLE:
            return None

        from django.conf import settings
        import base64

        key = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
        return base64.urlsafe_b64encode(key)


class ExchangeService:
    """Service pour gérer les échanges entre devises"""

    def __init__(self):
        self.rates = {
            "BCT_FBU": Decimal("150000000"),  # 1 BCT = 150M FBU (exemple)
            "FBU_BCT": Decimal("0.0000000067"),  # 1 FBU = 0.0000000067 BCT
            "USDT_FBU": Decimal("3500"),  # 1 USDT = 3500 FBU
            "FBU_USDT": Decimal("0.000286"),  # 1 FBU = 0.000286 USDT
            "BCT_USDT": Decimal("42857"),  # 1 BCT = 42857 USDT (exemple)
            "USDT_BCT": Decimal("0.0000233"),  # 1 USDT = 0.0000233 BCT
        }

    def get_exchange_rate(self, from_currency, to_currency):
        """Obtenir le taux de change entre deux devises"""
        rate_key = f"{from_currency}_{to_currency}"
        return self.rates.get(rate_key, Decimal("1"))

    def calculate_exchange(self, from_currency, to_currency, amount):
        """Calculer le montant après échange"""
        rate = self.get_exchange_rate(from_currency, to_currency)
        return amount * rate

    def execute_exchange(self, user, from_currency, to_currency, amount):
        """Exécuter un échange entre devises"""
        try:
            from_wallet = user.wallets.get(currency=from_currency)
            to_wallet = user.wallets.get(currency=to_currency)

            if from_wallet.balance < amount:
                raise Exception("Amafaranga ntahagije")

            # Calculer le montant à recevoir
            exchange_rate = self.get_exchange_rate(from_currency, to_currency)
            to_amount = amount * exchange_rate

            # Créer l'échange
            from transactions.models import Exchange

            exchange = Exchange.objects.create(
                user=user,
                from_wallet=from_wallet,
                to_wallet=to_wallet,
                from_amount=amount,
                to_amount=to_amount,
                exchange_rate=exchange_rate,
            )

            # Mettre à jour les soldes
            from_wallet.balance -= amount
            to_wallet.balance += to_amount
            from_wallet.save()
            to_wallet.save()

            # Marquer l'échange comme terminé
            exchange.status = "CONFIRMED"
            exchange.save()

            return exchange

        except Exception as e:
            raise Exception(f"Erreur lors de l'échange: {str(e)}")
