"""Parse one number written in an unknown convention.

``parse`` returns every reading that is *structurally valid*: which symbol could be the
decimal separator, and the value under that reading.  ``"1,234"`` has two readings
(1.234 with a decimal comma, 1234 with a thousands comma); ``"1.234,56"`` has one.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal

NULLS = frozenset({"", "-", "--", "n/a", "na", "null", "none", "nan", "#n/a", "nil", "\u2013", "\u2014"})
_SPACES = " \u00a0\u202f\u2009"
_APOS = "'\u2019\u02bc"
_MINUS = "-\u2212"
_MINUS_RX = "\\-\u2212"

# ISO 4217 codes (current and historic), as listed in CLDR.
_CODES = frozenset("""
    ADP AED AFA AFN ALK ALL AMD ANG AOA AOK AON AOR ARA ARL ARM ARP ARS ATS AUD AWG
    AZM AZN BAD BAM BAN BBD BDT BEC BEF BEL BGL BGM BGN BGO BHD BIF BMD BND BOB BOL
    BOP BOV BRB BRC BRE BRL BRN BRR BRZ BSD BTN BUK BWP BYB BYN BYR BZD CAD CDF CHE
    CHF CHW CLE CLF CLP CNH CNY COP COU CRC CSD CSK CUC CUP CVE CYP CZK DDM DEM DJF
    DKK DOP DZD ECS ECV EEK EGP ERN ESA ESB ESP ETB EUR FIM FJD FKP FRF GBP GEK GEL
    GHC GHS GIP GMD GNF GNS GQE GRD GTQ GWE GWP GYD HKD HNL HRD HRK HTG HUF IDR IEP
    ILP ILR ILS INR IQD IRR ISJ ISK ITL JMD JOD JPY KES KGS KHR KMF KPW KRH KRO KRW
    KWD KYD KZT LAK LBP LKR LRD LSL LTL LTT LUC LUF LUL LVL LVR LYD MAD MAF MCF MDC
    MDL MGA MGF MKD MKN MLF MMK MNT MOP MRO MRU MTL MTP MUR MVP MVR MWK MXN MXP MXV
    MYR MZE MZM MZN NAD NGN NIC NIO NLG NOK NPR NZD OMR PAB PEI PEN PES PGK PHP PKR
    PLN PLZ PTE PYG QAR RHD ROL RON RSD RUB RUR RWF SAR SBD SCR SDD SDG SDP SEK SGD
    SHP SIT SKK SLE SLL SOS SRD SRG SSP STD STN SUR SVC SYP SZL THB TJR TJS TMM TMT
    TND TOP TPE TRL TRY TTD TWD TZS UAH UAK UGS UGX USD USN USS UYI UYP UYU UYW UZS
    VEB VED VEF VES VND VNN VUV WST XAD XAF XAG XAU XBA XBB XBC XBD XCD XCG XDR XEU
    XFO XFU XOF XPD XPF XPT XRE XSU XTS XUA XXX YDD YER YUD YUM YUN YUR ZAL ZAR ZMK
    ZMW ZRN ZRZ ZWD ZWG ZWL ZWR
