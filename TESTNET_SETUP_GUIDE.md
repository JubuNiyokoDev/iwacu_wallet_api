# 🚀 Guide de Configuration Testnet - IwacuWallet

## 📌 Vue d'Ensemble

IwacuWallet utilise les **testnets** pour Bitcoin et Ethereum afin de permettre des tests sans risque financier.

---

## 🔧 Configuration Actuelle

### Bitcoin (BTC)
- **Réseau:** Bitcoin Testnet 3
- **Format d'adresse:** `tb1...` (Bech32)
- **Explorer:** https://blockstream.info/testnet/
- **Faucet:** https://testnet-faucet.mempool.co/

### Ethereum (ETH)
- **Réseau:** Sepolia Testnet
- **Format d'adresse:** `0x...`
- **Explorer:** https://sepolia.etherscan.io/
- **Faucet:** https://sepoliafaucet.com/

### Franc Burundais (FBU)
- **Réseau:** Interne (pas de blockchain)
- **Format d'adresse:** `fbu_...`
- **Transactions:** Instantanées

---

## 🪙 Obtenir des Fonds Testnet

### Pour Bitcoin (BTC):

#### Option 1: Faucet Automatique (Recommandé)
```bash
# 1. Obtenir votre adresse
curl http://localhost:8000/api/wallets/ -H "Authorization: Bearer TOKEN"

# 2. Aller sur le faucet
https://testnet-faucet.mempool.co/

# 3. Coller l'adresse et cliquer "Send"

# 4. Attendre 10 minutes

# 5. Synchroniser
curl -X POST http://localhost:8000/api/wallets/sync-blockchain-balances/ \
  -H "Authorization: Bearer TOKEN"
```

#### Option 2: Faucets Alternatifs
- https://coinfaucet.eu/en/btc-testnet/
- https://bitcoinfaucet.uo1.net/
- https://testnet.help/en/btcfaucet/testnet

### Pour Ethereum (ETH):

#### Sepolia Faucet
```bash
# 1. Obtenir votre adresse ETH
curl http://localhost:8000/api/wallets/ -H "Authorization: Bearer TOKEN"

# 2. Aller sur le faucet
https://sepoliafaucet.com/

# 3. Coller l'adresse

# 4. Attendre 1-5 minutes

# 5. Synchroniser
curl -X POST http://localhost:8000/api/wallets/sync-blockchain-balances/ \
  -H "Authorization: Bearer TOKEN"
```

#### Faucets Alternatifs
- https://sepolia-faucet.pk910.de/
- https://www.infura.io/faucet/sepolia

---

## 🧪 Workflow de Test Complet

### 1. Créer les Wallets

```bash
# BTC
curl -X POST http://localhost:8000/api/wallets/ \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"currency": "BTC"}'

# ETH
curl -X POST http://localhost:8000/api/wallets/ \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"currency": "ETH"}'

# FBU
curl -X POST http://localhost:8000/api/wallets/ \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"currency": "FBU"}'
```

### 2. Obtenir les Adresses

```bash
curl http://localhost:8000/api/wallets/ \
  -H "Authorization: Bearer TOKEN"
```

Réponse:
```json
{
  "wallets": [
    {
      "currency": "BTC",
      "address": "tb1qcf9p8sqc38kspy6xmgg3eglclf28xa5wc3tqvj",
      "balance": "0.00000000"
    },
    {
      "currency": "ETH",
      "address": "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb",
      "balance": "0.000000"
    },
    {
      "currency": "FBU",
      "address": "fbu_abc123_456",
      "balance": "0.00"
    }
  ]
}
```

### 3. Alimenter les Wallets

**BTC:**
1. Copier l'adresse BTC (tb1...)
2. Aller sur https://testnet-faucet.mempool.co/
3. Coller et demander des BTC
4. Attendre 10 minutes

**ETH:**
1. Copier l'adresse ETH (0x...)
2. Aller sur https://sepoliafaucet.com/
3. Coller et demander des ETH
4. Attendre 5 minutes

**FBU:**
- Pas besoin de faucet
- Vous pouvez ajouter manuellement via Django admin
- Ou recevoir de la part d'autres utilisateurs

### 4. Synchroniser les Soldes

```bash
curl -X POST http://localhost:8000/api/wallets/sync-blockchain-balances/ \
  -H "Authorization: Bearer TOKEN"
```

### 5. Vérifier les Soldes

```bash
curl http://localhost:8000/api/wallets/ \
  -H "Authorization: Bearer TOKEN"
```

Maintenant vous devriez voir:
```json
{
  "wallets": [
    {
      "currency": "BTC",
      "balance": "0.00100000"  // ✅ Fonds reçus!
    },
    {
      "currency": "ETH",
      "balance": "0.500000"    // ✅ Fonds reçus!
    }
  ]
}
```

### 6. Tester l'Envoi

