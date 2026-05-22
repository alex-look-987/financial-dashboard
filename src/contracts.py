from __future__ import annotations

from ibapi.contract import Contract


def build_contract(symbol: str) -> Contract:
    """Create an IBKR contract for common FX, crypto, commodity, or stock symbols."""

    normalized = symbol.upper().replace("/", "")
    contract = Contract()

    if len(normalized) == 6 and normalized.endswith("USD") and normalized[:3].isalpha():
        contract.symbol = normalized[:3]
        contract.secType = "CASH"
        contract.exchange = "IDEALPRO"
        contract.currency = normalized[3:]
        return contract

    if normalized == "XAUUSD":
        contract.symbol = "XAUUSD"
        contract.secType = "CMDTY"
        contract.exchange = "SMART"
        contract.currency = "USD"
        return contract

    if normalized in {"BTCUSD", "ETHUSD"}:
        contract.symbol = normalized[:3]
        contract.secType = "CRYPTO"
        contract.exchange = "PAXOS"
        contract.currency = "USD"
        return contract

    contract.symbol = normalized
    contract.secType = "STK"
    contract.exchange = "SMART"
    contract.currency = "USD"
    return contract
