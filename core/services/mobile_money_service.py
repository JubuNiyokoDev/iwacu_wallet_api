"""
Service pour gérer les transactions Mobile Money (Lumicash, Ecocash, etc.)
"""
from decimal import Decimal
from typing import Dict, Optional
from django.db import transaction
from django.utils import timezone
import logging

logger = logging.getLogger(__name__)

class MobileMoneyService:
    """Service pour gérer les dépôts et retraits Mobile Money"""
    
    # Frais par provider (en pourcentage)
    PROVIDER_FEES = {
        'LUMICASH': Decimal('0.01'),  # 1%
        'ECOCASH': Decimal('0.015'),  # 1.5%
        'MOBICASH': Decimal('0.01'),  # 1%
    }
    
    # Limites par transaction
    MIN_DEPOSIT = Decimal('1000')  # 1000 FBU minimum
    MAX_DEPOSIT = Decimal('5000000')  # 5M FBU maximum
    MIN_WITHDRAWAL = Decimal('1000')
    MAX_WITHDRAWAL = Decimal('5000000')
    
    @classmethod
    def calculate_deposit_fee(cls, amount: Decimal, provider: str) -> Decimal:
        """Calculer les frais de dépôt"""
        fee_percentage = cls.PROVIDER_FEES.get(provider, Decimal('0.01'))
        return amount * fee_percentage
    
    @classmethod
    def calculate_withdrawal_fee(cls, amount: Decimal, provider: str) -> Decimal:
        """Calculer les frais de retrait"""
        fee_percentage = cls.PROVIDER_FEES.get(provider, Decimal('0.01'))
        return amount * fee_percentage
    
    @classmethod
    @transaction.atomic
    def process_deposit(cls, user, wallet, amount: Decimal, provider: str, phone_number: str) -> Dict:
        """
        Traiter un dépôt Mobile Money vers FBU wallet
        
        Args:
            user: Utilisateur
            wallet: Wallet FBU
            amount: Montant à déposer
            provider: Provider (LUMICASH, ECOCASH, etc.)
            phone_number: Numéro de téléphone
            
        Returns:
            Dict avec les détails de la transaction
        """
        from transactions.models import MobileMoneyTransaction, Transaction
        
        try:
            # Valider le montant
            if amount < cls.MIN_DEPOSIT:
                raise ValueError(f"Montant minimum: {cls.MIN_DEPOSIT} FBU")
            if amount > cls.MAX_DEPOSIT:
                raise ValueError(f"Montant maximum: {cls.MAX_DEPOSIT} FBU")
            
            # Calculer les frais
            fee = cls.calculate_deposit_fee(amount, provider)
            net_amount = amount - fee
            
            # Créer la transaction principale
            main_transaction = Transaction.objects.create(
                user=user,
                to_wallet=wallet,
                amount=net_amount,
                currency='FBU',
                fee=fee,
                transaction_type='DEPOSIT',
                status='PENDING',
                memo=f"Dépôt Mobile Money via {provider}"
            )
            
            # Créer la transaction Mobile Money
            mm_transaction = MobileMoneyTransaction.objects.create(
                user=user,
                wallet=wallet,
                transaction=main_transaction,
                provider=provider,
                transaction_type='DEPOSIT',
                amount=amount,
                fee=fee,
                phone_number=phone_number,
                status='PENDING'
            )
            
            # Simuler l'appel API au provider
            # Dans la vraie implémentation, appeler l'API du provider ici
            provider_response = cls._call_provider_api(
                provider=provider,
                action='deposit',
                phone_number=phone_number,
                amount=amount
            )
            
            if provider_response['success']:
                # Créditer le wallet
                wallet.balance += net_amount
                wallet.save()
                
                # Mettre à jour les statuts
                main_transaction.status = 'CONFIRMED'
                main_transaction.save()
                
                mm_transaction.status = 'COMPLETED'
                mm_transaction.provider_transaction_id = provider_response.get('transaction_id')
                mm_transaction.completed_at = timezone.now()
                mm_transaction.save()
                
                return {
                    'success': True,
                    'transaction_id': str(mm_transaction.id),
                    'amount': str(amount),
                    'net_amount': str(net_amount),
                    'fee': str(fee),
                    'provider': provider,
                    'status': 'COMPLETED'
                }
            else:
                # Échec
                main_transaction.status = 'FAILED'
                main_transaction.save()
                
                mm_transaction.status = 'FAILED'
                mm_transaction.save()
                
                raise ValueError(f"Échec du dépôt: {provider_response.get('error', 'Erreur inconnue')}")
                
        except Exception as e:
            logger.error(f"Erreur lors du dépôt Mobile Money: {e}")
            raise
    
    @classmethod
    @transaction.atomic
    def process_withdrawal(cls, user, wallet, amount: Decimal, provider: str, phone_number: str) -> Dict:
        """
        Traiter un retrait du wallet FBU vers Mobile Money
        
        Args:
            user: Utilisateur
            wallet: Wallet FBU
            amount: Montant à retirer
            provider: Provider (LUMICASH, ECOCASH, etc.)
            phone_number: Numéro de téléphone
            
        Returns:
            Dict avec les détails de la transaction
        """
        from transactions.models import MobileMoneyTransaction, Transaction
        from wallet.models import Wallet
        
        try:
            # Valider le montant
            if amount < cls.MIN_WITHDRAWAL:
                raise ValueError(f"Montant minimum: {cls.MIN_WITHDRAWAL} FBU")
            if amount > cls.MAX_WITHDRAWAL:
                raise ValueError(f"Montant maximum: {cls.MAX_WITHDRAWAL} FBU")
            
            # Calculer les frais
            fee = cls.calculate_withdrawal_fee(amount, provider)
            total_debit = amount + fee
            
            # Vérifier le solde
            wallet = Wallet.objects.select_for_update().get(id=wallet.id)
            available_balance = wallet.get_available_balance()
            
            if available_balance < total_debit:
                raise ValueError(f"Solde insuffisant. Disponible: {available_balance} FBU")
            
            # Créer la transaction principale
            main_transaction = Transaction.objects.create(
                user=user,
                from_wallet=wallet,
                amount=amount,
                currency='FBU',
                fee=fee,
                transaction_type='WITHDRAWAL',
                status='PENDING',
                memo=f"Retrait Mobile Money via {provider}"
            )
            
            # Créer la transaction Mobile Money
            mm_transaction = MobileMoneyTransaction.objects.create(
                user=user,
                wallet=wallet,
                transaction=main_transaction,
                provider=provider,
                transaction_type='WITHDRAWAL',
                amount=amount,
                fee=fee,
                phone_number=phone_number,
                status='PENDING'
            )
            
            # Débiter le wallet
            wallet.balance -= total_debit
            wallet.save()
            
            # Simuler l'appel API au provider
            provider_response = cls._call_provider_api(
                provider=provider,
                action='withdrawal',
                phone_number=phone_number,
                amount=amount
            )
            
            if provider_response['success']:
                # Mettre à jour les statuts
                main_transaction.status = 'CONFIRMED'
                main_transaction.save()
                
                mm_transaction.status = 'COMPLETED'
                mm_transaction.provider_transaction_id = provider_response.get('transaction_id')
                mm_transaction.completed_at = timezone.now()
                mm_transaction.save()
                
                return {
                    'success': True,
                    'transaction_id': str(mm_transaction.id),
                    'amount': str(amount),
                    'fee': str(fee),
                    'provider': provider,
                    'status': 'COMPLETED'
                }
            else:
                # Échec - rembourser le wallet
                wallet.balance += total_debit
                wallet.save()
                
                main_transaction.status = 'FAILED'
                main_transaction.save()
                
                mm_transaction.status = 'FAILED'
                mm_transaction.save()
                
                raise ValueError(f"Échec du retrait: {provider_response.get('error', 'Erreur inconnue')}")
                
        except Exception as e:
            logger.error(f"Erreur lors du retrait Mobile Money: {e}")
            raise
    
    @classmethod
    def _call_provider_api(cls, provider: str, action: str, phone_number: str, amount: Decimal) -> Dict:
        """
        Appeler l'API du provider Mobile Money
        
        NOTE: Ceci est une simulation. Dans la vraie implémentation,
        intégrer les vraies APIs de Lumicash, Ecocash, etc.
        """
        import uuid
        
        # Simulation - toujours succès pour le moment
        # TODO: Intégrer les vraies APIs
        logger.info(f"Simulation appel API {provider}: {action} {amount} FBU vers {phone_number}")
        
        return {
            'success': True,
            'transaction_id': f"{provider}_{uuid.uuid4().hex[:12]}",
            'status': 'completed'
        }