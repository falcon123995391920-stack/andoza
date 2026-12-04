"""Imloni qoidalar va lug'at asosida tekshirish/tuzatish (AI ishlatilmaydi, internet kerak emas).

Faqat obyektivkada uchraydigan matn maydonlariga tegadi (lavozim, joy nomlari, tashkilot, mutaxassislik).
F.I.Sh., sana va raqamlarga tegmaydi. Lotinda yozilgan maydon: kirillga o'tkazib tuzatiladi, so'ng yangi lotin alifbosiga qaytariladi.
"""
from __future__ import annotations

import re

import doclang

WORD = re.compile(r"[А-Яа-яЁёЎўҚқҒғҲҳ]+")

# kichik harfda yoziladi: noto'g'ri -> to'g'ri
FIX = {}
def _add(pairs):
    for wrong, right in pairs.items():
        for w in wrong.split("|"):
            FIX[w] = right

_add({
 # ҳоким / ҳокимлик
 "хоким|ҳокимм": "ҳоким", "хокими": "ҳокими", "хокимлик": "ҳокимлик", "хокимлиги": "ҳокимлиги", "хокимлигининг": "ҳокимлигининг",
 "хокимлигида": "ҳокимлигида", "хокимлигига": "ҳокимлигига", "хокимлигидаги": "ҳокимлигидаги", "хокимининг": "ҳокимининг",
 "хокимига": "ҳокимига", "хокимияти": "ҳокимияти", "хокимият": "ҳокимият", "хокимларининг": "ҳокимларининг",
 # шаҳар
 "шахар": "шаҳар", "шахри": "шаҳри", "шахрида": "шаҳрида", "шахрининг": "шаҳрининг", "шахарда": "шаҳарда",
 # қишлоқ, хўжалик
 "кишлок|қишлок|кишлоқ": "қишлоқ", "кишлоги|қишлоги": "қишлоғи", "кишлогида": "қишлоғида",
 "хужалиги|ҳўжалиги|ҳужалиги": "хўжалиги", "хужалик|ҳўжалик": "хўжалик", "хужалигининг": "хўжалигининг",
 # бўлим, бошқарма, бошлиқ
 "булим": "бўлим", "булими": "бўлими", "булимнинг": "бўлимнинг", "булимига": "бўлимига", "булимида": "бўлимида", "булимлари": "бўлимлари",
 "бошкарма": "бошқарма", "бошкармаси": "бошқармаси", "бошкармасининг": "бошқармасининг", "бошкармасида": "бошқармасида",
 "бошкармалари": "бошқармалари", "бошкарув": "бошқарув", "бошкаруви": "бошқаруви",
 "бошлиги": "бошлиғи", "бошлигининг": "бошлиғининг", "бошлигига": "бошлиғига",
 "рахбар": "раҳбар", "рахбари": "раҳбари", "рахбарият": "раҳбарият", "рахбарининг": "раҳбарининг",
 # ўринбосар
 "уринбосари": "ўринбосари", "урнбосари": "ўринбосари", "ўринбасари|уринбасари": "ўринбосари", "уринбосар": "ўринбосар",
 # таълим
 "укитувчи": "ўқитувчи", "укитувчиси": "ўқитувчиси", "укувчи": "ўқувчи", "укиш": "ўқиш", "укув": "ўқув", "ўкув": "ўқув", "ўкитувчи": "ўқитувчи",
 "урта": "ўрта", "урта-махсус": "ўрта-махсус", "сирткий|сиртки|сирткы": "сиртқи",
 # иқтисод, ҳисоб
 "иктисод": "иқтисод", "иктисодчи": "иқтисодчи", "иктисодиёт": "иқтисодиёт", "иктисодиёти": "иқтисодиёти",
 "хисобчи": "ҳисобчи", "хисоб": "ҳисоб", "хисобот": "ҳисобот", "хисоботи": "ҳисоботи", "хисобга": "ҳисобга",
 "хужжат": "ҳужжат", "хужжатлар": "ҳужжатлар", "хужжатлари": "ҳужжатлари",
 "хуқуқ|хукук|хукуқ|ҳукук": "ҳуқуқ", "хукукшунос|хуқуқшунос": "ҳуқуқшунос", "хукукий|хуқуқий": "ҳуқуқий",
 "мухандис": "муҳандис", "мухандиси": "муҳандиси", "мухандислик": "муҳандислик",
 "маслахат": "маслаҳат", "маслахатчи": "маслаҳатчи", "маслахатчиси": "маслаҳатчиси",
 "тахлил": "таҳлил", "тахлилчи": "таҳлилчи", "тахлилий": "таҳлилий",
 "хамшира": "ҳамшира", "хайдовчи": "ҳайдовчи", "хамкорлик": "ҳамкорлик", "харбий": "ҳарбий",
 "ҳалқ": "халқ", "ҳизмат": "хизмат", "ҳодим": "ходим", "ҳодими": "ходими", "ҳодимлар": "ходимлар", "ҳавфсизлик": "хавфсизлик",
 "мутахасис|мутаххасис": "мутахассис", "мутахасиси|мутаххасиси": "мутахассиси",
 "малумот|маьлумот": "маълумот", "мамурий|маьмурий": "маъмурий", "мамурият": "маъмурият",
 "чикариш": "чиқариш", "куйи": "қуйи", "солик": "солиқ", "солиги": "солиғи", "кумита|кўмита|қумита": "қўмита", "кумитаси|кўмитаси": "қўмитаси",
 "тугилган": "туғилган", "болим": "бўлим", "болими": "бўлими", "болимлари": "бўлимлари", "йетакчи": "етакчи", "бош-мутахассис": "бош мутахассис",
 # номлар
 "узбекистон": "Ўзбекистон", "ўзбекистон": "Ўзбекистон", "узбекистонда": "Ўзбекистонда", "узбек": "ўзбек",
 "ташкент": "Тошкент", "самарканд": "Самарқанд", "андижан": "Андижон", "фаргона|фергана": "Фарғона", "хорезм": "Хоразм",
 "кашкадарья": "Қашқадарё", "сурхандарья": "Сурхондарё", "сирдарья": "Сирдарё", "джизак": "Жиззах", "жизак": "Жиззах",
 "каракалпакстан": "Қорақалпоғистон", "коканд": "Қўқон", "маргилан": "Марғилон", "навои": "Навоий", "бухара": "Бухоро",
})

