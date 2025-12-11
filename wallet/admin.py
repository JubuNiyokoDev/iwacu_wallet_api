from django.contrib import admin
from .models import Wallet, UTXO, ExchangeRate, Invoice, LiquidityPool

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

@admin.register(LiquidityPool)
class LiquidityPoolAdmin(admin.ModelAdmin):
    list_display = ('currency', 'balance', 'reserved_balance', 'get_available_balance', 'total_swaps_in', 'total_swaps_out', 'updated_at')
    list_filter = ('currency', 'created_at')
    readonly_fields = ('id', 'total_swaps_in', 'total_swaps_out', 'created_at', 'updated_at')
    
    fieldsets = (
        ('Informations générales', {
            'fields': ('currency', 'balance', 'reserved_balance')
        }),
        ('Statistiques', {
            'fields': ('total_swaps_in', 'total_swaps_out')
        }),
        ('Dates', {
            'fields': ('created_at', 'updated_at')
        }),
    )
    
    def get_available_balance(self, obj):
        return obj.get_available_balance()
    get_available_balance.short_description = 'Balance Disponible'

@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'wallet', 'amount', 'currency', 'status', 'created_at', 'expires_at')
    list_filter = ('status', 'currency', 'created_at', 'expires_at')
    search_fields = ('user__email', 'wallet__address', 'label', 'message')
    readonly_fields = ('id', 'bip21_uri', 'created_at', 'updated_at', 'paid_at')
    
    fieldsets = (
        ('Informations générales', {
            'fields': ('user', 'wallet', 'amount', 'currency', 'status')
        }),
        ('Détails BIP21', {
            'fields': ('label', 'message', 'bip21_uri')
        }),
        ('Transaction', {
            'fields': ('transaction',)
        }),
        ('Dates', {
            'fields': ('expires_at', 'created_at', 'updated_at', 'paid_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_readonly_fields(self, request, obj=None):
        if obj and obj.status in ['PAID', 'CANCELLED', 'EXPIRED']:
            return self.readonly_fields + ('user', 'wallet', 'amount', 'currency', 'label', 'message', 'expires_at')
        return self.readonly_fields