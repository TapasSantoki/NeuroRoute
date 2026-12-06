"""Local support checks for questions that explicitly name their source entity."""
import re
import calendar

EVENT = r"(?:build weekend|hackathon|summit|festival|conference|weekend|workshop|expo|symposium|tournament|convention|meetup)"
PROPER = r"[A-Z][\w'-]*"
EVENT_NAME = re.compile(rf"\b((?:{PROPER}\s+){{1,5}}(?i:{EVENT}))\b")
ATTRIBUTE = r"(?:registration|admission|tickets?|fees?|deadline|venue|location|price)"
REGISTER = re.compile(r"\b(?:regist\w*|sign[- ]?ups?|enrol\w*)\b", re.I)
CUTOFF = re.compile(r"\b(?:deadlines?|clos\w*|ends?|until|cutoff|due|by)\b", re.I)
FACT_TERMS = (
    (r"\b(?:fees?|price|cost|how much)\b", r"\b(?:fees?|prices?|costs?|free|usd|inr|dollars?|rupees?)\b|[$₹]"),
    (r"\b(?:venue|location|where)\b", r"\b(?:venue|location|held|located|hall|room|center|centre|campus|online|at)\b"),
)
MONTH = "|".join(calendar.month_name[1:] + calendar.month_abbr[1:])


def calendar_days(text):
    days = set()
    for month, day in re.findall(rf"\b({MONTH})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", text, re.I):
        days.add((month[:3].lower(), int(day)))
    for day, month in re.findall(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({MONTH})\b", text, re.I):
        days.add((month[:3].lower(), int(day)))
    return days


def normalize(text):
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def named_subjects(question):
    names = EVENT_NAME.findall(question)
    initial = re.match(rf"^(?:the )?((?:[\w'-]+ ){{1,4}}{EVENT})\b", question, re.I)
    if initial and not re.match(r"^(?:who|when|where|what|which|does|is|can)\b", question, re.I):
        names.append(initial[1])
    names += re.findall(rf"\b((?:{PROPER} ){{1,4}}{PROPER}) (?=(?:event |company )?{ATTRIBUTE}\b)", question)
    names += re.findall(rf"(?i:\b(?:does|did|is) )([A-Z][\w-]*)(?:['’]s)? (?={ATTRIBUTE}\b)", question)
    names += re.findall(rf"\b([A-Z][\w-]+)['’]s (?={ATTRIBUTE}\b)", question)
    # Attribute first, including lowercase names and single-word brands.
    if re.search(rf"\b{ATTRIBUTE}\b", question, re.I):
        names += re.findall(rf"(?i:\b(?:for|at|of) (?:the )?)({PROPER}(?: {PROPER}){{0,4}})(?=[?.,!]|$)", question)
        names += re.findall(rf"\b(?:for|at|of|does) (?:the )?([\w'-]+(?: [\w'-]+){{0,3}} {EVENT})(?= [\w]*registration|[?.!]|$)", question, re.I)
    cleaned = (re.sub(r"^(?:(?:The|At|For|Does|Is|Can|When|Will)\s+)+", "", n) for n in names)
    return tuple(dict.fromkeys(normalize(n) for n in cleaned if n))


def contains(text, name):
    return " " + normalize(name) + " " in " " + normalize(text) + " "


def scoped_passages(question, passages):
    names = named_subjects(question)
    if not names:
        return passages, None
    deadline = CUTOFF.search(question) or re.search(r"\blast (?:day|date)\b", question, re.I)
    fact_terms = [terms for request, terms in FACT_TERMS if re.search(request, question, re.I)]
    eligible = []
    identified = False
    for p in passages:
        # Only the built-in handbook has an authoritative top-level source_scope.
        # Use its short event name when the user calls a Build Weekend a hackathon.
        scope = (p.source_scope or "").split("|")[0].strip()
        alias = re.sub(r"\bbuild weekend$", "hackathon", normalize(scope)) if scope else ""
        header = p.title if EVENT_NAME.search(p.title) else " ".join((scope, p.document, p.title))
        active = all(contains(header, n) or (n == alias and contains(header, scope)) for n in names)
        sentences = re.split(r"(?<=[.!?;])\s+|\n+", p.text)
        matched = []
        for sentence in sentences:
            mentions = named_subjects(sentence)
            explicit = all(contains(sentence, n) for n in names)
            if mentions or explicit:
                competing = any(n not in names and n not in (normalize(scope), alias) for n in mentions)
                active = explicit and (not competing or bool(re.search(r"\b(?:also known as|aka)\b", sentence, re.I)))
            identified |= active
            if not active:
                continue
            if deadline and not CUTOFF.search(sentence):
                continue
            if deadline and REGISTER.search(question) and not REGISTER.search(sentence):
                competing_task = re.search(r"\b(?:submission|poster|payment|proposal|checkout)\b", sentence, re.I)
                if not REGISTER.search(p.title) or competing_task:
                    continue
            if any(not re.search(terms, sentence, re.I) for terms in fact_terms):
                continue
            matched.append(sentence)
        if matched:
            # Preserve the resolved identity even when the supporting sentence
            # uses an implicit subject inherited from a heading or preceding text.
            resolved = ", ".join(names)
            scope_note = f"{scope} (requested as {resolved})" if scope else resolved
            eligible.append(p.model_copy(update={"text": " ".join(matched), "source_scope": scope_note}))
    return eligible, None if eligible else ("attribute_absent" if identified else "subject_absent")
