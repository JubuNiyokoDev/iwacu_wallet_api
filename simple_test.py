#!/usr/bin/env python
"""
Test simple pour créer des adresses Bitcoin testnet réelles
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iwacutechapi.settings')
django.setup()

from django.contrib.auth import get_user_model
from wallet.services import BlockchainService

def test_simple():
    print("=== TEST SIMPLE CREATION WALLET ===\n")
    
    # Créer utilisateur
    User = get_user_model()
    user, created = User.objects.get_or_create(
        email='simple@test.com',
        defaults={'username': 'simpleuser', 'is_email_verified': True}
    )
    
    if created:
        user.set_password('Test123!')
        user.save()
        print("Utilisateur cree")
    
    # Créer wallet
    try:
        from wallet.models import Wallet
        
        # Supprimer TOUS les wallets Bitcoin de cet utilisateur
        Wallet.objects.filter(user=user, currency='BCT').delete()
        
        # Supprimer aussi les wallets bitcoinlib existants
        try:
            from bitcoinlib import wallets
            existing_wallets = wallets.wallets_list()
            for w_name in existing_wallets:
                if f"wallet_{user.id}_BCT" in w_name:
                    wallets.wallet_delete(w_name)
        except:
            pass
        
        service = BlockchainService()
        wallet = service.create_wallet(user, 'BCT')
        
        print(f"Wallet cree avec succes!")
        print(f"ADRESSE BITCOIN TESTNET: {wallet.address}")
        print(f"Verifiez sur: https://blockstream.info/testnet/address/{wallet.address}")
        print(f"Faucet: https://testnet-faucet.mempool.co/")
        
        # Test balance
        service = BlockchainService()
        balance = service.get_balance(wallet.address)
        print(f"Solde actuel: {balance} BTC")
        
        return wallet.address
        
    except Exception as e:
        print(f"Erreur: {e}")
        return None

if __name__ == '__main__':
    test_simple()