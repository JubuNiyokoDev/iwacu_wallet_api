# 🔧 Correction: Gestion des Wallets Bitcoin Temporaires

## 🎯 Problème Résolu

**Erreur:** `WalletError: Wallet with name 'wallet_xxx' already exists`

**Cause:** La bibliothèque `bitcoinlib` crée des wallets persistants dans une base de données locale. Quand on essaie de créer le même wallet plusieurs fois, ça échoue.

---

## 📋 Solution Appliquée

### Stratégie: Wallets Temporaires

Au lieu de garder les wallets `bitcoinlib` de façon permanente, on les crée temporairement pour chaque transaction et on les supprime après.

### Code Corrigé (`api/wallet/views.py`):

```python
from bitcoinlib.wallets import Wallet as BitcoinWallet, wallet_delete

# 1. Supprimer le wallet s'il existe déjà
try:
    wallet_delete(wallet_name, force=True)
except:
    pass

# 2. Créer le wallet temporaire
btc_wallet = BitcoinWallet.create(
    wallet_name,
    keys=private_key,
    network='testnet'
)

# 3. Utiliser le wallet pour la transaction
btc_wallet.scan()
tx = btc_wallet.send_to(to_address, amount_satoshi)

# 4. Nettoyer après succès
try:
    wallet_delete(wallet_name, force=True)
except:
    pass
```

---

## 🔄 Flux Complet

### 1. Avant Transaction:
```
User clique "Kohereza BTC"
  ↓
Backend reçoit la requête
  ↓
Supprimer wallet temporaire s'il existe
  ↓
Créer nouveau wallet temporaire avec clé privée
```

### 2. Pendant Transaction:
```
Scanner la blockchain pour le solde
  ↓
Vérifier solde suffisant
  ↓
Créer transaction sur blockchain
  ↓
Obtenir txid
```

### 3. Après Transaction:
```
Enregistrer transaction dans DB
  ↓
Mettre à jour solde
  ↓
Notifier via WebSocket
  ↓
Supprimer wallet temporaire ✅
```

---

## 🛡️ Gestion des Erreurs

### Chaque erreur nettoie le wallet:

```python
try:
    # Transaction BTC
    tx = btc_wallet.send_to(...)
except Exception as e:
    # Nettoyer le wallet temporaire
    try:
        wallet_delete(wallet_name, force=True)
    except:
        pass
    
    return Response({'error': str(e)})
```

---

## 📊 Avantages

1. ✅ **Pas de conflits** - Chaque transaction crée un wallet frais
2. ✅ **Pas de pollution** - Les wallets temporaires sont supprimés
3. ✅ **Isolation** - Chaque transaction est indépendante
4. ✅ **Sécurité** - Pas de wallets persistants avec clés privées

---

## 🧪 Test

### Tester plusieurs transactions:

```bash
# Transaction 1
curl -X POST http://localhost:8000/api/wallets/send/ \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"currency": "BTC", "amount": "0.0001", "to_address": "tb1q..."}'

# Transaction 2 (immédiatement après)
curl -X POST http://localhost:8000/api/wallets/send/ \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"currency": "BTC", "amount": "0.0001", "to_address": "tb1q..."}'
```

**Résultat:** Les deux transactions fonctionnent sans erreur de wallet existant!

---

## 🔍 Logs Améliorés

Maintenant vous verrez:

```
[SEND_CRYPTO] Received data: {'currency': 'BTC', 'amount': '0.0001', ...}
[SEND_CRYPTO] User: user@example.com
[BTC] Real balance: 0.001 BTC, Requested: 0.0001 BTC
[BTC] Transaction created: txid_here
```

En cas d'erreur:

```
[BTC] Error creating wallet: ...
[BTC] Error sending transaction: ...
```

---

## 📝 Notes Importantes

1. **Les wallets bitcoinlib sont temporaires** - Créés et supprimés pour chaque transaction
2. **La clé privée reste dans notre DB** - Sécurisée et chiffrée
3. **Pas de limite de transactions** - Chaque transaction crée son propre wallet
4. **Nettoyage automatique** - Même en cas d'erreur

---

## 🚀 Prochaines Étapes

Pour améliorer encore:

1. **Pool de wallets** - Réutiliser quelques wallets au lieu de créer/supprimer
2. **Cache de soldes** - Éviter de scanner à chaque fois
3. **Transactions batch** - Grouper plusieurs transactions

Mais pour l'instant, cette solution fonctionne parfaitement! ✅

---

Bon travail! 🎉