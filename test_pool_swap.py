#!/usr/bin/env python
import os
import django
import sys

# Setup Django
sys.path.append(os.path.dirname(__file__))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "iwacutechapi.settings")
django.setup()

from decimal import Decimal
from accounts.models import User
from core.services.liquidity_pool_service import LiquidityPoolService

# Test pool user swap
print("Testing pool user BTC to FBU swap...")

try:
    # Get pool user
    pool_user = User.objects.get(username="pool")
    print(f"Found pool user: {pool_user.email}")

    # Check if pool user has BTC and FBU wallets
    btc_wallet = pool_user.wallets.filter(currency="BTC", is_active=True).first()
    fbu_wallet = pool_user.wallets.filter(currency="FBU", is_active=True).first()

    if not btc_wallet:
        print("Pool user has no BTC wallet")
        sys.exit(1)

    if not fbu_wallet:
        print("Pool user has no FBU wallet")
        sys.exit(1)

    print(f"BTC wallet balance: {btc_wallet.balance}")
    print(f"FBU wallet balance: {fbu_wallet.balance}")

    # Test swap quote
    quote = LiquidityPoolService.get_swap_quote("BTC", "FBU", Decimal("0.00001"))
    print(f"Swap quote: {quote}")

    # Test actual swap
    if btc_wallet.balance >= Decimal("0.00001"):
        print("Executing swap...")
        success, swap, error = LiquidityPoolService.execute_swap_crypto_to_fbu(
            user=pool_user,
            from_currency="BTC",
            to_currency="FBU",
            crypto_amount=Decimal("0.00001"),
        )

        if success:
            print("✅ Swap successful!")
            print(f"Swap ID: {swap.id}")
            print(f"TXID: {swap.blockchain_txid}")
            print(f"Status: {swap.status}")

            # Refresh balances
            btc_wallet.refresh_from_db()
            fbu_wallet.refresh_from_db()
            print(f"New BTC balance: {btc_wallet.balance}")
            print(f"New FBU balance: {fbu_wallet.balance}")
        else:
            print(f"❌ Swap failed: {error}")
    else:
        print("Insufficient BTC balance for test")

except User.DoesNotExist:
    print("Pool user not found")
except Exception as e:
    print(f"Error: {e}")
    import traceback

    traceback.print_exc()
