"""Fixtures for the tests."""

from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.danish_gas_prices.const import DOMAIN

FIXTURES = Path(__file__).parent / "fixtures"
INDEX_URL = "https://gasprisguiden.dk/"
PAGE_URL = "https://gasprisguiden.dk/851.html"
PRODUCT = "OK Gas Variabelpris"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load the integration from this repository."""


@pytest.fixture
def index_html() -> str:
    """Return the front page."""
    return (FIXTURES / "index.html").read_text(encoding="utf-8")


@pytest.fixture
def page_html() -> str:
    """Return the page of Aalborg."""
    return (FIXTURES / "851.html").read_text(encoding="utf-8")


@pytest.fixture
def entry(hass) -> MockConfigEntry:
    """Return an entry that is added to Home Assistant."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Gaspris",
        unique_id=f"851_ok.dk_{PRODUCT.casefold()}",
        data={"municipality": "851", "supplier": "ok.dk", "product": PRODUCT},
    )
    entry.add_to_hass(hass)
    return entry