**BTC:**
```bash
curl -X POST http://localhost:8000/api/wallets/send/ \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "currency": "BTC",
    "amount": "0.00001",
    "to_address": "tb1qw508d6qejxtdg4y5r3zarvary0c5xw7kxpjzsx",
    "memo": "Test BTC"
  }'
```

**ETH:**
```bash
curl -X POST http://localhost:8000/api/wallets/send/ \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "currency": "ETH",
    "amount": "0.01",
    "to_address": "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb",
    "memo": "Test ETH"
  }'
```

**FBU:**
```bash
curl -X POST http://localhost:8000/api/wallets/send/ \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "currency": "FBU",
    "amount": "1000",
    "to_address": "fbu_autre_utilisateur",
    "memo": "Test FBU"
  }'
```

---

## 📊 Vérifier les Transactions

### Sur Blockchain Explorers:

**BTC:**
```
https://blockstream.info/testnet/tx/VOTRE_TXID
```

**ETH:**
```
https://sepolia.etherscan.io/tx/VOTRE_TXID
```

### Via l'API:

```bash
# Historique des transactions
curl http://localhost:8000/api/wallets/transactions/ \
  -H "Authorization: Bearer TOKEN"

# Détails d'une transaction
curl http://localhost:8000/api/wallets/transactions/TRANSACTION_ID/ \
  -H "Authorization: Bearer TOKEN"
```

---

## 🔄 Synchronisation Automatique

### Celery Tasks (Recommandé)

Configurez Celery pour synchroniser automatiquement:

```python
# settings.py
CELERY_BEAT_SCHEDULE = {
    'sync-blockchain-every-5-minutes': {
        'task': 'core.tasks.sync_all_blockchain_balances',
        'schedule': 300.0,  # 5 minutes
    },
    'check-pending-transactions': {
        'task': 'core.tasks.check_pending_transactions',
        'schedule': 60.0,  # 1 minute
    },
}
```

Lancer Celery:
```bash
# Worker
celery -A your_project worker -l info

# Beat (scheduler)
celery -A your_project beat -l info
```

---

## 💡 Conseils de Test

### 1. Montants Recommandés

| Crypto | Minimum | Recommandé | Maximum |
|--------|---------|------------|---------|
| BTC | 0.00001 | 0.0001 | 0.001 |
| ETH | 0.001 | 0.01 | 0.1 |
| FBU | 100 | 1000 | 10000 |

### 2. Garder des Fonds pour les Fees

- **BTC:** Garder au moins 0.0001 BTC
- **ETH:** Garder au moins 0.01 ETH
- **FBU:** Pas de fees

### 3. Tester les Scénarios

✅ **Envoi simple:** A → B
✅ **Envoi multiple:** A → B, A → C, A → D
✅ **Envoi circulaire:** A → B → C → A
✅ **Solde insuffisant:** Essayer d'envoyer plus que le solde
✅ **Adresse invalide:** Essayer une adresse incorrecte
✅ **Montant négatif:** Essayer un montant < 0

---

## 🐛 Problèmes Courants

### "Real balance: 0.0 BTC"
**Solution:** Obtenir des BTC testnet depuis un faucet

### "Transaction takes too long"
**Solution:** 
- BTC: Attendre 10-20 minutes pour confirmation
- ETH: Attendre 1-5 minutes pour confirmation

### "Wallet already exists"
**Solution:** Déjà corrigé - les wallets temporaires sont supprimés automatiquement

### "Invalid address"
**Solution:** Vérifier le format:
- BTC testnet: `tb1...` ou `m...` ou `n...`
- ETH: `0x...` (42 caractères)
- FBU: `fbu_...`

---

## 🎯 Checklist de Test

Avant de déployer en production:

- [ ] Créer wallets BTC, ETH, FBU
- [ ] Obtenir fonds testnet
- [ ] Tester envoi BTC
- [ ] Tester envoi ETH
- [ ] Tester envoi FBU
- [ ] Vérifier transactions sur explorers
- [ ] Tester synchronisation automatique
- [ ] Tester notifications WebSocket
- [ ] Tester historique des transactions
- [ ] Tester avec plusieurs utilisateurs
- [ ] Tester erreurs (solde insuffisant, etc.)

---

## 🚀 Passer en Production

Quand vous êtes prêt pour le mainnet:

1. **Changer les réseaux:**
   ```python
   # Dans blockchain_service.py
   network='mainnet'  # Au lieu de 'testnet'
   ```

2. **Utiliser de vraies APIs:**
   - Infura pour ETH mainnet
   - BlockCypher pour BTC mainnet

3. **Sécuriser les clés privées:**
   - Utiliser un vrai système de chiffrement
   - Considérer un HSM (Hardware Security Module)

4. **Augmenter les fees:**
   - Mainnet fees sont plus élevés
   - Ajuster les calculs de fees

5. **Ajouter des confirmations:**
   - BTC: Attendre 3-6 confirmations
   - ETH: Attendre 12-20 confirmations

---

Bon test! 🎉