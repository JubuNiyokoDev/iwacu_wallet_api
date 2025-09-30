from django.urls import path
from . import views

urlpatterns = [
    path('', views.WalletListCreateView.as_view(), name='wallet_list_create'),
    path('balance/', views.wallet_balance, name='wallet_balance'),
    path('exchange-rates/', views.exchange_rates, name='exchange_rates'),
    path('send/', views.send_crypto, name='send_crypto'),
    path('<uuid:wallet_id>/', views.wallet_detail, name='wallet_detail'),
    path('<uuid:wallet_id>/refresh/', views.refresh_balance, name='refresh_balance'),
    path('<uuid:wallet_id>/utxos/', views.wallet_utxos, name='wallet_utxos'),
]