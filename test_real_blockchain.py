#!/usr/bin/env python
"""
Script de test avec vraies adresses Bitcoin testnet
"""
import os
import django
import requests
import json

# Configuration Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iwacutechapi.settings')
django.setup()

from django.contrib.auth import get_user_model
from wallet.models import Wallet
from wallet.services import BlockchainService

def test_api_endpoints():
    """Tester les endpoints API avec vraies adresses"""
    base_url = "http://localhost:8000"
    
    print("=== TEST API AVEC VRAIES ADRESSES BITCOIN TESTNET ===\n")
    
    # 1. Inscription
    print("1. Test inscription...")
    register_data = {
        "email": "realtest@iwacutech.com",
        "username": "realuser",
        "password": "RealTest123!",
        "password_confirm": "RealTest123!"
    }
    
    response = requests.post(f"{base_url}/api/auth/register/", json=register_data)
    print(f"Inscription: {response.status_code}")
    if response.status_code == 201:
        print("✓ Utilisateur créé avec succès")
    
    # 2. Connexion
    print("\n2. Test connexion...")
    login_data = {
        "email": "realtest@iwacutech.com", 
        "password": "RealTest123!"
    }
    
    # Marquer l'email comme vérifié
    User = get_user_model()
    try:
        user = User.objects.get(email="realtest@iwacutech.com")
        user.is_email_verified = True
        user.save()
        print("✓ Email marqué comme vérifié")
    except:
        pass
    
    response = requests.post(f"{base_url}/api/auth/login/", json=login_data)
    print(f"Connexion: {response.status_code}")
    
    if response.status_code == 200:
        token = response.json()['token']
        print(f"✓ Token obtenu: {token[:20]}...")
        
        headers = {"Authorization": f"Token {token}"}
        
        # 3. Créer wallet Bitcoin avec vraie adresse
        print("\n3. Test création wallet Bitcoin...")
        wallet_data = {"currency": "BCT"}
        response = requests.post(f"{base_url}/api/wallets/", json=wallet_data, headers=headers)
        print(f"Création wallet: {response.status_code}")
        
        if response.status_code == 201:
            wallet_info = response.json()['wallet']
            btc_address = wallet_info['address']
            print(f"✓ Wallet Bitcoin créé")
            print(f"📍 ADRESSE BITCOIN TESTNET: {btc_address}")
            print(f"💰 Envoyez des BTC testnet à cette adresse: https://testnet-faucet.mempool.co/")
            print(f"🔍 Vérifiez sur: https://blockstream.info/testnet/address/{btc_address}")
            
            # 4. Vérifier le solde
            print(f"\n4. Test vérification solde...")
            response = requests.get(f"{base_url}/api/wallets/balance/", headers=headers)
            if response.status_code == 200:
                balance = response.json()
                print(f"✓ Solde BCT: {balance['total_bct']} BTC")
            
            return btc_address, token, headers
    
    return None, None, None

def test_blockchain_integration():
    """Tester l'intégration blockchain directe"""
    print("\n=== TEST INTEGRATION BLOCKCHAIN DIRECTE ===\n")
    
    try:
        # Créer un service blockchain
        blockchain_service = BlockchainService()
        
        # Créer un utilisateur test
        User = get_user_model()
        user, created = User.objects.get_or_create(
            email='blockchain@iwacutech.com',
            defaults={
                'username': 'blockchainuser',
                'is_email_verified': True
            }
        )
        if created:
            user.set_password('Blockchain123!')
            user.save()
        
        print("1. Création wallet avec vraie adresse Bitcoin...")
        wallet = blockchain_service.create_wallet(user, 'BCT')
        
        print(f"✓ Wallet créé avec succès")
        print(f"📍 ADRESSE: {wallet.address}")
        print(f"🔑 Clé publique: {wallet.public_key[:50]}...")
        
        # Vérifier le solde sur la blockchain
        print(f"\n2. Vérification solde blockchain...")
        balance = blockchain_service.get_balance(wallet.address)
        print(f"✓ Solde blockchain: {balance} BTC")
        
        # Mettre à jour les UTXO
        print(f"\n3. Mise à jour UTXO...")
        blockchain_service.update_wallet_utxos(wallet)
        print(f"✓ UTXO mis à jour")
        print(f"✓ Solde wallet: {wallet.balance} BTC")
        
        return wallet.address
        
    except Exception as e:
        print(f"❌ Erreur: {str(e)}")
        return None

def create_admin_wallet():
    """Créer un wallet admin pour recevoir des BTC testnet"""
    print("\n=== CREATION WALLET ADMIN ===\n")
    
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
        print("✓ Admin créé")
    
    # Créer wallet Bitcoin pour admin
    try:
        blockchain_service = BlockchainService()
        admin_wallet = blockchain_service.create_wallet(admin, 'BCT')
        
        print(f"✓ Wallet admin créé")
        print(f"📍 ADRESSE ADMIN: {admin_wallet.address}")
        print(f"\n🎯 INSTRUCTIONS:")
        print(f"1. Copiez cette adresse: {admin_wallet.address}")
        print(f"2. Allez sur: https://testnet-faucet.mempool.co/")
        print(f"3. Collez l'adresse et demandez des BTC testnet")
        print(f"4. Vérifiez sur: https://blockstream.info/testnet/address/{admin_wallet.address}")
        
        return admin_wallet.address
        
    except Exception as e:
        print(f"❌ Erreur création wallet admin: {str(e)}")
        return None

def main():
    """Fonction principale de test"""
    print("🚀 DEMARRAGE TESTS BLOCKCHAIN REEL\n")
    
    # Test 1: Intégration blockchain directe
    blockchain_address = test_blockchain_integration()
    
    # Test 2: Wallet admin
    admin_address = create_admin_wallet()
    
    # Test 3: API endpoints
    api_address, token, headers = test_api_endpoints()
    
    print(f"\n" + "="*80)
    print("📋 RESUME DES ADRESSES BITCOIN TESTNET CREEES:")
    print("="*80)
    
    if blockchain_address:
        print(f"🔗 Blockchain directe: {blockchain_address}")
    if admin_address:
        print(f"👤 Admin wallet: {admin_address}")
    if api_address:
        print(f"🌐 API wallet: {api_address}")
    
    print(f"\n💡 PROCHAINES ETAPES:")
    print(f"1. Envoyez des BTC testnet aux adresses ci-dessus")
    print(f"2. Attendez 1-2 confirmations")
    print(f"3. Testez les transactions entre wallets")
    print(f"4. Vérifiez les échanges FBU ↔ BCT")
    
    if token:
        print(f"\n🔑 Token API pour tests: {token}")
        print(f"📚 Testez avec Postman en utilisant ce token")

if __name__ == '__main__':
    main()