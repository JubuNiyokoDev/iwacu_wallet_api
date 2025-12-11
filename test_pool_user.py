#!/usr/bin/env python
import os
import django
import sys

# Setup Django
sys.path.append(os.path.dirname(__file__))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "iwacutechapi.settings")
django.setup()

from django.db.models import Q
from wallet.models import Wallet

# Test pool user detection
pool_user_ids = (
    Wallet.objects.filter(
        Q(user__email__icontains="pool")
        | Q(user__username__in=["pool", "admin", "liquidity_pool"]),
        currency__in=["BTC", "ETH"],
        is_active=True,
    )
    .values_list("user_id", flat=True)
    .distinct()
)

print(f"Pool user IDs: {list(pool_user_ids)}")

# Check specific user
from accounts.models import User

try:
    pool_user = User.objects.get(username="pool")
    is_pool = (
        (
            Q(email__icontains="pool")
            | Q(username__in=["pool", "admin", "liquidity_pool"])
        )
        .filter(pk=pool_user.pk)
        .exists()
    )
    print(f"User 'pool' is pool user: {is_pool}")
except User.DoesNotExist:
    print("User 'pool' not found")