""".split())
# Words that follow or precede an amount as a currency name; anything else (an id prefix such as "R-1001") is not an affix.
_WORDS = frozenset({"kr", "z\u0142", "K\u010d", "Ft", "lei", "Lei", "RM", "Rp", "Rs", "kn", "din", "\u0434\u0435\u043d", "\u043b\u0432", "\u0440\u0443\u0431", "\u20bd", "p.", "Br"})


def _is_currency(affix: str) -> bool:
    if not affix or affix == "%":
        return True
    a = affix.replace("%", "")
    if a in _CODES or a in _WORDS:
        return True
    # a currency sign, possibly with a country letters: $, \u20ac, US$, R$, HK$, $US, JP\u00a5, CN\u00a5
    return len(a) <= 5 and any(unicodedata.category(c) == "Sc" for c in a) and all(unicodedata.category(c) == "Sc" or c.isalpha() for c in a)


# Characters some locales use as the thousands comma (Arabic comma, Arabic thousands separator, reversed comma).
_LOOKALIKES = {0x060C: ",", 0x066C: ",", 0x2E41: ","}

_RX = re.compile(
    r"^\s*(?P<s1>[+" + _MINUS_RX + r"])?\s*"
    r"(?P<pre>[^\d\s+" + _MINUS_RX + r".,()" + _APOS + r"]*?)\s*"
    r"(?P<s2>[+" + _MINUS_RX + r"])?\s*"
    r"(?P<num>\d(?:[\d.," + _SPACES + _APOS + r"]*\d)?)\s*"
    r"(?P<s3>[" + _MINUS_RX + r"])?\s*"
    r"(?P<post>[^\d\s+" + _MINUS_RX + r".,()]*)\s*$"
)


@dataclass
class Reading:
    """One structurally valid interpretation of a cell."""

    decimal: str  # "." or ","
    value: Decimal


@dataclass
class Parsed:
    readings: list[Reading]  # empty = not a number
    negative: bool = False
    percent: bool = False
    has_affix: bool = False  # a currency symbol / code or % was stripped
    note: str = ""
    group_chars: frozenset[str] = field(default_factory=frozenset)

    @property
    def decisive(self) -> bool:
        return len(self.readings) == 1

    @property
    def decimals(self) -> frozenset[str]:
        return frozenset(r.decimal for r in self.readings)


def _groups_ok(digits_with_sep: str, sep: str, indian: bool = False) -> bool:
    """``12,345,678``-style grouping: first group 1-3 digits, the rest exactly 3 (or Indian 2s)."""
    parts = digits_with_sep.split(sep)
    if not all(p.isdigit() for p in parts):
        return False
    if len(parts) == 1:
        return True
    if not (1 <= len(parts[0]) <= 3) or parts[0][0] == "0" and len(parts[0]) > 1:
        return False
    if all(len(p) == 3 for p in parts[1:]):
        return True
    if indian and len(parts[-1]) == 3 and all(len(p) == 2 for p in parts[1:-1]) and len(parts[0]) <= 2:
        return True
    return False


def _norm_group_chars(num: str) -> tuple[str, set[str]]:
    """Map all space-like to ' ' and apostrophes to "'"; return the new string and the group chars seen."""
    seen: set[str] = set()
    out = []
    for ch in num:
        if ch in _SPACES:
            out.append(" ")
            seen.add(" ")
        elif ch in _APOS:
            out.append("'")
            seen.add("'")
        else:
            out.append(ch)
    return "".join(out), seen


def _decimal_value(int_part: str, frac: str, negative: bool) -> Decimal:
    s = f"{int_part}.{frac}" if frac else int_part
    d = Decimal(s)
    return -d if negative else d


def parse(text: str) -> Parsed:
    t = text.translate(_LOOKALIKES).strip().replace("\u200e", "").replace("\u200f", "").replace("\u061c", "").strip()
    neg = False
    if len(t) > 2 and t.startswith("(") and t.endswith(")"):
        neg, t = True, t[1:-1]
    m = _RX.match(t)
    if not m:
        return Parsed([])
    pre, post = m.group("pre"), m.group("post")
    if pre and post:
        return Parsed([])
    percent = "%" in (pre + post)
    if not (_is_currency(pre) and _is_currency(post)):
        return Parsed([])
    signs = [m.group("s1"), m.group("s2"), m.group("s3")]
    if sum(1 for s in signs if s) > 1:
        return Parsed([])
    if any(s and s in _MINUS for s in signs):
        neg = True
    num, group_seen = _norm_group_chars(m.group("num"))
    has_aff = bool(pre or post)
    if group_seen and len(group_seen) > 1:
        return Parsed([])

    def done(readings: list[Reading], groups: set[str]) -> Parsed:
        return Parsed(readings, neg, percent, has_aff, group_chars=frozenset(groups))

    commas, dots = num.count(","), num.count(".")
    if not commas and not dots:
        if group_seen:
            g = next(iter(group_seen))
            if not _groups_ok(num, g):
                return Parsed([])
            digits = num.replace(g, "")
        else:
            digits = num
        v = _decimal_value(digits, "", neg)
        return done([Reading(".", v), Reading(",", v)], group_seen)  # an integer says nothing about the decimal symbol

    if commas and dots:
        last = max(num.rfind(","), num.rfind("."))
        dec = num[last]
        grp = "." if dec == "," else ","
        int_part, frac = num[:last], num[last + 1:]
        if group_seen or not frac.isdigit() or dec in int_part or not int_part:
            return Parsed([])
        if not _groups_ok(int_part, grp, indian=(grp == ",")):
            return Parsed([])
        return done([Reading(dec, _decimal_value(int_part.replace(grp, ""), frac, neg))], {grp})

    x = "," if commas else "."
    other = "." if x == "," else ","
    k = commas + dots
    if k >= 2:  # a repeated symbol can only be the thousands separator
        if group_seen or not _groups_ok(num, x, indian=(x == ",")):
            return Parsed([])
        return done([Reading(other, _decimal_value(num.replace(x, ""), "", neg))], {x})
    before, after = num.split(x)
    if not after.isdigit() or not (before == "" or before.replace(" ", "").replace("'", "").isdigit()):
        return Parsed([])
    if group_seen:  # a space or apostrophe already groups the thousands, so x is the decimal symbol
        g = next(iter(group_seen))
        if not before or not _groups_ok(before, g):
            return Parsed([])
        return done([Reading(x, _decimal_value(before.replace(g, ""), after, neg))], group_seen)
    readings = [Reading(x, _decimal_value(before or "0", after, neg))]
    groups: set[str] = set()
    if len(after) == 3 and 1 <= len(before) <= 3 and before[0] != "0":
        readings.append(Reading(other, _decimal_value(before + after, "", neg)))
        groups = {x}
    return done(readings, groups)


def plain(d: Decimal) -> str:
    """A decimal as plain digits (no exponent), keeping the written number of places."""
    s = format(d, "f")
    return "0" if s in ("-0", "") else s
