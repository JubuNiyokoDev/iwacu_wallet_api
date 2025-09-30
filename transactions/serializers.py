from rest_framework import serializers
from .models import Transaction, Exchange, TransactionInput, TransactionOutput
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
            'EXCHANGE': 'Guhindura'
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
    from_currency = serializers.ChoiceField(choices=['BCT', 'FBU', 'USDT'])
    to_currency = serializers.ChoiceField(choices=['BCT', 'FBU', 'USDT'])
    amount = serializers.DecimalField(max_digits=18, decimal_places=8)
    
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