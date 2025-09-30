from django.contrib import admin
from .models import Wallet, UTXO, ExchangeRate

@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ('user', 'currency', 'address', 'balance', 'is_active', 'created_at')
    list_filter = ('currency', 'is_active', 'created_at')
    search_fields = ('user__email', 'address')
    readonly_fields = ('id', 'address', 'public_key', 'created_at', 'updated_at')
    
    fieldsets = (
        ('Informations générales', {
            'fields': ('user', 'currency', 'address', 'balance', 'is_active')
        }),
        ('Clés cryptographiques', {
            'fields': ('public_key', 'private_key_encrypted'),
            'classes': ('collapse',)
        }),
        ('Métadonnées', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

@admin.register(UTXO)
class UTXOAdmin(admin.ModelAdmin):
    list_display = ('wallet', 'txid', 'vout', 'amount', 'is_spent', 'block_height', 'created_at')
    list_filter = ('is_spent', 'wallet__currency', 'created_at')
    search_fields = ('txid', 'wallet__address', 'wallet__user__email')
    readonly_fields = ('created_at',)

@admin.register(ExchangeRate)
class ExchangeRateAdmin(admin.ModelAdmin):
    list_display = ('from_currency', 'to_currency', 'rate', 'timestamp')
    list_filter = ('from_currency', 'to_currency', 'timestamp')
    ordering = ('-timestamp',)