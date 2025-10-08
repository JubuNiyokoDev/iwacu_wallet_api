from rest_framework import serializers
from .models import Wallet, UTXO, ExchangeRate
from core.services.blockchain_service import BlockchainService
from decimal import Decimal
import logging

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
    
class SendCryptoSerializer(serializers.Serializer):
    to_address = serializers.CharField(max_length=255)
    amount = serializers.DecimalField(max_digits=18, decimal_places=8, coerce_to_string=False)
    currency = serializers.CharField(max_length=10)
    memo = serializers.CharField(required=False, allow_blank=True, default='')
    
    def validate_currency(self, value):
        # Vérifier si la devise est supportée
        supported_cryptos = BlockchainService.get_supported_cryptocurrencies()
        supported_symbols = [crypto['symbol'] for crypto in supported_cryptos]
        
        if value not in supported_symbols:
            raise serializers.ValidationError(f"Devise {value} ntiyemewe")
        
        return value
    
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