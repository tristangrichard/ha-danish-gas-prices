"""Parse the pages of gasprisguiden.dk.

This module does not depend on Home Assistant.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
import re
from urllib.parse import urlsplit

# The site shows the supplier only as a logo, so the name is derived from the
# domain that the logo links to. An unknown supplier is shown by its domain.
SUPPLIER_NAMES = {
    "andelenergi.dk": "Andel Energi",
    "danskenergiforsyning.com": "Dansk Energiforsyning",
    "dccenergi.dk": "DCC Energi",
    "energifyn.dk": "Energi Fyn",
    "enly.dk": "Enly",
    "norlys.dk": "Norlys",
    "ok.dk": "OK",
    "orsted.dk": "Ørsted",
    "skenergi.dk": "SK Energi",
    "stromlinet.dk": "Strømlinet",
    "trygenergi.dk": "TrygEnergi",
}

MONTHS = (
    "januar",
    "februar",
    "marts",
    "april",
    "maj",
    "juni",
    "juli",
    "august",
    "september",
    "oktober",
    "november",
    "december",
)

# Start of the column header -> field. Matching on the header keeps the values
# right if the columns are ever reordered.
COLUMNS = {
    "leverandør": "supplier",
    "produkt": "product",
    "bindingsperiode": "binding_period",
    "gaspris": "gas_price",
    "samlet pris": "total_price",
    "systemtarif": "system_tariff",
    "obl. gebyrer": "mandatory_fees",
    "abonnement": "subscription",
}

_MUNICIPALITY_LINK = re.compile(r"^(?:\./)?(\d{3})\.html$")
_DATE = re.compile(r"(\d{1,2})\.?\s+([a-z]+),?\s+(\d{4})")
_NUMBER = re.compile(r"-?\d[\d.]*(?:,\d+)?")
_DOT_THOUSANDS = re.compile(r"-?\d{1,3}(?:\.\d{3})+")


class ParseError(Exception):
    """The page does not have the expected structure."""


@dataclass(frozen=True, slots=True)
class GasProduct:
    """One row of the price table. Prices are in DKK and include VAT."""

    supplier_id: str
    supplier: str
    product: str
    binding_period: str | None
    gas_price: float | None
    total_price: float | None
    system_tariff: float | None
    mandatory_fees: float | None
    subscription: float | None


@dataclass(frozen=True, slots=True)
class PriceList:
    """The price table of one municipality."""

    published: date | None
    products: tuple[GasProduct, ...]

    def find(self, supplier_id: str, product: str) -> GasProduct | None:
        """Return a product, ignoring differences in case."""
        wanted = product.casefold()
        for item in self.products:
            if item.supplier_id == supplier_id and item.product.casefold() == wanted:
                return item
        return None

    def suppliers(self) -> dict[str, str]:
        """Return supplier names by supplier ID."""
        return {item.supplier_id: item.supplier for item in self.products}


def parse_number(text: str) -> float | None:
    """Parse a Danish formatted amount such as '2.051,44 kr.'."""
    if not (match := _NUMBER.search(text)):
        return None
    number = match.group().rstrip(".")
    if "," in number or _DOT_THOUSANDS.fullmatch(number):
        number = number.replace(".", "").replace(",", ".")
    try:
        return float(number)
    except ValueError:
        return None


def parse_date(text: str) -> date | None:
    """Parse a Danish date such as '11 december, 2026'."""
    if not (match := _DATE.search(text.lower())):
        return None
    day, month, year = match.groups()
    try:
        return date(int(year), MONTHS.index(month) + 1, int(day))
    except ValueError:
        return None


def supplier_id_from_url(url: str) -> str | None:
    """Return the registrable domain of a supplier's link."""
    host = urlsplit(url.strip()).hostname
    return ".".join(host.split(".")[-2:]) if host else None


@dataclass(slots=True)
class _Cell:
    text: list[str] = field(default_factory=list)
    href: str | None = None

    @property
    def value(self) -> str:
        return " ".join("".join(self.text).split())


class _PageParser(HTMLParser):
    """Collect the links, the tables and the date of a page."""

    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, _Cell]] = []
        self.tables: list[list[list[_Cell]]] = []
        self.date = _Cell()
        self._cell: _Cell | None = None
        self._link: _Cell | None = None
        self._date_tag: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self.tables[-1].append([])
        elif tag in ("td", "th") and self.tables and self.tables[-1]:
            self._cell = _Cell()
            self.tables[-1][-1].append(self._cell)
        elif tag == "a":
            href = dict(attrs).get("href") or ""
            self._link = _Cell()
            self.links.append((href, self._link))
            if self._cell is not None and self._cell.href is None:
                self._cell.href = href
        elif "date" in (dict(attrs).get("class") or "").split():
            self._date_tag = tag

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th"):
            self._cell = None
        elif tag == "a":
            self._link = None
        elif tag == self._date_tag:
            self._date_tag = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.text.append(data)
        if self._link is not None:
            self._link.text.append(data)
        if self._date_tag:
            self.date.text.append(data)


def _parse_page(html: str) -> _PageParser:
    parser = _PageParser()
    parser.feed(html)
    parser.close()
    return parser


def parse_municipalities(html: str) -> dict[str, str]:
    """Return municipality names by code from the front page."""
    municipalities = {
        match.group(1): link.value
        for href, link in _parse_page(html).links
        if (match := _MUNICIPALITY_LINK.match(href)) and link.value
    }
    if not municipalities:
        raise ParseError("No municipalities found on the front page")
    return municipalities


def _map_columns(header: list[_Cell]) -> dict[str, int]:
    columns: dict[str, int] = {}
    for index, cell in enumerate(header):
        title = cell.value.lower()
        for prefix, name in COLUMNS.items():
            if title.startswith(prefix):
                columns.setdefault(name, index)
    return columns


def parse_price_list(html: str) -> PriceList:
    """Return the price table from the page of a municipality."""
    page = _parse_page(html)
    for table in page.tables:
        if not table:
            continue
        columns = _map_columns(table[0])
        if len(columns) == len(COLUMNS):
            break
    else:
        raise ParseError("No price table with the expected columns found")

    products: list[GasProduct] = []
    for row in table[1:]:
        if len(row) < len(table[0]):
            continue
        cells = {name: row[index] for name, index in columns.items()}
        supplier_text = cells["supplier"].value
        supplier_id = supplier_id_from_url(cells["supplier"].href or "") or (
            supplier_text.casefold()
        )
        product = cells["product"].value
        if not supplier_id or not product:
            continue
        products.append(
            GasProduct(
                supplier_id=supplier_id,
                supplier=SUPPLIER_NAMES.get(supplier_id)
                or supplier_text
                or supplier_id,
                product=product,
                binding_period=cells["binding_period"].value or None,
                gas_price=parse_number(cells["gas_price"].value),
                total_price=parse_number(cells["total_price"].value),
                system_tariff=parse_number(cells["system_tariff"].value),
                mandatory_fees=parse_number(cells["mandatory_fees"].value),
                subscription=parse_number(cells["subscription"].value),
            )
        )
    if not products:
        raise ParseError("The price table is empty")
    return PriceList(published=parse_date(page.date.value), products=tuple(products))
