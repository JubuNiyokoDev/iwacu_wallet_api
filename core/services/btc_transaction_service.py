"""
Service pour créer et envoyer de vraies transactions Bitcoin testnet.
Utilise Blockstream pour les UTXOs et bitcoinlib pour la signature.
"""

import logging
import requests
from decimal import Decimal
from typing import Dict, Optional, Tuple, List

logger = logging.getLogger(__name__)


class BTCTransactionService:
    """
    Service pour envoyer des transactions Bitcoin testnet réelles.
    Approche: Blockstream pour UTXOs + bitcoinlib pour signature + Blockstream pour broadcast
    """

    @classmethod
    def get_utxos_from_blockstream(cls, address: str) -> List[Dict]:
        """Obtenir les UTXOs depuis Blockstream API (rapide, pas de limite)"""
        try:
            url = f"https://blockstream.info/testnet/api/address/{address}/utxo"
            response = requests.get(url, timeout=10)

            if response.status_code == 200:
                utxos = response.json()
                logger.info(f"[BTC_UTXO] Found {len(utxos)} UTXOs for {address}")
                return utxos
            else:
                logger.error(f"[BTC_UTXO] Error fetching UTXOs: {response.status_code}")
                return []
        except Exception as e:
            logger.error(f"[BTC_UTXO] Error: {e}")
            return []

    @classmethod
    def get_real_balance(cls, address: str) -> Decimal:
        """Obtenir le solde réel depuis Blockstream (rapide)"""
        try:
            url = f"https://blockstream.info/testnet/api/address/{address}"
            response = requests.get(url, timeout=10)

            if response.status_code == 200:
                data = response.json()
                funded = data.get("chain_stats", {}).get("funded_txo_sum", 0)
                spent = data.get("chain_stats", {}).get("spent_txo_sum", 0)
                balance_satoshi = funded - spent
                balance_btc = Decimal(balance_satoshi) / Decimal("1e8")

                logger.info(f"[BTC_BALANCE] {address}: {balance_btc} BTC")
                return balance_btc
            else:
                logger.error(f"[BTC_BALANCE] Error: {response.status_code}")
                return Decimal("0")
        except Exception as e:
            logger.error(f"[BTC_BALANCE] Error: {e}")
            return Decimal("0")

    @classmethod
    def get_raw_transaction(cls, txid: str) -> Optional[str]:
        """Obtenir la transaction brute depuis Blockstream"""
        try:
            url = f"https://blockstream.info/testnet/api/tx/{txid}/hex"
            response = requests.get(url, timeout=10)

            if response.status_code == 200:
                return response.text
            else:
                logger.error(f"[BTC_RAW_TX] Error: {response.status_code}")
                return None
        except Exception as e:
            logger.error(f"[BTC_RAW_TX] Error: {e}")
            return None

    @classmethod
    def send_btc_transaction(
        cls,
        from_address: str,
        to_address: str,
        amount_btc: Decimal,
        private_key_hex: str,
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Envoyer une transaction Bitcoin testnet
        Utilise bitcoinlib pour construire et signer la transaction manuellement
        """

        def is_valid_btc_address(address: str, network: str = "testnet") -> bool:
            """
            Valide une adresse Bitcoin en fonction du réseau (mainnet ou testnet).
            """
            import re

            # Regex pour valider les adresses Bitcoin (legacy, segwit, bech32)
            btc_address_regex = {
                "mainnet": r"^(1|3|bc1)[a-zA-HJ-NP-Z0-9]{25,39}$",
                "testnet": r"^(m|n|2|tb1)[a-zA-HJ-NP-Z0-9]{25,39}$",
            }

            pattern = btc_address_regex.get(network, btc_address_regex["mainnet"])
            return re.match(pattern, address) is not None

        try:
            from bitcoinlib.transactions import Transaction, Input, Output
            from bitcoinlib.keys import Key
            from bitcoinlib.encoding import to_hexstring

            # Valider l'adresse destinataire
            if not is_valid_btc_address(to_address, network="testnet"):
                return False, None, f"Adresse Bitcoin invalide : {to_address}"

            # Nettoyer la clé privée
            if private_key_hex.startswith("encrypted_"):
                private_key_hex = private_key_hex.replace("encrypted_", "")

            amount_satoshi = int(float(amount_btc) * 1e8)

            logger.info(f"[BTC_TX] Sending {amount_btc} BTC ({amount_satoshi} sat)")
            logger.info(f"[BTC_TX] From: {from_address}")
            logger.info(f"[BTC_TX] To: {to_address}")

            # 1. Obtenir les UTXOs depuis Blockstream
            utxos = cls.get_utxos_from_blockstream(from_address)

            if not utxos:
                return False, None, "Aucun UTXO disponible. Le wallet est vide."

            # 2. Sélectionner les UTXOs nécessaires
            fee_satoshi = 2000  # Frais plus élevés pour éviter dust
            total_needed = amount_satoshi + fee_satoshi

            # Vérifier que le montant n'est pas dust
            if amount_satoshi < 546:
                return (
                    False,
                    None,
                    f"Montant trop petit (dust). Minimum: 546 satoshi (0.00000546 BTC)",
                )

            selected_utxos = []
            total_input = 0

            for utxo in utxos:
                selected_utxos.append(utxo)
                total_input += utxo["value"]

                if total_input >= total_needed:
                    break

            if total_input < total_needed:
                return (
                    False,
                    None,
                    f"Solde insuffisant. Disponible: {total_input} sat, Requis: {total_needed} sat",
                )

            logger.info(
                f"[BTC_TX] Selected {len(selected_utxos)} UTXOs, total: {total_input} sat"
            )

            # 3. Créer la clé
            key = Key(private_key_hex, network="testnet")

            # 4. Créer la transaction manuellement
            tx = Transaction(network="testnet", witness_type="segwit")

            # Ajouter les inputs avec les transactions précédentes
            for utxo in selected_utxos:
                # Obtenir la transaction précédente
                prev_tx_hex = cls.get_raw_transaction(utxo["txid"])
                if not prev_tx_hex:
                    return (
                        False,
                        None,
                        f"Impossible de récupérer la transaction {utxo['txid']}",
                    )

                tx.add_input(
                    prev_txid=utxo["txid"],
                    output_n=utxo["vout"],
                    keys=key,
                    value=utxo["value"],
                    witness_type="segwit",
                    address=from_address,
                )

            # Ajouter l'output principal (destinataire)
            tx.add_output(amount_satoshi, to_address)

            # Ajouter le change si nécessaire
            change = total_input - total_needed
            if change >= 1000:  # Dust limit plus sûr
                tx.add_output(change, from_address)
                logger.info(f"[BTC_TX] Change output: {change} sat")
            else:
                # Si le change est trop petit, l'ajouter aux frais
                logger.info(f"[BTC_TX] Change too small ({change} sat), adding to fees")

            # 5. Signer la transaction
            logger.info(f"[BTC_TX] Signing transaction...")
            tx.sign()

            # 6. Vérifier la signature
            verified = tx.verify()
            logger.info(f"[BTC_TX] Transaction verified: {verified}")

            # 7. Broadcaster la transaction
            logger.info(f"[BTC_TX] Broadcasting transaction...")
            raw_tx = tx.raw_hex()

            logger.info(f"[BTC_TX] Raw TX (first 100 chars): {raw_tx[:100]}...")

            # Broadcaster via Blockstream
            broadcast_url = "https://blockstream.info/testnet/api/tx"
            response = requests.post(broadcast_url, data=raw_tx, timeout=15)

            if response.status_code == 200:
                txid = response.text
                logger.info(f"[BTC_TX] ✅ Transaction broadcasted: {txid}")
                logger.info(
                    f"[BTC_TX] Explorer: https://blockstream.info/testnet/tx/{txid}"
                )
                return True, txid, None
            else:
                error_msg = f"Erreur broadcast: {response.text[:200]}"
                logger.error(f"[BTC_TX] {error_msg}")
                return False, None, error_msg

        except Exception as e:
            error_msg = f"Erreur: {str(e)}"
            logger.error(f"[BTC_TX] {error_msg}")
            import traceback

            traceback.print_exc()
            return False, None, error_msg

    @classmethod
    def estimate_fee(
        cls, from_address: str, to_address: str, amount_satoshi: int
    ) -> Decimal:
        """Estimer les frais (fixes pour testnet)"""
        return Decimal("0.00002")  # 2000 satoshi
