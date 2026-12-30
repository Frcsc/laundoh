import pytest

from app.services.pii import clean


@pytest.mark.parametrize(
    "text, expected",
    [
        ("My card 4111 1111 1111 1111 was blocked", "My card [CARD] was blocked"),
        ("card 4111-1111-1111-1111", "card [CARD]"),
        ("email me at jane.doe@example.co.uk please", "email me at [EMAIL] please"),
        ("my IBAN is GB82 WEST 1234 5698 7654 32", "my IBAN is [IBAN]"),
        ("IBAN GB82WEST12345698765432", "IBAN [IBAN]"),
    ],
)
def test_personal_data_is_replaced_with_labels(text, expected):
    assert clean(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "I paid 1500000 GMD on 12/05/2026",
        "reference 1234567812345678 is not a card",
        "my loan is 25,000 over 36 months at 4.5%",
        "what is the fee for account type GB12 standard?",
        "order number 2026123456",
        "call +44 7911 123456 or 07911 123456",
        "What is a savings account?",
    ],
)
def test_other_text_is_left_alone(text):
    assert clean(text) == text
