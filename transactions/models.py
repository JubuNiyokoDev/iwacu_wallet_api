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
    
    transaction_type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    
    # Métadonnées
    memo = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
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
    
    def __str__(self):
        return f"Exchange {self.from_amount} {self.from_wallet.currency} -> {self.to_amount} {self.to_wallet.currency}"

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