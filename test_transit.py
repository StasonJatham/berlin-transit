# Copyright 2026 StasonJatham
"""Offline regression checks for normalization and shared quotas."""

import asyncio
from collections.abc import AsyncIterator
from http import HTTPStatus
from unittest.mock import MagicMock, patch

import probatio
import pytest
from aiohttp import ClientError, ClientSession

from custom_components.berlin_transit.client import (
    BVG,
    MAX_BYTES,
    VBB,
    Budget,
    Client,
    retry_seconds,
)
from custom_components.berlin_transit.config_flow import BerlinTransitFlow
from custom_components.berlin_transit.transit import backup, bvg_time, primary


def test_trip() -> None:
    """Retain cancellations, transfer stops and alerts."""
    stamp = "2026-01-02T10:00:00+01:00"
    trip = {
        "line": {"name": "S1"},
        "when": None,
        "plannedWhen": stamp,
        "cancelled": True,
        "remarks": [{"type": "warning", "text": "<b>Bauarbeiten</b>"}],
    }
    row = primary({"departures": [trip]}, None)[0]
    assert row["cancelled"]
    assert row["when"] == stamp
    assert row["alerts"] == ["Bauarbeiten"]
    legs = [
        {
            "line": {"name": "U1"},
            "departure": stamp,
            "destination": {"name": "Test"},
        },
        {"line": {"name": "U2"}, "cancelled": True},
    ]
    route = primary(
        {"journeys": [{"legs": legs}]}, {"name": "Ziel", "id": "123"}
    )[0]
    assert route["cancelled"]
    assert route["via"] == "Test"
    assert route["line"] == "U1 → U2"


def test_midnight() -> None:
    """Keep seconds when crossing midnight."""
    value = {"date": "2026-01-01", "time": "23:58:00", "delay": "PT3M5S"}
    expected = 185
    assert bvg_time(value) == (
        "2026-01-02T00:01:05+01:00",
        "2026-01-01T23:58:00+01:00",
        expected,
    )
    raw = [{"elements": [{"departure": value, "service": {"name": "U2"}}]}]
    assert backup(raw, None)[0]["delay"] == expected


def test_budget() -> None:
    """Check sliding window, bounded memory and Retry-After dates."""
    budget = Budget(1)
    with patch("custom_components.berlin_transit.client.monotonic") as clock:
        for i in range(10000):
            clock.return_value = i * 60
            budget.reserve()
            with pytest.raises(ClientError):
                budget.reserve()
        assert len(budget.starts) == 1
    with patch("custom_components.berlin_transit.client.time", return_value=0):
        expected = 300
        assert retry_seconds("Thu, 01 Jan 1970 00:05:00 GMT") == expected
        assert retry_seconds("invalid") == 0


async def _body(size: int) -> AsyncIterator[bytes]:
    yield b"{}" + b" " * size


@pytest.mark.asyncio
async def test_backoff() -> None:
    """Only one queued request may hit a limited provider."""
    session = MagicMock(spec=ClientSession)
    client = Client(session)
    response = session.get.return_value.__aenter__.return_value
    response.content = MagicMock()
    response.status = HTTPStatus.TOO_MANY_REQUESTS
    response.headers = {"Retry-After": "600"}
    budget = client.budgets[VBB]
    with patch(
        "custom_components.berlin_transit.client.monotonic", return_value=0
    ):
        await asyncio.gather(
            *(client.fetch(VBB, "locations") for _ in range(5)),
            return_exceptions=True,
        )
        session.get.assert_called_once()
        expected = 600
        assert budget.until == expected
        assert client.budgets[BVG].until == 0
        response.headers = {}
        for pause in (240, 480, 960, 1800, 1800):
            budget.until = 0
            with pytest.raises(ClientError):
                await client.fetch(VBB, "locations")
            assert budget.until == pause
        budget.until = 0
        response.status = HTTPStatus.OK
        response.content.iter_chunked.return_value = _body(0)
        assert await client.fetch(VBB, "locations") == {}
        assert budget.delay == 0
        assert not session.get.call_args.kwargs["allow_redirects"]
        response.content.iter_chunked.return_value = _body(MAX_BYTES)
        with pytest.raises(ValueError, match="size limit"):
            await client.fetch(VBB, "locations")


@pytest.mark.asyncio
async def test_interval() -> None:
    """HA rejects intervals outside the offered bounds."""
    result = await BerlinTransitFlow().async_step_user()
    schema = result["data_schema"]
    assert schema is not None
    for interval in (60, 90, 900):
        assert (
            schema({"home": "Test", "interval": interval})["interval"]
            == interval
        )
    for interval in (59, 901):
        with pytest.raises(probatio.error.MultipleInvalid):
            schema({"home": "Test", "interval": interval})
