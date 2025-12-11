#!/usr/bin/env python
import os
import django
import sys

# Setup Django
sys.path.append(os.path.dirname(__file__))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "iwacutechapi.settings")
django.setup()

from accounts.models import User
from django.db.models import Q

# Test pool user detection
print("Testing pool user detection...")

try:
    pool_user = User.objects.get(username="pool")
    print(f"Found pool user: {pool_user.email}")

    # Test the detection logic used in LiquidityPoolService
    is_pool_user = (
        (
            Q(email__icontains="pool")
            | Q(username__in=["pool", "admin", "liquidity_pool"])
        )
        .filter(pk=pool_user.pk)
        .exists()
    )

    print(f"Is pool user: {is_pool_user}")

    if is_pool_user:
        print("✅ Pool user detection working correctly")
    else:
        print("❌ Pool user detection failed")

except User.DoesNotExist:
    print("Pool user not found")
except Exception as e:
    print(f"Error: {e}")
    import traceback

    traceback.print_exc()
