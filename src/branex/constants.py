"""Business constants: the Builder's own numbers, in ## CONSTANTS.

    currency: USD                  the Brane's one currency (ISO 4217)
    price.sourdough: 8.50 USD      money, kept in minor units (850)
    tax.rate: 8.25 %               a percent (8.25)
    hours.open: 07:00              a time (420 minutes after midnight)
    loyalty.every: 10              a number
    shop.name: The Corner          text

The same reading as BraneX's own, so `branex check` refuses what a deploy would."""
from __future__ import annotations

import re

CODES = ("AED AFN ALL AMD ANG AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD:3 BIF:0 BMD BND BOB BRL BSD BTN BWP BYN BZD CAD CDF CHF "
         "CLP:0 CNY COP CRC CUP CVE CZK DJF:0 DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD GNF:0 GTQ GYD HKD HNL HTG HUF IDR ILS "
         "INR IQD:3 IRR ISK:0 JMD JOD:3 JPY:0 KES KGS KHR KMF:0 KPW KRW:0 KWD:3 KYD KZT LAK LBP LKR LRD LSL LYD:3 MAD MDL MGA MKD MMK MNT MOP "
         "MRU MUR MVR MWK MXN MYR MZN NAD NGN NIO NOK NPR NZD OMR:3 PAB PEN PGK PHP PKR PLN PYG:0 QAR RON RSD RUB RWF:0 SAR SBD SCR SDG SEK "
         "SGD SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT TND:3 TOP TRY TTD TWD TZS UAH UGX:0 USD UYU UZS VES VND:0 VUV:0 WST XAF:0 XCD "
         "XOF:0 XPF:0 YER ZAR ZMW ZWG")
DIGITS = {c.split(":")[0]: int(c.split(":")[1]) if ":" in c else 2 for c in CODES.split()}
NUMBER = re.compile(r"^-?\d+(\.\d+)?$")
MONEY = re.compile(r"^(-?\d+(?:\.\d+)?) ([A-Z]{3})$")


def parse(name: str, value: str):
    """(kind, value) for one constant, or raise ValueError with the reason."""
    v = value.strip()
    if name == "currency":
        if v in DIGITS:
            return "currency", v
        raise ValueError(f"currency: {v} is not an ISO 4217 code in use (USD, EUR, INR, JPY ...)")
    m = MONEY.match(v)
    if m:
        amount, code = m.groups()
        if code not in DIGITS:
            raise ValueError(f"{name}: {code} is not an ISO 4217 code in use")
        d = DIGITS[code]
        places = len(amount.split(".")[1]) if "." in amount else 0
        if places > d:
            raise ValueError(f"{name}: {code} has {d} decimal places, {amount} has {places}")
        whole, _, frac = amount.lstrip("-").partition(".")
        minor = int(whole + frac.ljust(d, "0"))
        return "money", (-minor if amount.startswith("-") else minor, code)
    if v.endswith("%") and NUMBER.match(v[:-1].strip()):
        return "percent", float(v[:-1])
    if re.match(r"^\d\d:\d\d$", v):
        h, mi = int(v[:2]), int(v[3:])
        if h < 24 and mi < 60:
            return "time", h * 60 + mi
        raise ValueError(f"{name}: {v} is not a time of day")
    if NUMBER.match(v):
        return "number", float(v)
    return "text", v


def money(minor: int, code: str) -> str:
    """850, USD -> 8.50 USD: minor units shown in the currency's own decimal places."""
    d = DIGITS.get(code, 2)
    sign, m = ("-" if minor < 0 else ""), abs(int(minor))
    return f"{sign}{m // 10 ** d}" + (f".{m % 10 ** d:0{d}d}" if d else "") + f" {code}"


def is_money(name: str) -> bool:
    """A field named cents, or ending in _cents, holds money in minor units."""
    return name == "cents" or name.endswith("_cents")


def field_text(name: str, value, currency: str | None = None) -> str:
    """price_cents=850 (8.50 USD): the value as kept, then what it means, when the Brane has a currency."""
    s = f"{name}={value}"
    if currency in DIGITS and is_money(name) and isinstance(value, int) and not isinstance(value, bool):
        s += f" ({money(value, currency)})"
    return s


def fields_text(fields: dict | None, currency: str | None = None) -> str:
    return ", ".join(field_text(k, v, currency) for k, v in (fields or {}).items())


def check(declared: dict) -> list:
    """(name, reason) for every constant that does not read, or is money in another currency."""
    out, currency = [], declared.get("currency")
    for k, v in declared.items():
        try:
            kind, val = parse(k, v)
        except ValueError as e:
            out.append((k, str(e)))
            continue
        if kind == "money":
            code = val[1]
            if currency is None:
                out.append((k, f"{k} is money in {code}: say which currency the Brane uses, with currency: {code}"))
            elif currency != code:
                out.append((k, f"{k} is in {code}, and the Brane's currency is {currency}. One currency per Brane"))
    return out
