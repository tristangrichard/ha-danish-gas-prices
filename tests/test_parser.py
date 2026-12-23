"""Tests for the parser."""

from datetime import date

import pytest

from custom_components.danish_gas_prices.parser import (
    ParseError,
    parse_date,
    parse_municipalities,
    parse_number,
    parse_price_list,
    supplier_id_from_url,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("10,39 kr.", 10.39),
        ("14,8 kr.", 14.8),
        ("0 kr.", 0.0),
        ("2051,44 kr.", 2051.44),
        ("2.051,44 kr.", 2051.44),
        ("2.051 kr.", 2051.0),
        ("10.39 kr.", 10.39),
        ("-1,5 kr.", -1.5),
        ("kr.", None),
        ("", None),
    ],
)
def test_parse_number(text, expected):
    assert parse_number(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("11 december, 2026", date(2026, 12, 11)),
        ("1. Maj 2026", date(2026, 5, 1)),
        ("31 februar, 2026", None),
        ("11 foo, 2026", None),
        ("", None),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text) == expected


def test_supplier_id():
    assert supplier_id_from_url("https://signup.dccenergi.dk/gas?x=1") == "dccenergi.dk"
    assert supplier_id_from_url("") is None


def test_municipalities(index_html):
    municipalities = parse_municipalities(index_html)
    assert len(municipalities) == 85
    assert municipalities["851"] == "Aalborg"
    with pytest.raises(ParseError):
        parse_municipalities("<html></html>")


def test_price_list(page_html):
    prices = parse_price_list(page_html)
    assert prices.published == date(2026, 12, 11)
    assert len(prices.products) == 23
    assert len(prices.suppliers()) == 11
    # Every supplier has a proper name.
    assert not [n for i, n in prices.suppliers().items() if n == i]

    product = prices.find("dccenergi.dk", "variabel intro 6 måneder")
    assert product.supplier == "DCC Energi"
    assert product.binding_period == "5 måneder"
    assert product.gas_price == 10.39
    assert product.total_price == 14.8
    assert product.system_tariff == 2051.44
    assert product.mandatory_fees == 0
    assert product.subscription == 0
    assert prices.find("ok.dk", "Variabel Intro 6 måneder") is None


def test_same_product_name_at_two_suppliers(page_html):
    prices = parse_price_list(page_html)
    assert prices.find("norlys.dk", "FlexGas").total_price == 15.15
    assert prices.find("enly.dk", "FlexGas").total_price == 15.76


def test_changed_page(page_html):
    with pytest.raises(ParseError):
        parse_price_list(page_html.replace("Samlet pris", "Noget andet"))
    with pytest.raises(ParseError):
        parse_price_list("")
