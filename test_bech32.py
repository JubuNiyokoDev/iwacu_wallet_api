#!/usr/bin/env python
"""
Test direct avec bitcoinlib comme dans votre exemple
"""
import os
import django
import secrets

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iwacutechapi.settings')
django.setup()

from bitcoinlib.wallets import Wallet as BitcoinWallet
from django.contrib.auth import get_user_model
from wallet.models import Wallet

def test_bech32():
    print("=== TEST BECH32 DIRECT ===\n")
    
    # Créer utilisateur
    User = get_user_model()
    user, created = User.objects.get_or_create(
        email='bech32@test.com',
        defaults={'username': 'bech32user', 'is_email_verified': True}
    )
    
    # Supprimer anciens wallets
    Wallet.objects.filter(user=user, currency='BCT').delete()
    
    # Créer wallet comme dans votre exemple
    wallet_name = f"test_wallet_{secrets.token_hex(4)}"
    btc_wallet = BitcoinWallet.create(wallet_name, network="testnet")
    
    # Récupérer l'adresse
    address = btc_wallet.get_key().address
    private_key = btc_wallet.get_key().wif
    public_key = str(btc_wallet.get_key().public())
    
    print(f"Wallet name: {wallet_name}")
    print(f"ADRESSE: {address}")
    print(f"Type: {type(address)}")
    print(f"Commence par tb1q: {address.startswith('tb1q')}")
    
    # Sauvegarder en base
    wallet = Wallet.objects.create(
        user=user,
        currency='BCT',
        address=address,
        private_key_encrypted=private_key,
        public_key=public_key,
    )
    
    print(f"Wallet sauvegarde avec adresse: {wallet.address}")
    
    return address

if __name__ == '__main__':
    test_bech32()