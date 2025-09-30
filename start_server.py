#!/usr/bin/env python
"""
Script de demarrage du serveur IwacuTech Wallet API
"""
import os
import sys
import django
from django.core.management import execute_from_command_line
from django.contrib.auth import get_user_model

def create_test_data():
    """Creer des donnees de test"""
    User = get_user_model()
    
    # Creer un superutilisateur si il n'existe pas
    if not User.objects.filter(is_superuser=True).exists():
        User.objects.create_superuser(
            email='admin@iwacutech.com',
            username='admin',
            password='admin123'
        )
        print("Superutilisateur cree: admin@iwacutech.com / admin123")
    
    # Creer un utilisateur de test
    if not User.objects.filter(email='test@iwacutech.com').exists():
        user = User.objects.create_user(
            email='test@iwacutech.com',
            username='testuser',
            password='TestPassword123!',
            is_email_verified=True
        )
        print("Utilisateur de test cree: test@iwacutech.com / TestPassword123!")
        
        # Creer des wallets de test
        from wallet.models import Wallet
        from decimal import Decimal
        
        # Wallet FBU avec solde initial
        fbu_wallet = Wallet.objects.create(
            user=user,
            currency='FBU',
            address=f'fbu_{user.id}_1',
            balance=Decimal('5000000'),  # 5M FBU
            private_key_encrypted='',
            public_key=''
        )
        print("Wallet FBU cree avec 5,000,000 FBU")
        
        # Wallet BCT
        bct_wallet = Wallet.objects.create(
            user=user,
            currency='BCT',
            address='tb1qw508d6qejxtdg4y5r3zarvary0c5xw7kxpjzsx',
            balance=Decimal('0.1'),  # 0.1 BCT
            private_key_encrypted='fake_encrypted_key',
            public_key='fake_public_key'
        )
        print("Wallet BCT cree avec 0.1 BCT")

def main():
    """Fonction principale"""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iwacutechapi.settings')
    
    try:
        django.setup()
        
        print("Demarrage du serveur IwacuTech Wallet API...")
        print("Creation des donnees de test...")
        
        create_test_data()
        
        print("\n" + "="*60)
        print("API IwacuTech Wallet prete !")
        print("="*60)
        print("URL de base: http://localhost:8000")
        print("Admin: http://localhost:8000/admin/")
        print("Endpoints principaux:")
        print("   - POST /api/auth/register/ - Inscription")
        print("   - POST /api/auth/login/ - Connexion")
        print("   - GET  /api/wallets/ - Liste des wallets")
        print("   - POST /api/wallets/ - Creer un wallet")
        print("   - GET  /api/transactions/ - Liste des transactions")
        print("   - POST /api/transactions/exchange/ - Echange de devises")
        print("\nCompte de test:")
        print("   Email: test@iwacutech.com")
        print("   Mot de passe: TestPassword123!")
        print("\nAdmin:")
        print("   Email: admin@iwacutech.com")
        print("   Mot de passe: admin123")
        print("="*60)
        
        # Demarrer le serveur
        execute_from_command_line(['manage.py', 'runserver', '0.0.0.0:8000'])
        
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc

if __name__ == '__main__':
    main()