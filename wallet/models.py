from django.db import models
from django.contrib.auth import get_user_model
import uuid
from decimal import Decimal

User = get_user_model()

class Wallet(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wallets')
    currency = models.CharField(max_length=10)  # Dynamic - no choices constraint
    address = models.CharField(max_length=255, unique=True)
    private_key_encrypted = models.TextField(blank=True)
    public_key = models.TextField(blank=True)
    network = models.CharField(max_length=20, default='mainnet')  # testnet/mainnet
    balance = models.DecimalField(max_digits=18, decimal_places=8, default=Decimal('0'))
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['user', 'currency']
        indexes = [
            models.Index(fields=['user', 'currency', 'is_active']),
            models.Index(fields=['currency', 'network']),
        ]
    
    def __str__(self):
        return f"{self.user.email} - {self.currency} Wallet"

class UTXO(models.Model):
    """Unspent Transaction Output - pour gérer les entrées Bitcoin"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='utxos')
    txid = models.CharField(max_length=64)  # Transaction ID
    vout = models.IntegerField()  # Output index
    amount = models.DecimalField(max_digits=18, decimal_places=8)
    script_pubkey = models.TextField()
    is_spent = models.BooleanField(default=False)
    spent_in_tx = models.CharField(max_length=64, blank=True, null=True)
    block_height = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['txid', 'vout']
    
    def __str__(self):
        return f"UTXO {self.txid}:{self.vout} - {self.amount} BCT"

class ExchangeRate(models.Model):
    """Taux de change entre les devises"""
    from_currency = models.CharField(max_length=10)
    to_currency = models.CharField(max_length=10)
    rate = models.DecimalField(max_digits=18, decimal_places=8)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['from_currency', 'to_currency']
    
    def __str__(self):
        return f"{self.from_currency}/{self.to_currency}: {self.rate}"