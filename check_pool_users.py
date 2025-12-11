#!/usr/bin/env python
import os
import django
import sys

# Setup Django
sys.path.append(os.path.dirname(__file__))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "iwacutechapi.settings")
django.setup()

from wallet.models import Wallet
from django.db.models import Q

print("Checking pool users...")

pool_wallets = Wallet.objects.filter(
    Q(user__email__icontains="pool")
    | Q(user__username__in=["pool", "admin", "liquidity_pool"]),
    currency__in=["BTC", "ETH"],
    is_active=True,
).select_related("user")

print(f"Found {pool_wallets.count()} pool wallets:")
for w in pool_wallets:
    print(
        f"  {w.currency} {w.address[:20]}... user: {w.user.username} email: {w.user.email}"
    )

# Also check all BTC wallets
print("\nAll BTC wallets:")
btc_wallets = Wallet.objects.filter(currency="BTC", is_active=True).select_related(
    "user"
)
for w in btc_wallets:
    print(f"  {w.address[:20]}... user: {w.user.username} email: {w.user.email}")
