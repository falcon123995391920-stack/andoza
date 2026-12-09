"""Imloni qoidalar va lug'at asosida tekshirish/tuzatish (AI ishlatilmaydi, internet kerak emas).

Faqat obyektivkada uchraydigan matn maydonlariga tegadi (lavozim, joy nomlari, tashkilot, mutaxassislik).
F.I.Sh., sana va raqamlarga tegmaydi. Lotinda yozilgan maydon: kirillga o'tkazib tuzatiladi, so'ng yangi lotin alifbosiga qaytariladi.
"""
from __future__ import annotations

import itertools
import re
from collections import defaultdict

import doclang
import spell_lex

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


# ---------------------------------------------------------------- lug'at dvigateli
# So'z ildizlari qo'shimchalar bilan kengaytiriladi; kiritilgan so'z "qiyosiy kalit" orqali topiladi:
# қ/к, ғ/г, ҳ/х, ў/у/о, ё/е harflari aralashib ketgan bo'lsa ham to'g'ri shakl topiladi.
VOW = set("аеёиоуўэюя")
SUF = ["", "и", "си", "ни", "ини", "сини", "нинг", "ининг", "сининг", "га", "ка", "қа", "ига", "сига", "да", "ида", "сида",
       "дан", "идан", "сидан", "лар", "лари", "ларни", "ларнинг", "ларига", "ларида", "ларидан", "ларини", "ларининг",
       "лик", "лиги", "ликка", "ликда", "ликни", "ли", "чи", "чиси", "чилар", "чилик", "чилиги", "ий", "ийлик", "ия",
       "ият", "ияти", "даги", "идаги", "сидаги", "ларидаги", "лаш", "лашув", "ловчи", "ишлар", "ча", "чада"]
PROTECT = {"кул", "хол", "ҳол", "тур", "тўр", "кўр", "кур", "дўст", "дуст", "тут", "тўй", "туй", "қўй", "куй", "бўл", "бул",
           "хон", "ҳон", "хат", "қат", "кат", "ёш", "еш", "бош"}      # ikkala yozilishi ham so'z bo'lishi mumkin
RU_ONLY = re.compile(r"[ыЫщЩ]")       # ruscha matn: lug'at ishlatilmaydi
_CONF = str.maketrans({"қ": "к", "ғ": "г", "ҳ": "х", "ў": "у"})


def _key(w: str) -> str:
    w = w.lower()
    for c in "ъь’ʼ'`":
        w = w.replace(c, "")
    return w.translate(_CONF)


def _keys(form: str) -> set:
    f = form.replace("ъ", "").replace("ь", "")
    opts = []
    for ch in f:
        if ch == "ў":
            opts.append(("у", "о"))
        elif ch == "ё":
            opts.append(("ё", "е", "йо"))
        else:
            opts.append((ch.translate(_CONF),))
    return {"".join(p) for p in itertools.product(*opts)}


FORMS: dict = {}                       # to'g'ri shakl (kichik harf) -> atoqli otmi
INDEX: dict = defaultdict(set)         # qiyosiy kalit -> to'g'ri shakllar
NEAR: dict = defaultdict(list)         # (birinchi harf, uzunlik) -> [(asosiy kalit, shakl)]


def _build():
    for raw in (spell_lex.COMMON + " " + spell_lex.PLACES).split():
        proper, alt = "^" in raw, "~" in raw
        stem = raw.strip("^~").lower()
        alt_stem = None
        if alt and stem.endswith("қ"):
            alt_stem = stem[:-1] + "ғ"
        elif stem.endswith("лик"):
            alt_stem = stem[:-1] + "г"
        for suf in SUF:
            base = alt_stem if (alt_stem and suf and suf[0] in VOW) else stem
            form = base + suf
            if form in FORMS and not proper:
                continue
            FORMS[form] = proper
            for k in _keys(form):
                INDEX[k].add(form)
            bk = _key(form)
            NEAR[(bk[0], len(bk))].append((bk, form))
    for k, v in spell_lex.RU_PLACES.items():
        FIX.setdefault(k, v)


def _d1(a: str, b: str) -> bool:
    """Orasidagi masofa aynan 1 (almashtirish, o'rin almashish, tushib qolgan/ortiqcha harf)."""
    la, lb = len(a), len(b)
    if a == b or abs(la - lb) > 1:
        return False
    if la == lb:
        d = [i for i in range(la) if a[i] != b[i]]
        return len(d) == 1 or (len(d) == 2 and d[1] == d[0] + 1 and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]])
    if la > lb:
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


def _lex_case(tok: str, form: str) -> str:
    if len(tok) > 1 and tok.isupper():
        return form.upper()
    if tok[:1].isupper() or FORMS.get(form):
        return form[:1].upper() + form[1:]
    return form


