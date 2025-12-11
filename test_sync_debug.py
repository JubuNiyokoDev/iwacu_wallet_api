#!/usr/bin/env python
import os
import django
import sys
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)

# Setup Django
sys.path.append(os.path.dirname(__file__))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "iwacutechapi.settings")
django.setup()

from core.services.blockchain_sync_service import BlockchainSyncService

print("Testing sync_all_wallets...")
BlockchainSyncService.sync_all_wallets()
print("Sync completed.")
