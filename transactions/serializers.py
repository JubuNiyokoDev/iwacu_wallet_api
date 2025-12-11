from rest_framework import serializers
from .models import Transaction, Exchange, TransactionInput, TransactionOutput, MobileMoneyTransaction, SwapTransaction
from wallet.models import Wallet

class TransactionSerializer(serializers.ModelSerializer):
    status_display = serializers.SerializerMethodField()
    type_display = serializers.SerializerMethodField()
    
    class Meta:
        model = Transaction
        fields = (
            'id', 'amount', 'currency', 'fee', 'from_address', 'to_address',
            'txid', 'confirmations', 'transaction_type', 'type_display',
            'status', 'status_display', 'memo', 'created_at', 'updated_at'
        )
    
    def get_status_display(self, obj):
        status_map = {
            'PENDING': 'Itegereje',
            'CONFIRMED': 'Yemejwe',
            'FAILED': 'Yananiwe',
            'CANCELLED': 'Yahagaritswe'
        }
        return status_map.get(obj.status, obj.status)
    
    def get_type_display(self, obj):
        type_map = {
            'SEND': 'Kohereza',
            'RECEIVE': 'Kwakira',
            'EXCHANGE': 'Guhindura',
            'DEPOSIT': 'Kwinjiza',
            'WITHDRAWAL': 'Gukuramo',
            'SWAP': 'Swap'
        }
        return type_map.get(obj.transaction_type, obj.transaction_type)

class ExchangeSerializer(serializers.ModelSerializer):
    from_currency = serializers.CharField(source='from_wallet.currency', read_only=True)
    to_currency = serializers.CharField(source='to_wallet.currency', read_only=True)
    
    class Meta:
        model = Exchange
        fields = (
            'id', 'from_currency', 'to_currency', 'from_amount', 'to_amount',
            'exchange_rate', 'status', 'created_at', 'completed_at'
        )

class CreateExchangeSerializer(serializers.Serializer):
    from_currency = serializers.CharField(max_length=10)
    to_currency = serializers.CharField(max_length=10)
    amount = serializers.DecimalField(max_digits=18, decimal_places=8, min_value=0.00000001)
    destination_address = serializers.CharField(max_length=255, required=False, allow_blank=True)
    swap_type = serializers.CharField(max_length=20, required=False, default='auto')
    
    def validate(self, attrs):
        if attrs['from_currency'] == attrs['to_currency']:
            raise serializers.ValidationError("Ntushobora guhindura ifaranga rimwe")
        
        if attrs['amount'] <= 0:
            raise serializers.ValidationError("Amafaranga agomba kuba menshi ya zeru")
        
        return attrs

class TransactionInputSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransactionInput
        fields = ('utxo_txid', 'utxo_vout', 'amount', 'script_sig')

class TransactionOutputSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransactionOutput
        fields = ('vout', 'amount', 'address', 'script_pubkey')

class TransactionDetailSerializer(serializers.ModelSerializer):
    inputs = TransactionInputSerializer(many=True, read_only=True)
    outputs = TransactionOutputSerializer(many=True, read_only=True)
    status_display = serializers.SerializerMethodField()
    type_display = serializers.SerializerMethodField()
    
    class Meta:
        model = Transaction
        fields = (
            'id', 'amount', 'currency', 'fee', 'from_address', 'to_address',
            'txid', 'block_height', 'confirmations', 'transaction_type', 'type_display',
            'status', 'status_display', 'memo', 'inputs', 'outputs',
            'created_at', 'updated_at'
        )
    
    def get_status_display(self, obj):
        status_map = {
            'PENDING': 'Itegereje',
            'CONFIRMED': 'Yemejwe',
            'FAILED': 'Yananiwe',
            'CANCELLED': 'Yahagaritswe'
        }
        return status_map.get(obj.status, obj.status)
    
    def get_type_display(self, obj):
        type_map = {
            'SEND': 'Kohereza',
            'RECEIVE': 'Kwakira',
            'EXCHANGE': 'Guhindura'
        }
        return type_map.get(obj.transaction_type, obj.transaction_type)