def lex_fix(tok: str, sugg=None):
    """Lug'at bo'yicha tuzatish. To'g'ri/noma'lum bo'lsa None. Aniq bitta moslik -> yangi so'z; yaqin moslik -> taklif."""
    lo = tok.lower()
    if len(lo) < 4 or lo in PROTECT:
        return None
    if lo in FORMS:
        if FORMS[lo] and tok[:1].islower():           # atoqli ot kichik harfda yozilgan
            return _lex_case(tok, lo)
        return None
    cands = INDEX.get(_key(lo))
    if cands:
        return _lex_case(tok, next(iter(cands))) if len(cands) == 1 else None
    if sugg is not None and len(lo) >= 7:
        k = _key(lo)
        found = set()
        for dl in (-1, 0, 1):
            for bk, form in NEAR.get((k[0], len(k) + dl), ()):
                if _d1(k, bk):
                    found.add(form)
        if len(found) == 1:
            sugg.append((tok, _lex_case(tok, next(iter(found)))))
    return None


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


def fix_cyr(s: str, cap_first=True, places=True, sugg=None):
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
    use_lex = not RU_ONLY.search(s)
    def word(m):
        t = m.group(0); n = FIX.get(t.lower())
        if n and n != t.lower() or (n and t != _case(t, n)):
            nw = _case(t, n)
            if nw != t:
                ch.append((t, nw)); return nw
        if use_lex:
            nw = lex_fix(t, sugg)
            if nw and nw != t:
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


def fix_field(s: str, cap_first=True, places=True, sugg=None):
    if not s or not re.search(r"[A-Za-zА-Яа-яЁёЎўҚқҒғҲҳŞşÇçÖöĞğ]", s):
        return s, []
    s, ch0 = _lookalike(s)                       # kirill so'z ichidagi lotin harflar (nusxalashdan)
    if ch0:
        new, ch = fix_field(s, cap_first, places, sugg)
        return new, ch0 + ch
    if _is_latin(s):
        c = doclang.lat_to_cyr(s)
        ls = [] if sugg is not None else None
        new, ch = fix_cyr(c, cap_first, places, ls)
        if ls:
            sugg.extend((doclang.cyr_to_lat(a), doclang.cyr_to_lat(b)) for a, b in ls)
        ch = [x for x in ch if x[0] != x[1]]
        if not ch and re.sub(r"\s+", " ", c.strip()) == c:
            return s, []
        return doclang.cyr_to_lat(new), [(doclang.cyr_to_lat(a), doclang.cyr_to_lat(b)) for a, b in ch]
    new, ch = fix_cyr(s, cap_first, places, sugg)
    return new, [x for x in ch if x[0] != x[1]]


# maydon nomi -> (birinchi harf bosh bo'ladimi, joy nomlari tekshiriladimi)
KEYS = {"position": (True, True), "birth_place": (True, True), "specialty": (False, False), "nationality": (False, False),
        "education": (False, False), "name": (True, True), "text": (True, True), "place": (True, True),
        "work": (True, True), "residence": (True, True), "langs_other": (False, False)}


def autofix(web):
    """Veb-shakldagi ma'lumotni tuzatadi. (yangi_ma'lumot, [(eski, yangi), ...], o'zgargan_maydonlar, [(so'z, taklif), ...])"""
    changes, sugg, n_fields = [], [], [0]

    def walk(o):
        if isinstance(o, dict):
            r = {}
            for k, v in o.items():
                if isinstance(v, str) and k in KEYS:
                    new, ch = fix_field(v, *KEYS[k], sugg=sugg)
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
    fixed_words = {a for a, _ in uniq}
    ss, su = set(), []
    for a, b in sugg:
        if a != b and a not in fixed_words and (a, b) not in ss:
            ss.add((a, b)); su.append((a, b))
    return out, uniq, n_fields[0], su[:12]


_LET = r"A-Za-zА-Яа-яЁёЎўҚқҒғҲҳŞşÇçÖöĞğ"


def apply_words(web, pairs):
    """Foydalanuvchi tasdiqlagan takliflarni qo'llaydi: faqat tekshiriladigan maydonlardagi to'liq so'zlar almashadi."""
    pairs = [(a, b) for a, b in pairs if a and b and len(a) <= 40 and len(b) <= 40]
    n = [0]

    def sub(v):
        for a, b in pairs:
            v2 = re.sub(r"(?<![%s])%s(?![%s])" % (_LET, re.escape(a), _LET), lambda m, b=b: b, v)
            if v2 != v:
                n[0] += 1; v = v2
        return v

    def walk(o):
        if isinstance(o, dict):
            return {k: (sub(v) if isinstance(v, str) and k in KEYS else walk(v)) for k, v in o.items()}
        if isinstance(o, list):
            return [walk(x) for x in o]
        return o

    return walk(web), n[0]


_build()
