from bitcoinlib.keys import Address

def is_valid_btc_address(address: str) -> bool:
    """Valide si une adresse BTC est correcte (mainnet ou testnet)"""
    try:
        # bitcoinlib Address will raise if invalid
        Address.import_address(address)
        return True
    except Exception:
        return False
