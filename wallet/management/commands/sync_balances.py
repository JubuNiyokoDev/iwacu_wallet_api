from django.core.management.base import BaseCommand
from core.services.blockchain_sync_service import BlockchainSyncService
from wallet.models import Wallet

class Command(BaseCommand):
    help = 'Synchroniser les soldes avec la blockchain'

    def add_arguments(self, parser):
        parser.add_argument(
            '--user-id',
            type=int,
            help='ID utilisateur spécifique à synchroniser',
        )
        parser.add_argument(
            '--currency',
            type=str,
            help='Devise spécifique à synchroniser (BTC, ETH)',
        )

    def handle(self, *args, **options):
        user_id = options.get('user_id')
        currency = options.get('currency')
        
        if user_id:
            wallets = Wallet.objects.filter(user_id=user_id, is_active=True)
            if currency:
                wallets = wallets.filter(currency=currency)
        elif currency:
            wallets = Wallet.objects.filter(currency=currency, is_active=True)
        else:
            wallets = Wallet.objects.filter(currency__in=['BTC', 'ETH'], is_active=True)
        
        self.stdout.write(f"Synchronisation de {wallets.count()} wallets...")
        
        synced_count = 0
        for wallet in wallets:
            success = BlockchainSyncService.sync_wallet_balance(wallet)
            if success:
                synced_count += 1
                self.stdout.write(
                    self.style.SUCCESS(
                        f'✓ {wallet.currency} {wallet.address[:20]}... synchronisé'
                    )
                )
            else:
                self.stdout.write(
                    self.style.ERROR(
                        f'✗ Erreur sync {wallet.currency} {wallet.address[:20]}...'
                    )
                )
        
        self.stdout.write(
            self.style.SUCCESS(f'Synchronisation terminée: {synced_count}/{wallets.count()} wallets')
        )