KEYS_PLACE = ("вилояти", "вилоят", "тумани", "туман", "шаҳри", "шаҳар")
NOT_PLACE = {"ва", "ёки", "ҳамда", "бу", "шу", "ушбу", "мазкур", "ўша", "ҳар", "бошқа", "барча", "қайси", "марказий",
             "ҳудудий", "туман", "шаҳар", "вилоят", "қишлоқ", "ички", "ташқи", "давлат", "бир"}
LOOK = {"a": "а", "c": "с", "e": "е", "o": "о", "p": "р", "x": "х", "y": "у", "A": "А", "B": "В", "C": "С", "E": "Е",
        "H": "Н", "K": "К", "M": "М", "O": "О", "P": "Р", "T": "Т", "X": "Х"}
CYR = re.compile(r"[А-Яа-яЁёЎўҚқҒғҲҳ]")


def _case(tok: str, new: str) -> str:
    if len(tok) > 1 and tok.isupper():
        return new.upper()
    if tok[:1].isupper():
        return new[:1].upper() + new[1:]
    return new


def fix_cyr(s: str, cap_first=True, places=True):
    """Kirill matnni tuzatadi. (yangi_matn, [(eski, yangi), ...])"""
    ch = []
    out = s
    # 1) lotin o'xshash harflar kirill so'z ichida
    def look(m):
        w = m.group(0)
        if CYR.search(w) and any(c in LOOK for c in w):
            nw = "".join(LOOK.get(c, c) for c in w)
            ch.append((w, nw))
            return nw
        return w
    out = re.sub(r"[A-Za-zА-Яа-яЁёЎўҚқҒғҲҳ]+", look, out)
    # 2) "ўрин босари" -> "ўринбосари"
    def merge(m):
        ch.append((m.group(0), _case(m.group(0), "ўринбосари")))
        return _case(m.group(0), "ўринбосари")
    out = re.sub(r"\b[ЎўУу]р[иы]н\s+босари", merge, out)
    # 3) lug'at
    def word(m):
        t = m.group(0); n = FIX.get(t.lower())
        if n and n != t.lower() or (n and t != _case(t, n)):
            nw = _case(t, n)
            if nw != t:
                ch.append((t, nw)); return nw
        return t
    out = WORD.sub(word, out)
    # 4) takroriy so'z
    def dup(m):
        ch.append((m.group(0), m.group(1))); return m.group(1)
    out = re.sub(r"\b([А-Яа-яЁёЎўҚқҒғҲҳ]{3,})\s+\1\b", dup, out, flags=re.I)
    # 5) tirnoq
    if out.count('"') >= 2 and out.count('"') % 2 == 0:
        parts = out.split('"'); res = parts[0]
        for i, p in enumerate(parts[1:], 1):
            res += ("«" if i % 2 else "»") + p
        ch.append(('"…"', "«…»")); out = res
    # 6) probel va tinish belgilari
    before = out
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r"\s+([,;:)])", r"\1", out)
    out = re.sub(r"\(\s+", "(", out)
    out = re.sub(r"([,;])(?=[A-Za-zА-Яа-яЁёЎўҚқҒғҲҳ«])", r"\1 ", out)
    out = out.strip()
    if out != before.strip() or out != before:
        if out != before:
            ch.append(("␣", "␣"))   # probel tuzatildi (ko'rsatilmaydi)
    # 7) joy nomlari bosh harfda
    if places:
        toks = list(re.finditer(r"[А-Яа-яЁёЎўҚқҒғҲҳ]+", out)); res = []; last = 0
        for i, m in enumerate(toks):
            if m.group(0).lower() in KEYS_PLACE and i:
                pm = toks[i - 1]; pw = pm.group(0)
                gap = out[pm.end():m.start()]
                if pw[0].islower() and len(pw) > 2 and pw.lower() not in NOT_PLACE and gap.strip() == "" :
                    res.append((pm.start(), pm.start() + 1, pw[0].upper())); ch.append((pw, pw[0].upper() + pw[1:]))
        for a, b, rep in reversed(res):
            out = out[:a] + rep + out[b:]
    # 8) birinchi harf bosh
    if cap_first and out and out[0].isalpha() and out[0].islower():
        ch.append((out.split()[0] if out.split() else out[0], out[0].upper() + out.split()[0][1:] if out.split() else out[0].upper()))
        out = out[0].upper() + out[1:]
    return out, ch


