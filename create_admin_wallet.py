#!/usr/bin/env python
"""
Créer un wallet admin avec l'adresse qui a des BTC testnet
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iwacutechapi.settings')
django.setup()

from django.contrib.auth import get_user_model
from wallet.models import Wallet
from wallet.services import BlockchainService

def create_admin_with_btc():
    print("=== CREATION ADMIN AVEC BTC TESTNET ===\n")
    
    User = get_user_model()
    
    # Créer ou récupérer admin
    admin, created = User.objects.get_or_create(
        email='admin@iwacutech.com',
        defaults={
            'username': 'admin',
            'is_superuser': True,
            'is_staff': True,
            'is_email_verified': True
        }
    )
    
    if created:
        admin.set_password('admin123')
        admin.save()
        print("Admin créé")
    else:
        print("Admin existant trouvé")
    
    # Supprimer TOUS les wallets avec cette adresse
    Wallet.objects.filter(address='tb1q436q527rpzn4k2auq8gaww7plkat2en7gnmd08').delete()
    Wallet.objects.filter(user=admin, currency='BCT').delete()
    
    # Créer wallet admin avec l'adresse qui a 10000 sats
    admin_wallet = Wallet.objects.create(
        user=admin,
        currency='BCT',
        address='tb1q436q527rpzn4k2auq8gaww7plkat2en7gnmd08',  # Adresse avec 10000 sats
        private_key_encrypted='fake_key_for_admin',
        public_key='fake_public_key_admin'
    )
    
    print(f"Wallet admin créé avec adresse: {admin_wallet.address}")
    
    # Vérifier le solde sur la blockchain
    service = BlockchainService()
    balance = service.get_balance(admin_wallet.address)
    
    print(f"Solde blockchain: {balance} BTC")
    print(f"Solde en satoshis: {int(balance * 100000000)}")
    
    # Mettre à jour le solde dans la base
    admin_wallet.balance = balance
    admin_wallet.save()
    
    print(f"Solde mis à jour dans la base: {admin_wallet.balance} BTC")
    
    # Mettre à jour les UTXO
    service.update_wallet_utxos(admin_wallet)
    
    print(f"UTXO mis à jour")
    print(f"Nombre d'UTXO: {admin_wallet.utxos.filter(is_spent=False).count()}")
    
    return admin_wallet

if __name__ == '__main__':
    wallet = create_admin_with_btc()
    print(f"\nADMIN WALLET PRET:")
    print(f"Email: admin@iwacutech.com")
    print(f"Password: admin123") 
    print(f"Adresse: {wallet.address}")
    print(f"Solde: {wallet.balance} BTC")