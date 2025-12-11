#!/usr/bin/env python
import os
import django
import sys

# Setup Django
sys.path.append(os.path.dirname(__file__))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "iwacutechapi.settings")
django.setup()

from wallet.models import Wallet
from core.services.blockchain_sync_service import BlockchainSyncService

# Test pool wallet sync skipping
print("Testing pool wallet sync skipping...")

# Get pool wallets
pool_wallets = Wallet.objects.filter(
    user__email__icontains="pool", currency__in=["BTC", "ETH"], is_active=True
).select_related("user")

print(f"Found {pool_wallets.count()} pool wallets:")
for wallet in pool_wallets:
    print(f"  - {wallet.currency} wallet for {wallet.user.email}: {wallet.address}")

# Test sync_wallet_balance on pool wallet
if pool_wallets.exists():
    pool_wallet = pool_wallets.first()
    print(f"\nTesting sync_wallet_balance on pool wallet...")
    result = BlockchainSyncService.sync_wallet_balance(pool_wallet)
    print(f"Sync result: {result} (should be True - pool wallets are skipped)")

    # Check balance wasn't reset
    pool_wallet.refresh_from_db()
    print(f"Pool wallet balance after sync: {pool_wallet.balance}")

print("\nTest completed.")