class MobileMoneyTransactionSerializer(serializers.ModelSerializer):
    status_display = serializers.SerializerMethodField()
    
    class Meta:
        model = MobileMoneyTransaction
        fields = (
            'id', 'provider', 'transaction_type', 'amount', 'fee',
            'phone_number', 'provider_transaction_id', 'status', 'status_display',
            'created_at', 'completed_at'
        )
        read_only_fields = ('id', 'provider_transaction_id', 'status', 'created_at', 'completed_at')
    
    def get_status_display(self, obj):
        status_map = {
            'PENDING': 'Itegereje',
            'PROCESSING': 'Irakora',
            'COMPLETED': 'Byarangiye',
            'FAILED': 'Byanze',
            'CANCELLED': 'Byahagaritswe'
        }
        return status_map.get(obj.status, obj.status)

class CreateMobileMoneyDepositSerializer(serializers.Serializer):
    provider = serializers.ChoiceField(choices=['LUMICASH', 'ECOCASH', 'MOBICASH'])
    amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=1000)
    phone_number = serializers.CharField(max_length=20)
    
    def validate_phone_number(self, value):
        # Valider le format du numéro de téléphone burundais
        if not value.startswith('+257') and not value.startswith('257'):
            if not value.startswith('6') and not value.startswith('7'):
                raise serializers.ValidationError("Numéro de téléphone invalide")
        return value

class CreateMobileMoneyWithdrawalSerializer(serializers.Serializer):
    provider = serializers.ChoiceField(choices=['LUMICASH', 'ECOCASH', 'MOBICASH'])
    amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=1000)
    phone_number = serializers.CharField(max_length=20)
    
    def validate_phone_number(self, value):
        if not value.startswith('+257') and not value.startswith('257'):
            if not value.startswith('6') and not value.startswith('7'):
                raise serializers.ValidationError("Numéro de téléphone invalide")
        return value

class SwapTransactionSerializer(serializers.ModelSerializer):
    from_currency = serializers.CharField(source='from_wallet.currency', read_only=True)
    to_currency = serializers.CharField(source='to_wallet.currency', read_only=True)
    status_display = serializers.SerializerMethodField()
    
    class Meta:
        model = SwapTransaction
        fields = (
            'id', 'from_currency', 'to_currency', 'from_amount', 'to_amount',
            'exchange_rate', 'fee', 'fee_currency', 'is_fbu_swap',
            'status', 'status_display', 'created_at', 'completed_at'
        )
    
    def get_status_display(self, obj):
        status_map = {
            'PENDING': 'Itegereje',
            'CONFIRMED': 'Yemejwe',
            'FAILED': 'Yananiwe',
            'CANCELLED': 'Yahagaritswe'
        }
        return status_map.get(obj.status, obj.status)

class CreateSwapSerializer(serializers.Serializer):
    from_currency = serializers.CharField(max_length=10)
    to_currency = serializers.CharField(max_length=10)
    from_amount = serializers.DecimalField(max_digits=18, decimal_places=8, min_value=0.00000001)
    
    def validate(self, attrs):
        if attrs['from_currency'] == attrs['to_currency']:
            raise serializers.ValidationError("Ntushobora guhindura ifaranga rimwe")
        
        if attrs['from_amount'] <= 0:
            raise serializers.ValidationError("Amafaranga agomba kuba menshi ya zeru")
        
        return attrs

class SwapQuoteSerializer(serializers.Serializer):
    """Pour obtenir un devis de swap sans l'exécuter"""
    from_currency = serializers.CharField(max_length=10)
    to_currency = serializers.CharField(max_length=10)
    from_amount = serializers.DecimalField(max_digits=18, decimal_places=8, min_value=0.00000001)