def _is_latin(s: str) -> bool:
    lat = len(re.findall(r"[A-Za-zŞşÇçÖöĞğ]", s)); cy = len(CYR.findall(s))
    return lat > cy


def _lookalike(s: str):
    ch = []
    def look(m):
        w = m.group(0)
        if CYR.search(w) and any(c in LOOK for c in w):
            nw = "".join(LOOK.get(c, c) for c in w); ch.append((w, nw)); return nw
        return w
    return re.sub(r"[A-Za-zА-Яа-яЁёЎўҚқҒғҲҳ]+", look, s), ch


def fix_field(s: str, cap_first=True, places=True):
    if not s or not re.search(r"[A-Za-zА-Яа-яЁёЎўҚқҒғҲҳŞşÇçÖöĞğ]", s):
        return s, []
    s, ch0 = _lookalike(s)                       # kirill so'z ichidagi lotin harflar (nusxalashdan)
    if ch0:
        new, ch = fix_field(s, cap_first, places)
        return new, ch0 + ch
    if _is_latin(s):
        c = doclang.lat_to_cyr(s)
        new, ch = fix_cyr(c, cap_first, places)
        ch = [x for x in ch if x[0] != x[1]]
        if not ch and re.sub(r"\s+", " ", c.strip()) == c:
            return s, []
        return doclang.cyr_to_lat(new), [(doclang.cyr_to_lat(a), doclang.cyr_to_lat(b)) for a, b in ch]
    new, ch = fix_cyr(s, cap_first, places)
    return new, [x for x in ch if x[0] != x[1]]


# maydon nomi -> (birinchi harf bosh bo'ladimi, joy nomlari tekshiriladimi)
KEYS = {"position": (True, True), "birth_place": (True, True), "specialty": (False, False), "nationality": (False, False),
        "education": (False, False), "name": (True, True), "text": (True, True), "place": (True, True),
        "work": (True, True), "residence": (True, True), "langs_other": (False, False)}


def autofix(web):
    """Veb-shakldagi ma'lumotni tuzatadi. (yangi_ma'lumot, [(eski, yangi), ...])"""
    changes, n_fields = [], [0]

    def walk(o):
        if isinstance(o, dict):
            r = {}
            for k, v in o.items():
                if isinstance(v, str) and k in KEYS:
                    new, ch = fix_field(v, *KEYS[k])
                    changes.extend(ch); r[k] = new
                    n_fields[0] += new != v
                else:
                    r[k] = walk(v)
            return r
        if isinstance(o, list):
            return [walk(x) for x in o]
        return o

    out = walk(web)
    seen, uniq = set(), []
    for a, b in changes:
        if a != b and (a, b) not in seen and a != "␣":
            seen.add((a, b)); uniq.append((a, b))
    return out, uniq, n_fields[0]
