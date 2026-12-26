# Copyright 2026 StasonJatham
"""Bounded, per-instance HTTP budgets shared by discovery and polling."""

import asyncio
import logging
from collections import deque
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from http import HTTPStatus
from time import monotonic, time
from typing import Final

from aiohttp import (
    ClientConnectionError,
    ClientError,
    ClientResponse,
    ClientSession,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util.hass_dict import HassKey
from homeassistant.util.json import json_loads

VBB: Final = "https://v6.vbb.transport.rest/"
BVG: Final = "https://www.bvg.de/"
MAX_DIGITS = 12
MAX_BYTES: Final = 2 * 1024 * 1024
_LOG = logging.getLogger(__name__)


def retry_seconds(value: str) -> float:
    """Parse delay seconds or an HTTP date, ignoring invalid headers."""
    if value.isascii() and value.isdecimal() and len(value) <= MAX_DIGITS:
        return float(value)
    try:
        return max(0.0, parsedate_to_datetime(value).timestamp() - time())
    except (ValueError, TypeError, OverflowError, OSError):
        return 0.0


@dataclass
class Budget:
    """Serialize each provider so queued calls see a preceding 429."""

    limit: int
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    starts: deque[float] = field(default_factory=deque)
    until: float = 0
    delay: int = 0

    def reserve(self) -> None:
        """Consume a sliding-window slot or fail fast to the other provider."""
        now = monotonic()
        while self.starts and self.starts[0] <= now - 60:
            self.starts.popleft()
        if now < self.until or len(self.starts) >= self.limit:
            msg = "Provider cooling down"
            raise ClientError(msg)
        self.starts.append(now)

    def backoff(self, header: str = "") -> None:
        """Double the pause to 30 minutes and respect longer Retry-After."""
        self.delay = min(1800, max(120, self.delay * 2))
        pause = max(self.delay, retry_seconds(header))
        self.until = monotonic() + pause
        _LOG.warning("Transit provider on cooldown for %.0f s", pause)

    async def read(self, response: ClientResponse) -> object:
        """Handle throttling before decoding size-bounded JSON."""
        if response.status in {
            HTTPStatus.TOO_MANY_REQUESTS,
            HTTPStatus.SERVICE_UNAVAILABLE,
        }:
            self.backoff(response.headers.get("Retry-After", "").strip())
        if response.status != HTTPStatus.OK:
            msg = f"Upstream HTTP {response.status}"
            raise ClientError(msg)
        data = bytearray()
        async for chunk in response.content.iter_chunked(65536):
            data.extend(chunk)
            if len(data) > MAX_BYTES:
                msg = "Response size limit exceeded"
                raise ValueError(msg)
        return json_loads(data)


class Client:
    """Use HA's managed session without acquiring ownership of its lifetime."""

    def __init__(self, session: ClientSession) -> None:
        """Keep exactly two provider budgets."""
        self.session = session
        self.budgets = {VBB: Budget(30), BVG: Budget(10)}

    async def fetch(self, base: str, path: str, **params: str | int) -> object:
        """Only contact configured providers. Never follow a redirect."""
        budget = self.budgets[base]
        async with budget.lock:
            budget.reserve()
            started = monotonic()
            try:
                async with asyncio.timeout(9):
                    async with self.session.get(
                        base + path,
                        params=params,
                        allow_redirects=False,
                        headers={"Accept": "application/json", "Referer": BVG},
                    ) as response:
                        try:
                            result = await budget.read(response)
                        finally:
                            _LOG.debug(
                                "%s HTTP %d in %.0f ms",
                                "VBB" if base == VBB else "BVG",
                                response.status,
                                (monotonic() - started) * 1000,
                            )
            except (TimeoutError, ClientConnectionError):
                if budget.until <= monotonic():
                    budget.backoff()
                raise
            budget.delay = 0
            return result


_KEY: Final = HassKey[Client]("berlin_transit.client")


def client_for(hass: HomeAssistant) -> Client:
    """Reuse the same limits across entries, config flows and reloads."""
    if _KEY not in hass.data:
        hass.data[_KEY] = Client(async_get_clientsession(hass))
    return hass.data[_KEY]
