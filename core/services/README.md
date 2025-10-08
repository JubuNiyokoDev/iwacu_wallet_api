# 📚 Architecture des Services - IwacuWallet

## 🎯 Vue d'Ensemble

Les services sont organisés par responsabilité unique (Single Responsibility Principle). Chaque service a un rôle clair et bien défini.

---

## 📦 Services Disponibles

### 1. **YadioService** (84 lignes)
**Responsabilité** : Intégration avec l'API Yadio pour les taux de change en temps réel

**Méthodes principales** :
- `get_latest_rates(base_currency)` - Récupérer tous les taux pour une devise de base
- `get_specific_rate(quote, base)` - Taux spécifique entre deux devises
- `convert_currency(amount, from, to)` - Convertir un montant
- `get_today_rates(currency, hours)` - Historique des taux

**Utilisation** :
```python
from core.services.yadio_service import YadioService

# Obtenir les taux USD
rates = YadioService.get_latest_rates("USD")
btc_price = rates.get('BTC')

# Convertir des devises
result = YadioService.convert_currency(100, 'USD', 'BTC')
```

**Dépendances** : Aucune (service de base)

---

### 2. **ExchangeService** (48 lignes)
**Responsabilité** : Logique métier pour les conversions de devises

**Méthodes principales** :
- `get_exchange_rate(from_currency, to_currency)` - Calculer le taux de change
- `_get_currency_usd_rate(currency, usd_rates)` - Taux USD pour une devise
- `_get_fallback_rate(from, to)` - Taux de secours si API indisponible

**Utilisation** :
```python
from core.services.exchange_service import ExchangeService

service = ExchangeService()
rate = service.get_exchange_rate('BTC', 'FBU')
```

**Dépendances** : YadioService

---

### 3. **BlockchainService** (632 lignes)
**Responsabilité** : Gestion des cryptomonnaies et création de wallets

**Méthodes principales** :

#### Cryptomonnaies
- `get_supported_cryptocurrencies()` - Liste des cryptos supportées avec logos et prix
- `_get_coingecko_market_data(ids)` - Données de marché CoinGecko

#### Création de Wallets
- `create_wallet_address(currency, user_id)` - Créer une adresse wallet
- `_create_bitcoin_testnet_wallet(user_id)` - Wallet BTC testnet
- `_create_ethereum_testnet_wallet(user_id)` - Wallet ETH testnet
- `_create_fbu_wallet(user_id)` - Wallet FBU
- `_create_token_wallet(currency, user_id)` - Wallet pour tokens

#### Frais et Limites
- `get_network_fees(currency)` - Frais réseau (low/standard/high)
- `get_minimum_amount(currency)` - Montant minimum pour transaction
- `get_maximum_amount(currency, balance)` - Montant maximum envoyable

#### Préparation de Transactions
- `prepare_transaction(currency, from, to, amount, fee_level)` - Préparer une transaction
- `_prepare_bitcoin_transaction(...)` - Préparer transaction BTC avec UTXOs
- `_get_bitcoin_utxos(address)` - Récupérer les UTXOs disponibles
- `_select_utxos(utxos, target_amount)` - Sélectionner les UTXOs nécessaires

**Utilisation** :
```python
from core.services.blockchain_service import BlockchainService

# Obtenir les cryptos supportées
cryptos = BlockchainService.get_supported_cryptocurrencies()

# Créer un wallet
wallet_data = BlockchainService.create_wallet_address('BTC', user_id=1)

# Préparer une transaction
tx_data = BlockchainService.prepare_transaction(
    currency='BTC',
    from_address='tb1q...',
    to_address='tb1q...',
    amount=0.001,
    fee_level='standard'
)
```

**Dépendances** : YadioService

---

### 4. **BlockchainSyncService** (138 lignes)
**Responsabilité** : Synchronisation des soldes depuis la blockchain

**Méthodes principales** :
- `get_real_btc_balance(address)` - Solde BTC réel depuis BlockCypher/Blockstream
- `get_real_eth_balance(address)` - Solde ETH réel depuis Etherscan
- `get_btc_utxos(address)` - Récupérer les UTXOs BTC
- `sync_wallet_balance(wallet)` - Synchroniser le solde d'un wallet
- `sync_btc_utxos(wallet)` - Synchroniser les UTXOs d'un wallet BTC
- `sync_all_wallets()` - Synchroniser tous les wallets actifs

**Utilisation** :
```python
from core.services.blockchain_sync_service import BlockchainSyncService

# Obtenir le solde réel
balance = BlockchainSyncService.get_real_btc_balance('tb1q...')

# Synchroniser un wallet
success = BlockchainSyncService.sync_wallet_balance(wallet)

# Synchroniser tous les wallets (appelé par Celery)
BlockchainSyncService.sync_all_wallets()
```

**Dépendances** : Aucune (accès direct aux APIs blockchain)

---

### 5. **BTCTransactionService** (164 lignes)
**Responsabilité** : Envoi de vraies transactions Bitcoin à la blockchain

**Méthodes principales** :
- `send_btc_transaction(from, to, amount, private_key)` - Envoyer une transaction BTC réelle
- `_create_transaction_skeleton(from, to, amount)` - Créer le squelette via BlockCypher
- `_sign_transaction(skeleton, private_key)` - Signer avec bitcoinlib
- `_broadcast_transaction(signed_tx)` - Broadcaster à la blockchain
- `estimate_fee(from, to, amount)` - Estimer les frais de transaction

