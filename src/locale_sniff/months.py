"""Month names, written out for this tool, and the lookup that turns a word into a month number.

Each language lists the twelve names as they appear in dates. Where a language changes the
name inside a date (``29 ноября``, ``29 listopada``) both forms are listed. Abbreviations are
not listed one by one: any prefix of at least three letters that names exactly one month of
that language is accepted, with or without a final dot (``Nov.``, ``févr.``, ``sept``).
A few abbreviations that are not prefixes are listed in ``_EXTRA``.

If a word would mean different months in two languages, it is dropped rather than guessed.
"""

from __future__ import annotations

import unicodedata

_NAMES: dict[str, list[str]] = {
    "en": ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"],
    "de": ["januar", "februar", "märz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "dezember"],
    "de-at": ["jänner", "feber", "märz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "dezember"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "es-pe": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre", "diciembre"],
    "it": ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"],
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"],
    "nl": ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"],
    "sv": ["januari", "februari", "mars", "april", "maj", "juni", "juli", "augusti", "september", "oktober", "november", "december"],
    "da": ["januar", "februar", "marts", "april", "maj", "juni", "juli", "august", "september", "oktober", "november", "december"],
    "nb": ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"],
    "pl": ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień", "wrzesień", "październik", "listopad", "grudzień"],
    "pl-gen": ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września", "października", "listopada", "grudnia"],
    "tr": ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık"],
    "ru": ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"],
    "ru-gen": ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"],
    "uk": ["січень", "лютий", "березень", "квітень", "травень", "червень", "липень", "серпень", "вересень", "жовтень", "листопад", "грудень"],
    "uk-gen": ["січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня", "листопада", "грудня"],
    "kk": ["қаңтар", "ақпан", "наурыз", "сәуір", "мамыр", "маусым", "шілде", "тамыз", "қыркүйек", "қазан", "қараша", "желтоқсан"],
}

# abbreviations in common use that are not a prefix of the name
_EXTRA: dict[str, dict[str, int]] = {
    "nl": {"mrt": 3},
    "pl": {"paz": 10},
}

LANGUAGES = sorted({k.split("-")[0] for k in _NAMES})


def norm(word: str) -> str:
    """Case-fold, drop a final dot, and treat the Turkish dotless i like i (``KASIM`` = ``Kasım``)."""
    w = unicodedata.normalize("NFC", word).strip().rstrip(".").casefold()
    return w.replace("ı", "i").replace("i̇", "i")


def _build() -> tuple[dict[str, int], set[str]]:
    by_lang: dict[str, dict[str, int]] = {}
    for key, names in _NAMES.items():
        lang = key.split("-")[0]
        full = by_lang.setdefault(lang, {})
        for i, n in enumerate(names, 1):
            full[norm(n)] = i
    table: dict[str, set[int]] = {}
    for lang, full in by_lang.items():
        forms: dict[str, set[int]] = {}
        for n, i in full.items():
            forms.setdefault(n, set()).add(i)
            for k in range(3, len(n)):
                forms.setdefault(n[:k], set()).add(i)
        for n, i in _EXTRA.get(lang, {}).items():
            forms.setdefault(norm(n), set()).add(i)
        for f, months in forms.items():
            exact = {full[f]} if f in full else months
            if len(exact) == 1:  # a prefix shared by two months of one language is not an abbreviation
                table.setdefault(f, set()).update(exact)
    conflicts = {f for f, m in table.items() if len(m) > 1}
    return {f: next(iter(m)) for f, m in table.items() if len(m) == 1}, conflicts


MONTHS, CONFLICTS = _build()


def month(word: str) -> int | None:
    """The month number a word names, or None (unknown or meaning different months in different languages)."""
    return MONTHS.get(norm(word))
