# -*- coding: utf-8 -*-
"""Türkçe küfür ve uygunsuz ifade filtresi (yanlış pozitif korumalı)."""
import re
from typing import Optional

_TR_LOWER_MAP = {
    'İ': 'i',
    'I': 'ı',
    'Ş': 'ş',
    'Ğ': 'ğ',
    'Ü': 'ü',
    'Ö': 'ö',
    'Ç': 'ç',
    'Â': 'a',
    'Î': 'i',
    'Û': 'u',
}

_ASCII_FOLD_MAP = {
    'ı': 'i',
    'ş': 's',
    'ğ': 'g',
    'ü': 'u',
    'ö': 'o',
    'ç': 'c',
    'â': 'a',
    'î': 'i',
    'û': 'u',
}

_LEET_MAP = {
    '0': 'o',
    '1': 'i',
    '3': 'e',
    '4': 'a',
    '5': 's',
    '7': 't',
    '@': 'a',
    '$': 's',
    '!': 'i',
}

# Kısa veya normal kelimelerin içinde geçebilecek ifadeler -> SADECE tam kelime olarak kontrol edilir.
# (Örn: "am" -> "İslam", "Amasya", "Samsun", "Karamanoğlu" gibi kelimeleri ASLA engellemez!)
EXACT_WORD_BANNED = {
    'am', 'amk', 'aq', 'mk', 'mq', 'amq', 'amcik', 'amcuk', 'amina', 'amini', 'amkoyim',
    'oc', 'och', 'oç',
    'pic', 'picler', 'piclik',
    'got', 'gotun', 'gotunu', 'gotune', 'gotver', 'gotveren', 'gotlalesi',
    'sik', 'siktir', 'sikim', 'sikik', 'sikerim', 'sikeyim', 'sikiyim', 'sikis', 'siktirgit',
    'yarrak', 'yarak', 'yarrag', 'yarram',
    'orospu', 'orospucocugu', 'oruspu', 'kahpe', 'kaltak', 'surtuk', 'fahise', 'kevase', 'pezevenk',
    'ibne', 'ipne', 'puşt', 'pust', 'top',
    'salak', 'aptal', 'gerizekali', 'gerzek', 'mal', 'mallar', 'embesil', 'dangalak', 'ahmak', 'beyinsiz', 'okuz',
    'bok', 'boktan', 'serefsiz', 'haysiyetsiz', 'namussuz', 'alçak', 'alcak', 'kopek', 'it', 'hayvan', 'pislik',
    'sg', 'sktr', 'sktir', 's2k', 's2m', 'a.q', 'o.c',
    'fuck', 'fucking', 'shit', 'bitch', 'asshole', 'bastard', 'dick', 'pussy', 'cunt', 'whore', 'slut', 'stupid', 'idiot',
}

# Kesinlikle küfür kökü olan uzun/belirgin ifadeler -> kelime içinde geçse bile yakalanır.
# Tümünün Türkçe tarih/sosyal bilgiler kelimeleriyle çakışmamasına özellikle dikkat edilmiştir.
SUBSTRING_BANNED = (
    'siktir',
    'sikim',
    'sikerim',
    'sikeyim',
    'sikiyim',
    'sikici',
    'sikis',
    'amcik',
    'amcuk',
    'aminakoy',
    'amkoy',
    'anani',
    'anasini',
    'orospu',
    'oruspu',
    'pezevenk',
    'yarrak',
    'yarrag',
    'yarram',
    'gotveren',
    'gotlalesi',
    'gerizekali',
    'serefsiz',
    'kahpe',
    'kaltak',
    'surtuk',
    'kevase',
    'fahise',
    'dangalak',
    'embesil',
    'ibne',
    'ipne',
    'motherfuck',
    'fuck',
    'bitch',
    'asshole',
)

# Tam kelime eşleşmesi için ASCII-katlanmış set
_EXACT_FOLDED = set()
for _w in EXACT_WORD_BANNED:
    _f = ''.join(_ASCII_FOLD_MAP.get(ch, ch) for ch in _w.lower())
    _f = re.sub(r'[^a-z0-9]', '', _f)
    if _f:
        _EXACT_FOLDED.add(_f)


def _fold_text(text: str, decode_leet: bool = False) -> str:
    """Normalize Turkish text to lowercase ASCII-folded form."""
    out = []
    for ch in text:
        if ch == '\u0307':
            continue
        low = _TR_LOWER_MAP.get(ch, ch.lower())
        if decode_leet and low in _LEET_MAP:
            low = _LEET_MAP[low]
        out.append(_ASCII_FOLD_MAP.get(low, low))
    return ''.join(out)


def _collapse_repeats(word: str) -> str:
    """Collapse repeated letters (e.g., 'siiiiktir' -> 'siktir', 'oççç' -> 'oc')."""
    return re.sub(r'(.)\1+', r'\1', word)


def _collapse_repeats_max2(word: str) -> str:
    """Collapse 3+ repeated letters to 2 (preserves 'yarrak' while catching 'yarrrrak')."""
    return re.sub(r'(.)\1{2,}', r'\1\1', word)


def _check_tokens(folded_text: str) -> bool:
    tokens = re.findall(r'[a-z0-9]+', folded_text)
    if not tokens:
        return False

    for token in tokens:
        collapsed1 = _collapse_repeats(token)
        collapsed2 = _collapse_repeats_max2(token)

        if token in _EXACT_FOLDED or collapsed1 in _EXACT_FOLDED or collapsed2 in _EXACT_FOLDED:
            return True

        for stem in SUBSTRING_BANNED:
            if stem in token or stem in collapsed1 or stem in collapsed2:
                return True

    # Boşluk veya noktalama ile harf harf gizlenmiş küfürleri yakala (örn: "a m k", "s.i.k", "o.ç")
    # Yalnızca ardışık 1-2 harfli parçalar birleştirilir (normal kelimeler birleştirilmez)
    i = 0
    while i < len(tokens):
        if len(tokens[i]) <= 2:
            j = i
            parts = []
            while j < len(tokens) and len(tokens[j]) <= 2:
                parts.append(tokens[j])
                j += 1
            if len(parts) >= 2:
                joined = ''.join(parts)
                joined_c1 = _collapse_repeats(joined)
                joined_c2 = _collapse_repeats_max2(joined)
                if joined in _EXACT_FOLDED or joined_c1 in _EXACT_FOLDED or joined_c2 in _EXACT_FOLDED:
                    return True
                for stem in SUBSTRING_BANNED:
                    if stem in joined or stem in joined_c1 or stem in joined_c2:
                        return True
            i = j
        else:
            i += 1

    # Tamamen bitişik yazılmış uzun/kesin küfür köklerini kontrol et (örn: "s.i.k.t.i.r" gibi)
    compact = ''.join(tokens)
    compact_c1 = _collapse_repeats(compact)
    compact_c2 = _collapse_repeats_max2(compact)
    for stem in SUBSTRING_BANNED:
        if len(stem) >= 5 and (stem in compact or stem in compact_c1 or stem in compact_c2):
            return True

    return False


def contains_profanity(text: Optional[str]) -> bool:
    """Return True if text contains Turkish/English profanity or offensive slurs."""
    if not text or not text.strip():
        return False

    # Normal ve leet-speak çözülmüş biçimleri ayrı ayrı kontrol et
    folded_plain = _fold_text(text, decode_leet=False)
    if _check_tokens(folded_plain):
        return True

    folded_leet = _fold_text(text, decode_leet=True)
    if folded_leet != folded_plain and _check_tokens(folded_leet):
        return True

    return False
