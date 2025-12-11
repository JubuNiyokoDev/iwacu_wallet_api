from django.urls import path
from . import views

urlpatterns = [
    path('', views.TransactionListView.as_view(), name='transaction_list'),
    path('recent/', views.recent_transactions, name='recent_transactions'),
    path('stats/', views.transaction_stats, name='transaction_stats'),
    path('exchange/', views.create_exchange, name='create_exchange'),
    path('exchange/history/', views.exchange_history, name='exchange_history'),
    path('exchange-history/', views.exchange_history, name='exchange_history_alt'),
    path('swap-quote/', views.get_swap_quote, name='swap_quote'),
    path('pool-status/', views.pool_status, name='pool_status'),
    path('<uuid:pk>/', views.TransactionDetailView.as_view(), name='transaction_detail'),
    path('<uuid:transaction_id>/cancel/', views.cancel_transaction, name='cancel_transaction'),
    path('check-status/<str:txid>/', views.check_transaction_status, name='check_transaction_status'),
]