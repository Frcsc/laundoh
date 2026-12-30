import re

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,30}\b")
CARD = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")


def _passes_luhn(digits: str) -> bool:
    total = 0
    for position, digit in enumerate(reversed(digits)):
        value = int(digit)
        if position % 2:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def _is_iban(candidate: str) -> bool:
    compact = candidate.replace(" ", "")
    rearranged = compact[4:] + compact[:4]
    number = "".join(str(int(char, 36)) for char in rearranged)
    return int(number) % 97 == 1


def _replace_ibans(text: str) -> str:
    return IBAN.sub(
        lambda match: "[IBAN]" if _is_iban(match.group()) else match.group(), text
    )


def _replace_cards(text: str) -> str:
    def replace(match: re.Match) -> str:
        digits = re.sub(r"\D", "", match.group())
        return "[CARD]" if _passes_luhn(digits) else match.group()

    return CARD.sub(replace, text)


DETECTORS = [
    lambda text: EMAIL.sub("[EMAIL]", text),
    _replace_ibans,
    _replace_cards,
]


def clean(text: str) -> str:
    for detector in DETECTORS:
        text = detector(text)
    return text
