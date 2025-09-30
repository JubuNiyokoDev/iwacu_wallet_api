from django.contrib import admin
from .models import Transaction, Exchange, TransactionInput, TransactionOutput

@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('user', 'transaction_type', 'currency', 'amount', 'status', 'created_at')
    list_filter = ('transaction_type', 'currency', 'status', 'created_at')
    search_fields = ('user__email', 'txid', 'from_address', 'to_address')
    readonly_fields = ('id', 'created_at', 'updated_at')
    
    fieldsets = (
        ('Informations générales', {
            'fields': ('user', 'transaction_type', 'status', 'amount', 'currency', 'fee')
        }),
        ('Adresses', {
            'fields': ('from_address', 'to_address', 'from_wallet', 'to_wallet')
        }),
        ('Blockchain', {
            'fields': ('txid', 'block_height', 'confirmations'),
            'classes': ('collapse',)
        }),
        ('Métadonnées', {
            'fields': ('memo', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

@admin.register(Exchange)
class ExchangeAdmin(admin.ModelAdmin):
    list_display = ('user', 'from_wallet', 'to_wallet', 'from_amount', 'to_amount', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('user__email',)
    readonly_fields = ('created_at', 'completed_at')

@admin.register(TransactionInput)
class TransactionInputAdmin(admin.ModelAdmin):
    list_display = ('transaction', 'utxo_txid', 'utxo_vout', 'amount')
    search_fields = ('transaction__txid', 'utxo_txid')

@admin.register(TransactionOutput)
class TransactionOutputAdmin(admin.ModelAdmin):
    list_display = ('transaction', 'vout', 'address', 'amount')
    search_fields = ('transaction__txid', 'address')