**Utilisation** :
```python
from core.services.btc_transaction_service import BTCTransactionService

# Envoyer une transaction
success, txid, error = BTCTransactionService.send_btc_transaction(
    from_address='tb1q...',
    to_address='tb1q...',
    amount_btc=Decimal('0.001'),
    private_key_hex='abc123...'
)

if success:
    print(f"Transaction envoyée: {txid}")
else:
    print(f"Erreur: {error}")
```

**Dépendances** : bitcoinlib (pour signature), BlockCypher API

---

## 🔄 Flux de Données

### Création d'un Wallet
```
User Request
    ↓
WalletView.create()
    ↓
BlockchainService.create_wallet_address(currency, user_id)
    ↓
    ├─ BTC → _create_bitcoin_testnet_wallet()
    ├─ ETH → _create_ethereum_testnet_wallet()
    └─ FBU → _create_fbu_wallet()
    ↓
Wallet créé avec adresse + clé privée
```

### Envoi de Crypto (BTC)
```
User Request
    ↓
WalletView.send_crypto()
    ↓
BlockchainSyncService.get_real_btc_balance(address)
    ↓
BTCTransactionService.estimate_fee(from, to, amount)
    ↓
Vérification: balance >= amount + fee
    ↓
BTCTransactionService.send_btc_transaction(...)
    ├─ _create_transaction_skeleton() → BlockCypher API
    ├─ _sign_transaction() → bitcoinlib
    └─ _broadcast_transaction() → BlockCypher API
    ↓
Transaction créée dans DB (status=PENDING, txid=real_hash)
    ↓
Celery: check_pending_transactions() (toutes les 30s)
    ↓
BlockCypher API: vérifier confirmations
    ↓
Si confirmations >= 1:
    ├─ Transaction.status = CONFIRMED
    └─ BlockchainSyncService.sync_wallet_balance()
```

### Synchronisation des Soldes
```
Celery Beat (toutes les 2 minutes)
    ↓
sync_all_blockchain_balances()
    ↓
BlockchainSyncService.sync_all_wallets()
    ↓
Pour chaque wallet BTC/ETH:
    ├─ get_real_btc_balance(address) → BlockCypher/Blockstream
    ├─ get_real_eth_balance(address) → Etherscan
    └─ wallet.balance = real_balance
    ↓
Soldes mis à jour dans DB
```

### Calcul du Solde Disponible
```
Frontend demande le solde
    ↓
WalletSerializer.get_available_balance()
    ↓
Wallet.get_available_balance()
    ↓
    balance (blockchain)
    - pending_sends (transactions SEND PENDING)
    - pending_fees (frais des transactions PENDING)
    ↓
available_balance retourné au frontend
```

---

## 🎨 Principes de Design

### 1. **Single Responsibility Principle**
Chaque service a une seule responsabilité claire :
- YadioService → API Yadio
- ExchangeService → Conversions
- BlockchainService → Wallets et préparation
- BlockchainSyncService → Synchronisation
- BTCTransactionService → Envoi de transactions

### 2. **Dependency Inversion**
Les services de haut niveau dépendent des abstractions, pas des détails :
- ExchangeService utilise YadioService (abstraction)
- BlockchainService utilise YadioService (abstraction)
- Les vues utilisent les services (abstraction)

### 3. **Don't Repeat Yourself (DRY)**
Pas de duplication de code :
- YadioService centralise tous les appels API Yadio
- BlockchainSyncService centralise tous les appels blockchain
- BTCTransactionService centralise l'envoi de transactions

### 4. **Separation of Concerns**
Séparation claire des préoccupations :
- **Préparation** (BlockchainService) ≠ **Envoi** (BTCTransactionService)
- **Lecture** (BlockchainSyncService) ≠ **Écriture** (BTCTransactionService)
- **Données** (YadioService) ≠ **Logique** (ExchangeService)

---

## 📊 Statistiques

| Service | Lignes | Méthodes | Dépendances | Rôle |
|---------|--------|----------|-------------|------|
| YadioService | 84 | 4 | 0 | API externe |
| ExchangeService | 48 | 3 | 1 | Logique métier |
| BlockchainService | 632 | 27 | 1 | Wallets & préparation |
| BlockchainSyncService | 138 | 6 | 0 | Synchronisation |
| BTCTransactionService | 164 | 5 | 0 | Envoi transactions |
| **TOTAL** | **1066** | **45** | - | - |

---

## ✅ Checklist de Maintenance

### Avant d'ajouter un nouveau service
- [ ] Le service a-t-il une responsabilité unique et claire ?
- [ ] Existe-t-il déjà un service qui fait cela ?
- [ ] Le service peut-il être intégré dans un service existant ?
- [ ] Le service a-t-il des dépendances minimales ?

### Avant d'ajouter une méthode
- [ ] La méthode appartient-elle à ce service ?
- [ ] La méthode existe-t-elle déjà ailleurs ?
- [ ] La méthode respecte-t-elle le principe de responsabilité unique ?
- [ ] La méthode est-elle bien documentée ?

---

## 🚀 Évolutions Futures

### Services à Ajouter (si nécessaire)
1. **ETHTransactionService** - Envoi de transactions Ethereum (quand nécessaire)
2. **NotificationService** - Notifications WebSocket/Push (si requis)
3. **AnalyticsService** - Statistiques et rapports (si requis)

### Services à NE PAS Ajouter
- ❌ **WalletService** - Déjà géré par BlockchainService
- ❌ **TransactionService** - Déjà géré par BTCTransactionService
- ❌ **BalanceService** - Déjà géré par BlockchainSyncService

---

**Date de documentation** : 8 Octobre 2025  
**Version** : 1.0  
**Mainteneur** : Équipe IwacuWallet