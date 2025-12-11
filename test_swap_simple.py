#!/usr/bin/env python
"""
Test simple du swap BTC -> FBU
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iwacutechapi.settings')
django.setup()

from decimal import Decimal
from accounts.models import User
from core.services.liquidity_pool_service import LiquidityPoolService

def test_simple_swap():
    """Test simple du swap"""
    try:
        # Trouver un utilisateur test
        user = User.objects.filter(email__icontains='test').first()
        if not user:
            user = User.objects.first()
        
        print(f"Test avec utilisateur: {user.email}")
        
        # Test swap BTC -> FBU
        success, swap, error = LiquidityPoolService.execute_swap_crypto_to_fbu(
            user=user,
            from_currency='BTC',
            to_currency='FBU', 
            crypto_amount=Decimal('0.001')
        )
        
        if success:
            print("SUCCESS: Swap reussi!")
            print(f"Swap ID: {swap.id}")
            print(f"Montant: {swap.from_amount} BTC -> {swap.to_amount} FBU")
        else:
            print(f"ERREUR: {error}")
            
    except Exception as e:
        print(f"EXCEPTION: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_simple_swap()