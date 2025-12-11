from django.db import models
from django.contrib.auth import get_user_model
from wallet.models import Wallet
import uuid
from decimal import Decimal

User = get_user_model()

class Transaction(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'En attente'),
        ('CONFIRMED', 'Confirmée'),
        ('FAILED', 'Échouée'),
        ('CANCELLED', 'Annulée'),
    ]
    
    TYPE_CHOICES = [
        ('SEND', 'Envoi'),
        ('RECEIVE', 'Réception'),
        ('EXCHANGE', 'Échange'),
        ('DEPOSIT', 'Dépôt'),
        ('WITHDRAWAL', 'Retrait'),
        ('SWAP', 'Swap'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions')
    from_wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='sent_transactions', null=True, blank=True)
    to_wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='received_transactions', null=True, blank=True)
    
    # Adresses externes (pour les envois/réceptions vers/depuis des adresses non-wallet)
    from_address = models.CharField(max_length=255, blank=True)
    to_address = models.CharField(max_length=255, blank=True)
    
    amount = models.DecimalField(max_digits=18, decimal_places=8)
    currency = models.CharField(max_length=10)
    fee = models.DecimalField(max_digits=18, decimal_places=8, default=Decimal('0'))
    
    # Données blockchain
    txid = models.CharField(max_length=64, blank=True, null=True)
    block_height = models.IntegerField(null=True, blank=True)
    confirmations = models.IntegerField(default=0)
    
    transaction_type = models.CharField(max_length=15, choices=TYPE_CHOICES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    
    # Métadonnées
    memo = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['user', 'status', '-created_at']),
            models.Index(fields=['currency', 'transaction_type']),
        ]
    
    def __str__(self):
        return f"{self.transaction_type} - {self.amount} {self.currency}"

class Exchange(models.Model):
    """Échange entre devises"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='exchanges')
    
    from_wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='exchanges_from')
    to_wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='exchanges_to')
    
    from_amount = models.DecimalField(max_digits=18, decimal_places=8)
    to_amount = models.DecimalField(max_digits=18, decimal_places=8)
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=8)
    
    status = models.CharField(max_length=10, choices=Transaction.STATUS_CHOICES, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['user', 'status', '-created_at']),
        ]
    
    def __str__(self):
        return f"Exchange {self.from_amount} {self.from_wallet.currency} -> {self.to_amount} {self.to_wallet.currency}"

class MobileMoneyTransaction(models.Model):
    """Transactions Mobile Money pour FBU"""
    PROVIDER_CHOICES = [
        ('LUMICASH', 'Lumicash'),
        ('ECOCASH', 'Ecocash'),
        ('MOBICASH', 'Mobicash'),
    ]
    
    TYPE_CHOICES = [
        ('DEPOSIT', 'Dépôt'),
        ('WITHDRAWAL', 'Retrait'),
    ]
    
    STATUS_CHOICES = [
        ('PENDING', 'En attente'),
        ('PROCESSING', 'En cours'),
        ('COMPLETED', 'Complété'),
        ('FAILED', 'Échoué'),
        ('CANCELLED', 'Annulé'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='mobile_money_transactions')
    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='mobile_money_transactions')
    transaction = models.OneToOneField(Transaction, on_delete=models.CASCADE, related_name='mobile_money_detail', null=True, blank=True)
    
    provider = models.CharField(max_length=20, choices=PROVIDER_CHOICES)
    transaction_type = models.CharField(max_length=15, choices=TYPE_CHOICES)
    
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    fee = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0'))
    
    # Informations Mobile Money
    phone_number = models.CharField(max_length=20)
    provider_transaction_id = models.CharField(max_length=100, blank=True, null=True)
    
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='PENDING')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['user', 'status', '-created_at']),
            models.Index(fields=['provider', 'provider_transaction_id']),
        ]
    
    def __str__(self):
        return f"{self.transaction_type} - {self.amount} FBU via {self.provider}"

class SwapTransaction(models.Model):
    """Swap entre cryptomonnaies (incluant FBU)"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='swaps')
    
    from_wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='swaps_from')
    to_wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='swaps_to')
    
    from_currency = models.CharField(max_length=10)
    to_currency = models.CharField(max_length=10)
    
    from_amount = models.DecimalField(max_digits=18, decimal_places=8)
    to_amount = models.DecimalField(max_digits=18, decimal_places=8)
    
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=8)
    fee = models.DecimalField(max_digits=18, decimal_places=8, default=Decimal('0'))
    fee_currency = models.CharField(max_length=10, default='FBU')
    
    # Pour les swaps impliquant FBU (géré en interne)
    is_fbu_swap = models.BooleanField(default=False)
    
    # Pour les swaps blockchain (BTC↔ETH, etc.)
    blockchain_txid = models.CharField(max_length=64, blank=True, null=True)
    
    status = models.CharField(max_length=10, choices=Transaction.STATUS_CHOICES, default='PENDING')
    
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['user', 'status', '-created_at']),
            models.Index(fields=['from_currency', 'to_currency']),
        ]
    
    def __str__(self):
        return f"Swap {self.from_amount} {self.from_currency} -> {self.to_amount} {self.to_currency}"

class TransactionInput(models.Model):
    """Entrées d'une transaction Bitcoin (UTXO utilisés)"""
    transaction = models.ForeignKey(Transaction, on_delete=models.CASCADE, related_name='inputs')
    utxo_txid = models.CharField(max_length=64)
    utxo_vout = models.IntegerField()
    amount = models.DecimalField(max_digits=18, decimal_places=8)
    script_sig = models.TextField()
    
    def __str__(self):
        return f"Input {self.utxo_txid}:{self.utxo_vout}"

class TransactionOutput(models.Model):
    """Sorties d'une transaction Bitcoin"""
    transaction = models.ForeignKey(Transaction, on_delete=models.CASCADE, related_name='outputs')
    vout = models.IntegerField()
    amount = models.DecimalField(max_digits=18, decimal_places=8)
    address = models.CharField(max_length=255)
    script_pubkey = models.TextField()
    
    def __str__(self):
        return f"Output {self.vout}: {self.amount} to {self.address}"