from django.urls import path
from . import views, crypto_views

urlpatterns = [
    path('', views.WalletListCreateView.as_view(), name='wallet_list_create'),
    path('balance/', views.wallet_balance, name='wallet_balance'),
    path('exchange-rates/', views.exchange_rates, name='exchange_rates'),
    path('send/', views.send_crypto, name='send_crypto'),
    
    # Endpoints pour les données de prix en temps réel
    path('crypto-prices/', crypto_views.crypto_prices, name='crypto_prices'),
    path('crypto-prices/<str:currency>/', crypto_views.crypto_price, name='crypto_price'),
    path('price-history/<str:currency>/', crypto_views.price_history, name='price_history'),
    path('market-data/', crypto_views.market_data, name='market_data'),
    
    # Endpoints pour les fees et transactions dynamiques
    path('network-fees/<str:currency>/', crypto_views.network_fees, name='network_fees'),
    path('transaction-limits/<str:currency>/', crypto_views.transaction_limits, name='transaction_limits'),
    path('prepare-transaction/', crypto_views.prepare_transaction, name='prepare_transaction'),
    
    # Endpoints pour l'historique des transactions
    path('transactions/', views.transaction_history, name='transaction_history'),
    path('transactions/<uuid:transaction_id>/', views.transaction_detail, name='transaction_detail'),
    path('transactions/recent/', views.recent_transactions, name='recent_transactions'),
    
    # Endpoints pour la synchronisation blockchain
    path('sync-blockchain-balances/', views.sync_blockchain_balances_endpoint, name='sync_blockchain_balances'),
    path('real-balance/<str:address>/', views.get_real_balance, name='get_real_balance'),
    
    # Endpoints pour les invoices BIP21 (AVANT les routes avec UUID pour éviter les conflits)
    path('invoices/', views.list_invoices, name='list_invoices'),
    path('invoices/create/', views.create_invoice, name='create_invoice'),
    path('invoices/<uuid:invoice_id>/', views.invoice_detail, name='invoice_detail'),
    path('invoices/<uuid:invoice_id>/cancel/', views.cancel_invoice, name='cancel_invoice'),
    path('parse-recipient/', views.parse_recipient_endpoint, name='parse_recipient'),
    path('parse-bip21/', views.parse_bip21_uri, name='parse_bip21_uri'),
    
    # Routes avec UUID wallet_id (DOIVENT ÊTRE À LA FIN)
    path('<uuid:wallet_id>/', views.wallet_detail, name='wallet_detail'),
    path('<uuid:wallet_id>/refresh/', views.refresh_balance, name='refresh_balance'),
    path('<uuid:wallet_id>/utxos/', views.wallet_utxos, name='wallet_utxos'),
]