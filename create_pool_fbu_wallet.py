#!/usr/bin/env python
import os
import django
import sys

# Setup Django
sys.path.append(os.path.dirname(__file__))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "iwacutechapi.settings")
django.setup()

from accounts.models import User
from wallet.models import Wallet

# Create FBU wallet for pool user
print("Creating FBU wallet for pool user...")

try:
    pool_user = User.objects.get(username="pool")
    print(f"Found pool user: {pool_user.email}")

    # Check existing wallets
    existing_wallets = pool_user.wallets.all()
    print(
        f"Existing wallets: {[f'{w.currency}: {w.balance}' for w in existing_wallets]}"
    )

    # Create FBU wallet if it doesn't exist
    fbu_wallet, created = Wallet.objects.get_or_create(
        user=pool_user,
        currency="FBU",
        defaults={
            "address": f"fbu_pool_{pool_user.id}",
            "balance": 1000.0,  # Give some FBU for testing
            "is_active": True,
        },
    )

    if created:
        print(f"✅ Created FBU wallet with balance: {fbu_wallet.balance}")
    else:
        print(f"FBU wallet already exists with balance: {fbu_wallet.balance}")

    # Also ensure BTC wallet has some balance for testing
    btc_wallet = pool_user.wallets.filter(currency="BTC", is_active=True).first()
    if btc_wallet:
        if btc_wallet.balance == 0:
            btc_wallet.balance = 0.001  # Give some BTC for testing
            btc_wallet.save()
            print(f"✅ Set BTC wallet balance to: {btc_wallet.balance}")
        else:
            print(f"BTC wallet already has balance: {btc_wallet.balance}")
    else:
        print("No BTC wallet found for pool user")

except User.DoesNotExist:
    print("Pool user not found")
except Exception as e:
    print(f"Error: {e}")
    import traceback

    traceback.print_exc()
