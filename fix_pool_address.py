#!/usr/bin/env python
"""
Script pour corriger l'adresse BTC du pool invalide
"""
import os
import django

# Configuration Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iwacutechapi.settings')
django.setup()

from wallet.models import Wallet
from accounts.models import User

def fix_pool_btc_address():
    """Corriger l'adresse BTC du pool invalide"""
    
    # Adresse Bitcoin testnet valide
    VALID_BTC_TESTNET_ADDRESS = "tb1qw508d6qejxtdg4y5r3zarvary0c5xw7kxpjzsx"
    
    try:
        # Chercher les wallets avec l'adresse invalide
        invalid_wallets = Wallet.objects.filter(
            address__icontains="pool_btc_address_test"
        )
        
        print(f"Trouvé {invalid_wallets.count()} wallets avec adresse invalide")
        
        for wallet in invalid_wallets:
            print(f"Correction wallet {wallet.id} - User: {wallet.user.email}")
            print(f"Ancienne adresse: {wallet.address}")
            
            # Corriger l'adresse
            wallet.address = VALID_BTC_TESTNET_ADDRESS
            wallet.save()
            
            print(f"Nouvelle adresse: {wallet.address}")
            print("---")
        
        # Chercher aussi les utilisateurs pool
        pool_users = User.objects.filter(
            username__in=['pool', 'admin', 'liquidity_pool']
        )
        
        print(f"Trouvé {pool_users.count()} utilisateurs pool")
        
        for user in pool_users:
            btc_wallets = user.wallets.filter(currency='BTC')
            for wallet in btc_wallets:
                if 'test' in wallet.address or len(wallet.address) < 20:
                    print(f"Correction wallet BTC pool - User: {user.email}")
                    print(f"Ancienne adresse: {wallet.address}")
                    wallet.address = VALID_BTC_TESTNET_ADDRESS
                    wallet.save()
                    print(f"Nouvelle adresse: {wallet.address}")
        
        print("✅ Correction terminée!")
        
    except Exception as e:
        print(f"❌ Erreur: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_pool_btc_address()