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

    last_status: int | None = None
    last_ms: float | None = None
    last_error: str | None = None

    def remaining(self) -> int:
        """Count local slots without reserving one."""
        cutoff = monotonic() - 60
        while self.starts and self.starts[0] <= cutoff:
            self.starts.popleft()
        return self.limit - len(self.starts)

    def reserve(self) -> None:
        """Consume a sliding-window slot or fail fast to the other provider."""
        now = monotonic()
        if now < self.until or not self.remaining():
            msg = "Provider cooling down"
            raise ClientError(msg)
        self.starts.append(now)

    def backoff(self, header: str = "") -> None:
        """Double the pause to 30 minutes and respect longer Retry-After."""
        self.delay = min(1800, max(120, self.delay * 2))
        pause = max(self.delay, retry_seconds(header))
        self.until = monotonic() + pause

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
            provider = "VBB" if base == VBB else "BVG"
            try:
                budget.reserve()
            except ClientError:
                _LOG.debug(
                    "%s skipped, remaining=%d/%d, cooldown=%.1f s",
                    provider,
                    budget.remaining(),
                    budget.limit,
                    max(0, budget.until - monotonic()),
                )
                raise
            status = None
            error = None
            started = monotonic()
            try:
                async with asyncio.timeout(9):
                    async with self.session.get(
                        base + path,
                        params=params,
                        allow_redirects=False,
                        headers={"Accept": "application/json", "Referer": BVG},
                    ) as response:
                        status = response.status
                        result = await budget.read(response)
            except (
                asyncio.CancelledError,
                TimeoutError,
                ClientError,
                ValueError,
            ) as exc:
                error = type(exc).__name__
                if (
                    isinstance(exc, (TimeoutError, ClientConnectionError))
                    and budget.until <= monotonic()
                ):
                    budget.backoff()
                raise
            finally:
                budget.last_status = status
                budget.last_ms = round((monotonic() - started) * 1000, 1)
                budget.last_error = error
                _LOG.debug(
                    "%s HTTP %s in %.1f ms, error=%s, remaining=%d/%d, "
                    "cooldown=%.1f s",
                    provider,
                    status,
                    budget.last_ms,
                    error,
                    budget.remaining(),
                    budget.limit,
                    max(0, budget.until - monotonic()),
                )
            budget.delay = 0
            return result


_KEY: Final = HassKey[Client]("berlin_transit.client")


def client_for(hass: HomeAssistant) -> Client:
    """Reuse the same limits across entries, config flows and reloads."""
    if _KEY not in hass.data:
        hass.data[_KEY] = Client(async_get_clientsession(hass))
    return hass.data[_KEY]
