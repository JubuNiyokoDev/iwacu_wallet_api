# 🔄 Guide d'Intégration SwapKit/THORChain

## 🎯 Architecture Non-Custodial

### ✅ Principe

Votre application supporte maintenant **2 modes de swap**:

1. **Swap Interne (Custodial)** - FBU ↔ Crypto
   - Vous gérez les pools de liquidité
   - Transaction instantanée
   - Frais: 0.5%

2. **Swap Cross-Chain (Non-Custodial)** - Crypto ↔ Crypto via THORChain
   - L'utilisateur signe ses propres transactions
   - Swap décentralisé via THORChain
   - Pas besoin d'acheter des crypto pour les pools
   - Frais: Variables selon THORChain

---

## 🏗️ Comment ça Fonctionne

### Swap Cross-Chain (BTC → ETH exemple)

```
┌─────────────┐
│   USER      │
│  (Mobile)   │
└──────┬──────┘
       │
       │ 1. Demande devis
       ↓
┌─────────────────────┐
│  IwacuWallet API    │
│  (Backend)          │
└──────┬──────────────┘
       │
       │ 2. Appel SwapKit API
       ↓
┌─────────────────────┐
│  SwapKit/THORChain  │
│  (dev-api)          │
└──────┬──────────────┘
       │
       │ 3. Retourne:
       │    - Adresse inbound THORChain
       │    - Memo pour le swap
       │    - Montant estimé
       ↓
┌─────────────────────┐
│  IwacuWallet API    │
└──────┬──────────────┘
       │
       │ 4. Retourne instructions
       ↓
┌─────────────┐
│   USER      │
│  (Mobile)   │
└──────┬──────┘
       │
       │ 5. User envoie BTC à l'adresse THORChain
       │    avec le memo fourni
       ↓
┌─────────────────────┐
│  Bitcoin Testnet    │
│  Blockchain         │
└──────┬──────────────┘
       │
       │ 6. THORChain détecte la transaction
       ↓
┌─────────────────────┐
│  THORChain          │
│  (Swap Engine)      │
└──────┬──────────────┘
       │
       │ 7. Swap BTC → ETH
       ↓
┌─────────────────────┐
│  Ethereum Sepolia   │
│  Blockchain         │
└──────┬──────────────┘
       │
       │ 8. ETH envoyés à l'adresse user
       ↓
┌─────────────┐
│   USER      │
│  Reçoit ETH │
└─────────────┘
```

---

## 📡 Endpoints API

### 1. Obtenir un Devis

```bash
POST /api/transactions/swap-quote/
```

**Request:**
```json
{
  "from_currency": "BTC",
  "to_currency": "ETH",
  "amount": "0.001",
  "destination_address": "0x..." // Optionnel
}
```

**Response (Swap Interne - FBU):**
```json
{
  "swap_type": "internal_pool",
  "is_custodial": true,
  "from_currency": "FBU",
  "to_currency": "BTC",
  "from_amount": "50000",
  "to_amount": "0.00000705",
  "exchange_rate": "0.00000014",
  "fee": "0.00000004",
  "fee_percentage": "0.5",
  "can_execute": true
}
```

**Response (Swap Cross-Chain - THORChain):**
```json
{
  "swap_type": "thorchain_crosschain",
  "is_custodial": false,
  "from_currency": "BTC",
  "to_currency": "ETH",
  "input_amount": "0.001",
  "expected_output": "0.015",
  "minimum_output": "0.0148",
  "fees": {
    "network_fee": "0.00001",
    "total_fee": "0.00001"
  },
  "slippage_bps": 50,
  "price_impact": "0.5%",
  "memo": "=:ETH.ETH:0x1234...",
  "inbound_address": "bc1q...",
  "estimated_time": "5-10 minutes",
  "can_execute": true
}
```

---

### 2. Exécuter un Swap

```bash
POST /api/transactions/exchange/
```

**Request (Swap Interne):**
```json
{
  "from_currency": "FBU",
  "to_currency": "BTC",
  "amount": "50000"
}
```

**Request (Swap Cross-Chain):**
```json
{
  "from_currency": "BTC",
  "to_currency": "ETH",
  "amount": "0.001",
  "destination_address": "0x..." // Optionnel
}
```

**Response (Swap Interne):**
```json
{
  "message": "Swap yakorwe neza! Wakiriye 0.00000705 BTC",
  "swap_type": "internal_pool",
  "is_custodial": true,
  "swap": {
    "id": "uuid",
    "txid": "abc123...",
    "status": "COMPLETED",
    "explorer_url": "https://blockstream.info/testnet/tx/abc123..."
  }
}
```

**Response (Swap Cross-Chain):**
```json
{
  "message": "Swap THORChain prêt. Envoyez la transaction avec le memo fourni.",
  "swap_type": "thorchain_crosschain",
  "is_custodial": false,
  "instructions": {
    "step_1": "Envoyez 0.001 BTC à l'adresse THORChain",
    "step_2": "Incluez le memo fourni dans la transaction",
    "step_3": "Vous recevrez ~0.015 ETH à 0x1234...",
    "estimated_time": "5-10 minutes"
  },
  "swap_details": {
    "inbound_address": "bc1q...",
    "memo": "=:ETH.ETH:0x1234...",
    "expected_output": "0.015",
    "minimum_output": "0.0148"
  },
  "next_action": {
    "action": "send_transaction",
    "endpoint": "/api/wallet/send/",
    "payload": {
      "currency": "BTC",
      "recipient": "bc1q...",
      "amount": "0.001",
      "memo": "=:ETH.ETH:0x1234..."
    }
  }
}
```

---

## 📱 Intégration Mobile (Flutter)

### Étape 1: Obtenir le Devis

