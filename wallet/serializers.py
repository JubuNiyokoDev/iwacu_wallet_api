from rest_framework import serializers
from .models import Wallet, UTXO, ExchangeRate
from decimal import Decimal

class WalletSerializer(serializers.ModelSerializer):
    balance_formatted = serializers.SerializerMethodField()
    
    class Meta:
        model = Wallet
        fields = ('id', 'currency', 'address', 'balance', 'balance_formatted', 'is_active', 'created_at')
        read_only_fields = ('id', 'address', 'balance', 'created_at')
    
    def get_balance_formatted(self, obj):
        if obj.currency == 'BCT':
            return f"{obj.balance:.8f} BCT"
        elif obj.currency == 'FBU':
            return f"{obj.balance:,.0f} FBU"
        else:
            return f"{obj.balance:.2f} {obj.currency}"

class WalletCreateSerializer(serializers.Serializer):
    currency = serializers.ChoiceField(choices=Wallet.CURRENCY_CHOICES)
    
    def validate_currency(self, value):
        user = self.context['request'].user
        if Wallet.objects.filter(user=user, currency=value).exists():
            currency_names = {
                'BCT': 'Bitcoin Testnet',
                'FBU': 'Franc Burundais',
                'USDT': 'USDT Testnet'
            }
            raise serializers.ValidationError(f"Usanzwe ufise wallet ya {currency_names.get(value, value)}")
        return value

class UTXOSerializer(serializers.ModelSerializer):
    class Meta:
        model = UTXO
        fields = ('id', 'txid', 'vout', 'amount', 'is_spent', 'block_height', 'created_at')

class ExchangeRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExchangeRate
        fields = ('from_currency', 'to_currency', 'rate', 'timestamp')

class WalletBalanceSerializer(serializers.Serializer):
    """Pour afficher le solde total de l'utilisateur"""
    total_bct = serializers.DecimalField(max_digits=18, decimal_places=8)
    total_fbu = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_usdt = serializers.DecimalField(max_digits=18, decimal_places=2)
    
class SendCryptoSerializer(serializers.Serializer):
    to_address = serializers.CharField(max_length=255)
    amount = serializers.DecimalField(max_digits=18, decimal_places=8)
    currency = serializers.ChoiceField(choices=['BCT', 'USDT'])
    memo = serializers.CharField(required=False, allow_blank=True)
    
    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amafaranga agomba kuba menshi ya zeru")
        return value
    
    def validate_to_address(self, value):
        # Validation basique d'adresse Bitcoin/crypto
        if len(value) < 26 or len(value) > 62:
            raise serializers.ValidationError("Aderesi ntikwiye")
        return value