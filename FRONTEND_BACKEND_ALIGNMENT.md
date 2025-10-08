# 🔧 Correction: Frontend-Backend Alignment pour Send Crypto

## 🎯 Problème Identifié

**Symptôme:** Quand on clique sur "Kohereza", l'API ne répond pas et affiche "Bad Request: /api/wallets/send/" avec un code 400.

**Cause:** Problème de validation des données entre le frontend Flutter et le backend Django.

---

## 📋 Corrections Appliquées

### 1. **Serializer Backend** (`api/wallet/serializers.py`)

#### Changements:

```python
class SendCryptoSerializer(serializers.Serializer):
    to_address = serializers.CharField(max_length=255)
    amount = serializers.DecimalField(
        max_digits=18, 
        decimal_places=8, 
        coerce_to_string=False  # ✅ Accepte string et convertit en Decimal
    )
    currency = serializers.CharField(max_length=10)
    memo = serializers.CharField(
        required=False, 
        allow_blank=True, 
        default=''  # ✅ Valeur par défaut si non fourni
    )
```

#### Améliorations de validation:

```python
def validate_to_address(self, value):
    # Validation plus flexible
    if not value or len(value.strip()) == 0:
        raise serializers.ValidationError("Aderesi irakenewe")
    
    value = value.strip()
    if len(value) < 10:
        raise serializers.ValidationError("Aderesi ntikwiye - ni ngufi cyane")
    
    return value
```

### 2. **Logging Backend** (`api/wallet/views.py`)

Ajout de logs pour déboguer:

```python
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def send_crypto(request):
    print(f"[SEND_CRYPTO] Received data: {request.data}")
    print(f"[SEND_CRYPTO] User: {request.user.email}")
    
    serializer = SendCryptoSerializer(data=request.data)
    if not serializer.is_valid():
        print(f"[SEND_CRYPTO] Validation errors: {serializer.errors}")
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
```

---

## 🔍 Format des Données

### Frontend Flutter envoie:

```dart
final request = {
  'currency': 'BTC',           // String
  'amount': '0.001',           // String (pas Decimal!)
  'to_address': 'tb1q...',     // String
  'memo': 'Test transaction',  // String (optionnel)
};
```

### Backend Django attend:

```python
{
    'currency': 'BTC',           # String
    'amount': Decimal('0.001'),  # Decimal (converti automatiquement)
    'to_address': 'tb1q...',     # String
    'memo': 'Test transaction'   # String (optionnel, défaut='')
}
```

---

## ✅ Test de l'API

### Avec cURL:

```bash
curl -X POST http://localhost:8000/api/wallets/send/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "currency": "BTC",
    "amount": "0.001",
    "to_address": "tb1qw508d6qejxtdg4y5r3zarvary0c5xw7kxpjzsx",
    "memo": "Test"
  }'
```

### Réponse attendue (succès):

```json
{
  "message": "Transaction yoherejwe kuri blockchain",
  "transaction_id": "uuid-here",
  "txid": "blockchain-txid-here",
  "status": "PENDING",
  "fee": "0.00001",
  "explorer_url": "https://blockstream.info/testnet/tx/..."
}
```

### Réponse attendue (erreur de validation):

```json
{
  "to_address": ["Aderesi irakenewe"],
  "amount": ["Amafaranga agomba kuba menshi ya zeru"]
}
```

---

## 🐛 Déboguer les Erreurs

### 1. Vérifier les logs Django:

```bash
# Dans le terminal où Django tourne
# Vous verrez:
[SEND_CRYPTO] Received data: {'currency': 'BTC', 'amount': '0.001', ...}
[SEND_CRYPTO] User: user@example.com
[SEND_CRYPTO] Validation errors: {'amount': ['This field is required']}
```

### 2. Vérifier les logs Flutter:

```dart
// Dans wallet_provider.dart
print('Sending crypto request: $request');

// Vous verrez:
Sending crypto request: {currency: BTC, amount: 0.001, to_address: tb1q..., memo: Test}
```

### 3. Erreurs communes:

| Erreur | Cause | Solution |
|--------|-------|----------|
| `"amount": ["This field is required"]` | Frontend n'envoie pas `amount` | Vérifier que `_amountController.text` n'est pas vide |
| `"to_address": ["Aderesi irakenewe"]` | Adresse vide ou invalide | Vérifier que `_addressController.text` est rempli |
| `"currency": ["Devise BTC ntiyemewe"]` | Devise non supportée | Vérifier que la devise existe dans les wallets |
| `Amafaranga ntahagije` | Solde insuffisant | Vérifier le solde du wallet |

---

## 🔄 Flux Complet

### 1. Frontend (Flutter):

```dart
// send_cryptocurrency.dart
final success = await walletProvider.sendCrypto(
  currency: _selectedCurrency,    // 'BTC'
  amount: _amountController.text, // '0.001'
  toAddress: _addressController.text,
  memo: _memoController.text,
);
```

### 2. Provider (Flutter):

```dart
// wallet_provider.dart
Future<bool> sendCrypto({...}) async {
  final request = {
    'currency': currency,
    'amount': amount,        // String '0.001'
    'to_address': toAddress,
    'memo': memo,
  };
  
  await _apiService.sendCrypto(request);
  return true;
}
```

### 3. API Service (Flutter):

```dart
// api_service.dart
@POST('/wallets/send/')
Future<dynamic> sendCrypto(@Body() Map<String, dynamic> request);
```

### 4. Backend (Django):

```python
# views.py
@api_view(['POST'])
def send_crypto(request):
    serializer = SendCryptoSerializer(data=request.data)
    
    if serializer.is_valid():
        currency = serializer.validated_data['currency']
        amount = serializer.validated_data['amount']  # Decimal
        to_address = serializer.validated_data['to_address']
        memo = serializer.validated_data.get('memo', '')
        
        # Traiter la transaction...
```

---

## 🎉 Résultat

Maintenant:
- ✅ Le serializer accepte `amount` comme string et le convertit en Decimal
- ✅ Le champ `memo` a une valeur par défaut
- ✅ La validation d'adresse est plus flexible
- ✅ Les logs permettent de déboguer facilement
- ✅ Le frontend et backend sont alignés

---

## 📝 Notes Importantes

1. **Toujours tester avec les logs activés** pour voir exactement ce qui est envoyé/reçu
2. **Le montant doit être > 0** sinon erreur de validation
3. **L'adresse doit avoir au moins 10 caractères** pour être valide
4. **Le memo est optionnel** - peut être vide ou omis
5. **La devise doit exister dans les wallets de l'utilisateur**

---

## 🔧 Si le problème persiste

### Vérifier:

1. **Token d'authentification valide?**
   ```bash
   curl -H "Authorization: Bearer YOUR_TOKEN" http://localhost:8000/api/wallets/
   ```

2. **Wallet existe pour cette devise?**
   ```bash
   curl -H "Authorization: Bearer YOUR_TOKEN" http://localhost:8000/api/wallets/
   ```

3. **Solde suffisant?**
   - Vérifier que `wallet.balance >= amount`

4. **Format de l'adresse correct?**
   - BTC testnet: commence par `tb1` ou `m` ou `n`
   - ETH: commence par `0x`
   - FBU: format interne `fbu_...`

---

Bon travail! 🚀