"""Client for gasprisguiden.dk."""

from __future__ import annotations

import asyncio

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import BASE_URL
from .parser import PriceList, parse_municipalities, parse_price_list

TIMEOUT = ClientTimeout(total=60)


class GasPriceConnectionError(Exception):
    """The site could not be reached."""


def municipality_url(code: str) -> str:
    """Return the address of the page of a municipality."""
    return f"{BASE_URL}/{code}.html"


class GasPriceClient:
    """Fetch and parse pages.

    The pages are large (about 1.7 MB) and change a few times a month, so an
    unchanged price list is neither downloaded nor parsed again.
    """

    def __init__(self, session: ClientSession) -> None:
        """Initialize the client."""
        self._session = session
        self._cache: dict[str, tuple[str, PriceList]] = {}

    async def _get(self, url: str, etag: str | None = None) -> tuple[str | None, str]:
        """Return the page, or None if it still has the given ETag, and its ETag."""
        headers = {"If-None-Match": etag} if etag else {}
        try:
            async with self._session.get(
                url, headers=headers, timeout=TIMEOUT
            ) as response:
                if etag and response.status == 304:
                    return None, etag
                response.raise_for_status()
                text = await response.text(encoding="utf-8", errors="replace")
                return text, response.headers.get("ETag", "")
        except (ClientError, TimeoutError) as err:
            raise GasPriceConnectionError(
                f"Error fetching {url}: {err or type(err).__name__}"
            ) from err

    async def async_get_municipalities(self) -> dict[str, str]:
        """Return municipality names by code."""
        html, _ = await self._get(f"{BASE_URL}/")
        return await asyncio.to_thread(parse_municipalities, html or "")

    async def async_get_price_list(self, code: str) -> PriceList:
        """Return the current price list of a municipality."""
        etag, cached = self._cache.get(code, (None, None))
        html, new_etag = await self._get(municipality_url(code), etag)
        if html is None and cached is not None:
            return cached
        price_list = await asyncio.to_thread(parse_price_list, html or "")
        if new_etag:
            self._cache[code] = (new_etag, price_list)
        else:
            self._cache.pop(code, None)
        return price_list
