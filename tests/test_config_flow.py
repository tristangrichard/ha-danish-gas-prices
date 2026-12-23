"""Tests for the config flow."""

import pytest

from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er

from custom_components.danish_gas_prices.const import DOMAIN

from .conftest import INDEX_URL, PAGE_URL, PRODUCT


@pytest.fixture(autouse=True)
def pages(aioclient_mock, index_html, page_html):
    """Serve the pages."""
    aioclient_mock.get(INDEX_URL, text=index_html)
    aioclient_mock.get(PAGE_URL, text=page_html)


async def _start(hass):
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})


async def _choose(hass, result, *inputs):
    for user_input in inputs:
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input
        )
    return result


async def test_full_flow(hass):
    result = await _start(hass)
    assert result["step_id"] == "user"
    result = await _choose(
        hass,
        result,
        {"municipality": "851"},
        {"supplier": "ok.dk"},
    )
    assert result["step_id"] == "product"
    options = result["data_schema"].schema["product"].config["options"]
    assert {"value": PRODUCT, "label": f"{PRODUCT} (15.22 DKK/m³)"} in options
    assert len(options) == 2

    result = await _choose(hass, result, {"product": PRODUCT}, {"name": "Gaspris"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Gaspris"
    assert result["data"] == {
        "municipality": "851",
        "supplier": "ok.dk",
        "product": PRODUCT,
    }
    await hass.async_block_till_done()
    assert hass.states.get("sensor.gaspris").state == "15.22"


async def test_already_configured(hass, entry):
    result = await _choose(
        hass,
        await _start(hass),
        {"municipality": "851"},
        {"supplier": "ok.dk"},
        {"product": PRODUCT},
    )
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("response", "reason"),
    [({"status": 500}, "cannot_connect"), ({"text": ""}, "invalid_page")],
)
async def test_front_page_errors(hass, aioclient_mock, response, reason):
    aioclient_mock.clear_requests()
    aioclient_mock.get(INDEX_URL, **response)
    result = await _start(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason


@pytest.mark.parametrize(
    ("response", "error"),
    [({"status": 500}, "cannot_connect"), ({"text": ""}, "invalid_page")],
)
async def test_price_page_errors(hass, aioclient_mock, page_html, response, error):
    result = await _start(hass)
    aioclient_mock.clear_requests()
    aioclient_mock.get(PAGE_URL, **response)
    result = await _choose(hass, result, {"municipality": "851"})
    assert result["errors"] == {"base": error}

    aioclient_mock.clear_requests()
    aioclient_mock.get(PAGE_URL, text=page_html)
    result = await _choose(hass, result, {"municipality": "851"})
    assert result["step_id"] == "supplier"


async def test_reconfigure_keeps_entities(hass, entry):
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    before = {
        e.entity_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)
    }

    result = await _choose(
        hass,
        await entry.start_reconfigure_flow(hass),
        {"municipality": "851"},
        {"supplier": "norlys.dk"},
        {"product": "FlexGas"},
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert hass.states.get("sensor.gaspris").state == "15.15"
    assert before == {
        e.entity_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