```dart
final quote = await walletProvider.getSwapQuote(
  fromCurrency: 'BTC',
  toCurrency: 'ETH',
  amount: '0.001',
);

if (quote['swap_type'] == 'thorchain_crosschain') {
  // Swap cross-chain non-custodial
  showTHORChainSwapDialog(quote);
} else {
  // Swap interne custodial
  showInternalSwapDialog(quote);
}
```

### Étape 2: Exécuter le Swap

**Pour Swap Interne:**
```dart
final result = await walletProvider.executeSwap(
  fromCurrency: 'FBU',
  toCurrency: 'BTC',
  amount: '50000',
);
```

**Pour Swap Cross-Chain:**
```dart
// 1. Afficher les instructions à l'utilisateur
showDialog(
  context: context,
  builder: (context) => AlertDialog(
    title: Text('Swap Cross-Chain'),
    content: Column(
      children: [
        Text('Envoyez ${quote['input_amount']} ${quote['from_currency']}'),
        Text('À: ${quote['inbound_address']}'),
        Text('Memo: ${quote['memo']}'),
        Text('Vous recevrez: ${quote['expected_output']} ${quote['to_currency']}'),
      ],
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.pop(context),
        child: Text('Annuler'),
      ),
      ElevatedButton(
        onPressed: () async {
          // 2. Envoyer la transaction avec le memo
          final success = await walletProvider.sendCrypto(
            currency: quote['from_currency'],
            recipient: quote['inbound_address'],
            amount: quote['input_amount'],
            memo: quote['memo'],
          );
          
          if (success) {
            // 3. Afficher le succès
            showSnackBar('Transaction envoyée! Swap en cours...');
          }
        },
        child: Text('Confirmer'),
      ),
    ],
  ),
);
```

---

## 🧪 Tests avec Testnets

### Bitcoin Testnet

1. **Obtenir des BTC testnet:**
   - https://testnet-faucet.mempool.co/
   - https://coinfaucet.eu/en/btc-testnet/

2. **Vérifier les transactions:**
   - https://blockstream.info/testnet/

### Ethereum Sepolia

1. **Obtenir des ETH testnet:**
   - https://sepoliafaucet.com/
   - https://faucet.sepolia.dev/

2. **Vérifier les transactions:**
   - https://sepolia.etherscan.io/

### BNB Chain Testnet (Chapel)

1. **Obtenir des BNB testnet:**
   - https://testnet.bnbchain.org/faucet-smart

2. **Vérifier les transactions:**
   - https://testnet.bscscan.com/

---

## ✅ Vérification que les Envois Fonctionnent

### Test 1: Envoyer BTC vers Trust Wallet

```bash
curl -X POST http://localhost:8000/api/wallet/send/ \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "currency": "BTC",
    "recipient": "tb1q... (adresse Trust Wallet testnet)",
    "amount": "0.0001"
  }'
```

**Résultat attendu:**
- ✅ Transaction envoyée sur Bitcoin Testnet
- ✅ TXID retourné
- ✅ Visible sur https://blockstream.info/testnet/tx/[TXID]
- ✅ Trust Wallet reçoit les BTC après confirmation

### Test 2: Envoyer ETH vers Binance

```bash
curl -X POST http://localhost:8000/api/wallet/send/ \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "currency": "ETH",
    "recipient": "0x... (adresse Binance Sepolia)",
    "amount": "0.01"
  }'
```

**Résultat attendu:**
- ✅ Transaction envoyée sur Ethereum Sepolia
- ✅ TXID retourné
- ✅ Visible sur https://sepolia.etherscan.io/tx/[TXID]
- ✅ Binance reçoit les ETH après confirmation

---

## 🔐 Sécurité

### Clés Privées

**Actuellement (TESTNET):**
```python
private_key_encrypted = f"encrypted_{private_key_hex}"  # ❌ Pas sécurisé
```

**À Implémenter (PRODUCTION):**
```python
from cryptography.fernet import Fernet
import os

def encrypt_private_key(private_key: str) -> str:
    key = os.getenv('ENCRYPTION_KEY').encode()
    f = Fernet(key)
    return f.encrypt(private_key.encode()).decode()

def decrypt_private_key(encrypted: str) -> str:
    key = os.getenv('ENCRYPTION_KEY').encode()
    f = Fernet(key)
    return f.decrypt(encrypted.encode()).decode()
```

### Recommandations

1. **Testnet uniquement** pour le développement
2. **Chiffrement réel** des clés privées en production
3. **Backup sécurisé** des clés (coffre-fort physique)
4. **Limites de transaction** pour minimiser les risques
5. **Monitoring 24/7** des transactions

---

## 🚀 Migration vers Mainnet

### Checklist

- [ ] Changer les URLs API vers mainnet
- [ ] Implémenter chiffrement réel des clés
- [ ] Configurer les limites de transaction
- [ ] Mettre en place le monitoring
- [ ] Tester avec de petits montants
- [ ] Audit de sécurité
- [ ] Conformité légale (KYC/AML)

### Changements de Code

```python
# blockchain_service.py
network = 'bitcoin'  # Au lieu de 'testnet'

# btc_transaction_service.py
BLOCKSTREAM_API = 'https://blockstream.info/api/'  # Au lieu de /testnet/

# swapkit_service.py
SWAPKIT_API = "https://api.swapkit.dev"  # Au lieu de dev-api
```

---

## 📞 Support

- 📧 Email: support@iwacuwallet.com
- 💬 Telegram: @IwacuWalletDev
- 📚 Docs SwapKit: https://docs.swapkit.dev/
- 📚 Docs THORChain: https://docs.thorchain.org/

---

**Date**: Janvier 2025  
**Version**: 2.0  
**Auteur**: Équipe IwacuWallet