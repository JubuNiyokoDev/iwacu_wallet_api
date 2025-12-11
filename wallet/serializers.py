from rest_framework import serializers
from .models import Wallet, UTXO, ExchangeRate, Invoice
from core.services.blockchain_service import BlockchainService
from decimal import Decimal
import logging

# Import Decimal at module level for use in serializers

logger = logging.getLogger(__name__)

class WalletSerializer(serializers.ModelSerializer):
    balance_formatted = serializers.SerializerMethodField()
    available_balance = serializers.SerializerMethodField()
    pending_amount = serializers.SerializerMethodField()
    
    class Meta:
        model = Wallet
        fields = ('id', 'currency', 'address', 'balance', 'available_balance', 'pending_amount', 'balance_formatted', 'network', 'is_active', 'created_at')
        read_only_fields = ('id', 'address', 'balance', 'available_balance', 'pending_amount', 'network', 'created_at')
    
    def get_balance_formatted(self, obj):
        # Utiliser le solde disponible pour l'affichage
        available = obj.get_available_balance()
        if obj.currency in ['BTC', 'BCT']:
            return f"{available:.8f} {obj.currency}"
        elif obj.currency == 'SATS':
            # Afficher en SATS (nombre entier)
            return f"{int(available):,} SATS"
        elif obj.currency == 'FBU':
            return f"{available:,.0f} FBU"
        else:
            return f"{available:.6f} {obj.currency}"
    
    def get_available_balance(self, obj):
        """Solde disponible (balance - pending)"""
        return str(obj.get_available_balance())
    
    def get_pending_amount(self, obj):
        """Montant total en attente (SEND PENDING)"""
        from transactions.models import Transaction
        from django.db.models import Sum
        
        pending = Transaction.objects.filter(
            from_wallet=obj,
            transaction_type='SEND',
            status='PENDING'
        ).aggregate(
            total_amount=Sum('amount'),
            total_fee=Sum('fee')
        )
        
        total = (pending['total_amount'] or Decimal('0')) + (pending['total_fee'] or Decimal('0'))
        return str(total)

class WalletCreateSerializer(serializers.Serializer):
    currency = serializers.CharField(max_length=10)
    
    def validate_currency(self, value):
        # Vérifier si la devise est supportée dynamiquement
        try:
            supported_cryptos = BlockchainService.get_supported_cryptocurrencies()
            supported_symbols = [crypto['symbol'] for crypto in supported_cryptos]
            
            print(f"DEBUG: Validating currency {value}")
            print(f"DEBUG: Supported symbols: {supported_symbols}")
            
            if value not in supported_symbols:
                raise serializers.ValidationError(f"Devise {value} ntiyemewe. Supported: {supported_symbols}")
            
            # Vérifier si l'utilisateur a déjà un wallet pour cette devise
            user = self.context['request'].user
            if Wallet.objects.filter(user=user, currency=value, is_active=True).exists():
                raise serializers.ValidationError(f"Usanzwe ufise wallet ya {value}")
            
            return value
        except Exception as e:
            print(f"DEBUG: Error in validate_currency: {e}")
            raise serializers.ValidationError(f"Erreur validation: {str(e)}")

class UTXOSerializer(serializers.ModelSerializer):
    class Meta:
        model = UTXO
        fields = ('id', 'txid', 'vout', 'amount', 'is_spent', 'block_height', 'created_at')

class ExchangeRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExchangeRate
        fields = ('from_currency', 'to_currency', 'rate', 'timestamp')

class WalletBalanceSerializer(serializers.Serializer):
    """Pour afficher le solde total de l'utilisateur - dynamique"""
    def to_representation(self, instance):
        # Calculer les totaux dynamiquement pour toutes les devises
        result = {}
        
        # Grouper par devise
        for currency, total in instance.items():
            if currency.startswith('total_'):
                currency_code = currency.replace('total_', '').upper()
                result[currency] = total
        
        return result

class InvoiceSerializer(serializers.ModelSerializer):
    wallet_address = serializers.CharField(source='wallet.address', read_only=True)
    wallet_currency = serializers.CharField(source='wallet.currency', read_only=True)
    is_expired = serializers.SerializerMethodField()
    
    class Meta:
        model = Invoice
        fields = (
            'id', 'wallet', 'wallet_address', 'wallet_currency', 'amount', 'currency',
            'label', 'message', 'bip21_uri', 'status', 'transaction',
            'expires_at', 'created_at', 'updated_at', 'paid_at', 'is_expired'
        )
        read_only_fields = ('id', 'bip21_uri', 'status', 'transaction', 'paid_at', 'created_at', 'updated_at')
    
    def get_is_expired(self, obj):
        return obj.is_expired()

class InvoiceCreateSerializer(serializers.Serializer):
    wallet_id = serializers.UUIDField()
    amount = serializers.DecimalField(max_digits=18, decimal_places=8)
    label = serializers.CharField(max_length=255, required=False, allow_blank=True)
    message = serializers.CharField(required=False, allow_blank=True)
    expires_in_hours = serializers.IntegerField(required=False, default=24)
    
    def validate_wallet_id(self, value):
        user = self.context['request'].user
        try:
            wallet = Wallet.objects.get(id=value, user=user, is_active=True)
            return value
        except Wallet.DoesNotExist:
            raise serializers.ValidationError("Wallet ntabwo ihari cyangwa ntiyawe")
    
    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amafaranga agomba kuba hejuru ya 0")
        return value
    
class SendCryptoSerializer(serializers.Serializer):
    recipient = serializers.CharField(max_length=255, help_text="Adresse, Invoice ID, ou @username")
    amount = serializers.DecimalField(
        max_digits=18, 
        decimal_places=8, 
        coerce_to_string=False,
        min_value=Decimal('0.00000001'),
        required=False,  # Optionnel si invoice fourni
        error_messages={
            'min_value': 'Montant trop petit. Minimum: 0.00000001'
        }
    )
    currency = serializers.CharField(max_length=10)
    memo = serializers.CharField(required=False, allow_blank=True, default='')
    
    # Champs legacy pour compatibilité
    to_address = serializers.CharField(max_length=255, required=False, write_only=True)
    
    def validate_currency(self, value):
        # Vérifier si la devise est supportée
        supported_cryptos = BlockchainService.get_supported_cryptocurrencies()
        supported_symbols = [crypto['symbol'] for crypto in supported_cryptos]
        
        if value not in supported_symbols:
            raise serializers.ValidationError(f"Devise {value} ntiyemewe")
        
        return value
    
    def validate(self, attrs):
        # Support legacy: si to_address fourni, l'utiliser comme recipient
        if 'to_address' in attrs and not attrs.get('recipient'):
            attrs['recipient'] = attrs['to_address']
        
        if not attrs.get('recipient'):
            raise serializers.ValidationError({
                'recipient': 'Recipient (adresse/invoice/username) ni ngombwa'
            })
        
        return attrs
    
    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amafaranga agomba kuba menshi ya zeru")
        return value
    
    def validate_to_address(self, value):
        # Validation basique d'adresse crypto
        if not value or len(value.strip()) == 0:
            raise serializers.ValidationError("Aderesi irakenewe")
        
        # Validation plus flexible pour différents types d'adresses
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Aderesi ntikwiye - ni ngufi cyane")
        
        return value