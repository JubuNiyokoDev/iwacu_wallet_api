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
    
    def get_available_balance(self):
        """
        Calcule le solde disponible en tenant compte des transactions PENDING sortantes.
        Le solde blockchain (self.balance) moins les montants en attente d'envoi.
        """
        from transactions.models import Transaction
        from django.db.models import Sum
        
        # Montant total des transactions SEND en attente
        pending_sends = Transaction.objects.filter(
            from_wallet=self,
            transaction_type='SEND',
            status='PENDING'
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        
        # Frais des transactions SEND en attente
        pending_fees = Transaction.objects.filter(
            from_wallet=self,
            transaction_type='SEND',
            status='PENDING'
        ).aggregate(total=Sum('fee'))['total'] or Decimal('0')
        
        # Solde disponible = solde blockchain - (montants + frais en attente)
        available = self.balance - pending_sends - pending_fees
        
        return max(available, Decimal('0'))  # Ne jamais retourner négatif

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

class LiquidityPool(models.Model):
    """Pool de liquidité pour les swaps FBU"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    currency = models.CharField(max_length=10, unique=True)
    
    # Solde du pool
    balance = models.DecimalField(max_digits=18, decimal_places=8, default=Decimal('0'))
    
    # Solde réservé (en cours de transaction)
    reserved_balance = models.DecimalField(max_digits=18, decimal_places=8, default=Decimal('0'))
    
    # Statistiques
    total_swaps_in = models.DecimalField(max_digits=18, decimal_places=8, default=Decimal('0'))
    total_swaps_out = models.DecimalField(max_digits=18, decimal_places=8, default=Decimal('0'))
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['currency']),
        ]
    
    def __str__(self):
        return f"Pool {self.currency}: {self.balance}"
    
    def get_available_balance(self):
        """Solde disponible pour les swaps"""
        return self.balance - self.reserved_balance
    
    def has_sufficient_liquidity(self, amount):
        """Vérifier si le pool a assez de liquidité"""
        return self.get_available_balance() >= amount

class Invoice(models.Model):
    """Invoice pour recevoir des paiements avec BIP21"""
    STATUS_CHOICES = [
        ('PENDING', 'En attente'),
        ('PAID', 'Payé'),
        ('EXPIRED', 'Expiré'),
        ('CANCELLED', 'Annulé'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='invoices')
    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='invoices')
    
    amount = models.DecimalField(max_digits=18, decimal_places=8)
    currency = models.CharField(max_length=10)
    
    # Informations BIP21
    label = models.CharField(max_length=255, blank=True)
    message = models.TextField(blank=True)
    
    # URI BIP21 généré
    bip21_uri = models.TextField(blank=True)
    
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    
    # Transaction associée une fois payée
    transaction = models.ForeignKey('transactions.Transaction', on_delete=models.SET_NULL, null=True, blank=True, related_name='invoice')
    
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['wallet', 'status']),
        ]
    
    def __str__(self):
        return f"Invoice {self.id} - {self.amount} {self.currency}"
    
    def generate_bip21_uri(self):
        """Génère l'URI BIP21 pour cette invoice"""
        from urllib.parse import urlencode
        
        # Format de base: bitcoin:address?amount=X&label=Y&message=Z
        base_uri = f"{self.currency.lower()}:{self.wallet.address}"
        
        params = {}
        if self.amount:
            params['amount'] = str(self.amount)
        if self.label:
            params['label'] = self.label
        if self.message:
            params['message'] = self.message
        
        if params:
            base_uri += '?' + urlencode(params)
        
        self.bip21_uri = base_uri
        self.save(update_fields=['bip21_uri'])
        return base_uri
    
    def mark_as_paid(self, transaction):
        """Marquer l'invoice comme payée"""
        from django.utils import timezone
        self.status = 'PAID'
        self.transaction = transaction
        self.paid_at = timezone.now()
        self.save(update_fields=['status', 'transaction', 'paid_at'])
    
    def is_expired(self):
        """Vérifier si l'invoice a expiré"""
        from django.utils import timezone
        if self.expires_at and timezone.now() > self.expires_at:
            return True
        return False