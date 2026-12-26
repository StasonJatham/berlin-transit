# Copyright 2026 StasonJatham
"""Offline regression checks for normalization and shared quotas."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Iterator
from http import HTTPStatus
from unittest.mock import AsyncMock, MagicMock, patch

import probatio
import pytest
from aiohttp import ClientError, ClientSession
from homeassistant.helpers.config_validation import custom_serializer

from custom_components.berlin_transit import async_setup_entry
from custom_components.berlin_transit.client import (
    BVG,
    MAX_BYTES,
    VBB,
    Budget,
    Client,
    retry_seconds,
)
from custom_components.berlin_transit.config_flow import (
    DAY,
    MAX_AGE,
    BerlinTransitFlow,
    EditRoute,
    LineCache,
)
from custom_components.berlin_transit.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.berlin_transit.sensor import TransitBoard
from custom_components.berlin_transit.transit import (
    Station,
    available_lines,
    backup,
    board,
    bvg_time,
    match_station,
    primary,
)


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
    flow = BerlinTransitFlow()
    flow.hass = MagicMock(data={})
    with (
        patch("custom_components.berlin_transit.config_flow.client_for"),
        patch(
            "custom_components.berlin_transit.config_flow.station",
            return_value={"id": "900000002", "name": "Test"},
        ),
        patch(
            "custom_components.berlin_transit.config_flow.available_lines",
            return_value=({"U5"}, True),
        ),
    ):
        result = await flow.async_step_user({"home": "Test"})
    schema = result["data_schema"]
    assert schema is not None
    for interval in (60, 90, 900):
        assert (
            schema({"advanced": {"interval": interval}})["advanced"][
                "interval"
            ]
            == interval
        )
    for bad_value in (59, 901, 90.5):
        values = schema({"advanced": {"interval": bad_value}})
        error = await flow.async_step_filter(values)
        assert error.get("errors") == {"base": "invalid_interval"}


def test_dst() -> None:
    """Add real elapsed minutes across Berlin's spring clock change."""
    value = {"date": "2026-03-29", "time": "01:59:00", "delay": "PT2M"}
    assert bvg_time(value)[0] == "2026-03-29T03:01:00+02:00"
    assert (
        bvg_time({**value, "delay": "-PT2M"})[0] == "2026-03-29T01:57:00+01:00"
    )
    assert bvg_time({**value, "delay": None})[2] is None
    assert bvg_time({**value, "delay": "PT0S"})[2] == 0


@pytest.mark.asyncio
async def test_lookup_stops() -> None:
    """Do not spend more quota after an invalid station."""
    client = MagicMock(spec=Client)
    client.fetch.return_value = []
    flow = BerlinTransitFlow()
    flow.hass = MagicMock(data={})
    with patch(
        "custom_components.berlin_transit.config_flow.client_for",
        return_value=client,
    ):
        result = await flow.async_step_user(
            {"home": "Missing", "destinations": ["Other"]}
        )
    assert result.get("errors") == {"home": "invalid"}
    client.fetch.assert_awaited_once()


@pytest.mark.asyncio
async def test_interval_only() -> None:
    """Legacy names stay resolved and a missing line feed preserves filters."""
    flow = BerlinTransitFlow()
    flow.hass = MagicMock(data={})
    entry = MagicMock()
    entry.data = {
        "home": "A",
        "destinations": "B, C",
        "origin": {"name": "A", "id": "900000001"},
        "stops": [
            {"name": "B", "id": "900000002"},
            {"name": "C", "id": "900000003"},
        ],
        "interval": 120,
        "filter": ["S1"],
    }
    with (
        patch.object(flow, "_get_reconfigure_entry", return_value=entry),
        patch(
            "custom_components.berlin_transit.config_flow.available_lines",
            side_effect=ClientError,
        ),
        patch("custom_components.berlin_transit.config_flow.client_for"),
        patch.object(flow, "async_update_reload_and_abort") as save,
    ):
        result = await flow.async_step_reconfigure()
        assert result["data_schema"] is not None
        inputs = result["data_schema"]({})
        assert inputs == {"home": "A", "destinations": ["B", "C"]}
        lines = await flow.async_step_reconfigure(inputs)
        assert lines["step_id"] == "limited"
        assert lines["data_schema"] is not None
        assert lines["data_schema"]({})["lines"] == ["S1"]
        fields = probatio.to_field_list(
            lines["data_schema"], custom_serializer=custom_serializer
        )
        assert isinstance(fields, list)
        assert fields[-1]["default"] == {"interval": entry.data["interval"]}
        save.assert_not_called()
        interval = 180
        await flow.async_step_filter(
            {"lines": ["S1"], "advanced": {"interval": interval}}
        )
        saved = save.call_args.kwargs["data"]
        assert saved["interval"] == interval
        assert saved["filter"] == ["S1"]
        assert saved["stops"] == entry.data["stops"]


@pytest.mark.asyncio
async def test_filter_before_normalization() -> None:
    """Excluded lines need neither valid timestamps nor parsed remarks."""
    client = MagicMock(spec=Client)
    home: Station = {"id": "900000001", "name": "Test"}
    client.fetch.return_value = {
        "departures": [
            {"line": {"name": "61"}},
            {
                "line": {"name": "S3"},
                "when": "2026-01-01T10:00:00+01:00",
                "cancelled": True,
            },
        ]
    }
    result = await board(client, home, lines=["S3"])
    assert client.fetch.call_args.kwargs["tram"] == "false"
    assert result["rows"][0]["cancelled"]
    client.fetch.return_value = {"departures": []}
    await board(client, home, lines=["S3", "61"])
    assert client.fetch.call_args.kwargs["tram"] == "true"
    assert not backup(
        [{"elements": [{"service": {"name": "61"}}]}], None, ["S3"]
    )


@pytest.mark.asyncio
async def test_diagnostics(caplog: pytest.LogCaptureFixture) -> None:
    """Track failed and skipped calls without exposing locations."""
    caplog.set_level(logging.DEBUG)
    session = MagicMock(spec=ClientSession)
    client = Client(session)
    session.get.side_effect = TimeoutError("secret")
    with pytest.raises(TimeoutError):
        await client.fetch(VBB, "secret")
    with pytest.raises(ClientError):
        await client.fetch(VBB, "secret")
    session.get.side_effect = None
    response = session.get.return_value.__aenter__.return_value
    response.status = HTTPStatus.TOO_MANY_REQUESTS
    response.headers = {}
    with pytest.raises(ClientError):
        await client.fetch(BVG, "secret")
    entry = MagicMock()
    entry.runtime_data.last_update_success = False
    entry.runtime_data.data = {
        "updated": "now",
        "interval": 90,
        "departures": {"name": "secret", "source": "VBB"},
        "routes": [],
    }
    with patch(
        "custom_components.berlin_transit.diagnostics.client_for",
        return_value=client,
    ):
        result = await async_get_config_entry_diagnostics(MagicMock(), entry)
    assert "secret" not in str(result) + caplog.text
    assert "VBB skipped" in caplog.text
    assert "BVG HTTP 429" in caplog.text
    assert "remaining=9/10" in caplog.text
    shared = json.loads(json.dumps(result))["shared_providers"]
    assert shared["VBB"]["last_error"] == "TimeoutError"
    assert shared["BVG"]["last_http_status"] == HTTPStatus.TOO_MANY_REQUESTS
    assert session.get.call_count == len(client.budgets)


@pytest.mark.asyncio
async def test_transitions(caplog: pytest.LogCaptureFixture) -> None:
    """Repeated fallback and recovery should log only transitions."""
    caplog.set_level(logging.INFO)
    hass, entry = MagicMock(), MagicMock()
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    entry.data = {"origin": {}, "stops": [], "filter": []}
    with (
        patch("custom_components.berlin_transit.client_for"),
        patch(
            "custom_components.berlin_transit.DataUpdateCoordinator"
        ) as ctor,
        patch("custom_components.berlin_transit.board") as fetch,
    ):
        ctor.return_value.async_config_entry_first_refresh = AsyncMock()
        await async_setup_entry(hass, entry)
        for source in ("VBB", "BVG", "BVG", "VBB", "VBB"):
            fetch.return_value = {"source": source}
            await ctor.call_args.kwargs["update_method"]()
    assert caplog.messages == [
        "Departures source changed from VBB to BVG",
        "Departures source changed from BVG to VBB",
    ]


@pytest.mark.asyncio
async def test_complete_route() -> None:
    """Retain transfer walks, actual tracks, skipped calls and warnings."""
    client = MagicMock(spec=Client)
    stamp = "2026-03-01T22:00:00+01:00"
    client.fetch.return_value = {
        "journeys": [
            {
                "legs": [
                    {
                        "line": {"name": "S3"},
                        "departure": stamp,
                        "destination": {"name": "Hub"},
                        "arrivalPlatform": "5",
                        "plannedArrivalPlatform": "6",
                        "stopovers": [
                            {},
                            {"stop": {"name": "Mitte"}, "cancelled": True},
                            {},
                        ],
                    },
                    {"walking": True, "departure": stamp, "arrival": stamp},
                    {
                        "line": {"name": "S42"},
                        "departurePlatform": "12",
                        "reachable": False,
                        "remarks": [
                            {"type": "hint", "summary": "Ersatzverkehr"}
                        ],
                    },
                ]
            }
        ]
    }
    station: Station = {"name": "Test", "id": "900000001"}
    result = await board(client, station, station)
    client.fetch.assert_awaited_once()
    assert client.fetch.call_args.kwargs["stopovers"] == "true"
    first, walk, last = result["rows"][0]["legs"]
    assert first["end_track"] == "5 statt 6"
    assert first["stops"][0]["cancelled"]
    assert walk["line"] is None
    assert last["start_track"] == "12"
    assert not last["reachable"]
    assert result["alerts"] == ["Halt entfällt: Mitte", "Ersatzverkehr"]


def test_bvg_route() -> None:
    """Normalize BVG tracks and delays without inventing walk times."""
    moment = {"date": "2026-01-02", "time": "23:58:00", "delay": "PT3M"}
    trip = {"departure": moment, "arrival": moment}
    ride = {
        **trip,
        "service": {"name": "S1"},
        "departureStop": {"track": "Gl. 1"},
    }
    result = backup(
        {"connections": [{"summary": trip, "legs": [ride]}]},
        {"name": "Test", "id": "123"},
    )
    leg = result[0]["legs"][0]
    assert leg["departure"] == "2026-01-03T00:01:00+01:00"
    assert leg["start_track"] == "Gl. 1"
    assert not leg["stops"]


def test_exact_stations() -> None:
    """Never silently select a fuzzy result."""
    options = [("900000001", "S Beispiel (Berlin)")]
    assert match_station("beispiel", options)["id"] == "900000001"
    with pytest.raises(LookupError):
        match_station("Beispil", options)
    with pytest.raises(LookupError):
        match_station("Beispiel", [*options, ("900000002", "U Beispiel")])


@pytest.mark.asyncio
async def test_lines_at_stop() -> None:
    """Check all lines, including bus, suburban, underground and tram."""
    client = MagicMock(spec=Client)
    stop: Station = {"id": "900000002", "name": "Test"}
    client.fetch.return_value = {
        **stop,
        "lines": [
            {"name": n} for n in ("", "S 3", "S3", "M10", "U5", "200", "61")
        ],
    }
    lines, complete = await available_lines(client, stop)
    assert complete
    client.fetch.assert_awaited_once()
    assert lines == {
        "S3",
        "M10",
        "61",
        "200",
        "U5",
    }


@pytest.mark.asyncio
async def test_reject_invalid_change() -> None:
    """Explicitly choose fuzzy stops and never commit invented services."""
    flow = BerlinTransitFlow()
    flow.hass = MagicMock(data={})
    client = MagicMock(spec=Client)
    client.fetch.side_effect = [
        [{"type": "stop", "name": "S Test", "id": "900000002"}],
        {"id": "900000002", "lines": [{"name": "U5"}]},
    ]
    with (
        patch(
            "custom_components.berlin_transit.config_flow.client_for",
            return_value=client,
        ),
        patch.object(flow, "async_create_entry") as save,
    ):
        first = await flow.async_step_user({"home": "Tes"})
        assert first["step_id"] == "choose"
        missing = await flow.async_step_choose({})
        assert missing.get("errors") == {"stop": "choose_stop"}
        save.assert_not_called()
        lines = await flow.async_step_choose({"stop": "900000002"})
        assert lines["step_id"] == "filter"
        error = await flow.async_step_filter({"lines": ["S99"]})
        assert error.get("errors") == {"lines": "invalid_lines"}
        save.assert_not_called()
        await flow.async_step_filter({"lines": ["U5"]})
        assert save.call_args.kwargs["data"]["home"] == "S Test"


@pytest.mark.asyncio
async def test_destination_errors() -> None:
    """Detect duplicate identifiers and excessive stops before writing."""
    flow = BerlinTransitFlow()
    flow.hass = MagicMock(data={})
    client = MagicMock(spec=Client)
    client.fetch.return_value = [
        {"type": "stop", "name": "S Test", "id": "900000002"}
    ]
    with patch(
        "custom_components.berlin_transit.config_flow.client_for",
        return_value=client,
    ):
        many = await flow.async_step_user(
            {"home": "A", "destinations": ["a"] * 5}
        )
        assert many.get("errors") == {"destinations": "too_many"}
        client.fetch.assert_not_called()
        alias = await flow.async_step_user(
            {"home": "S Test", "destinations": ["S Test Bhf (Berlin)"]}
        )
        assert alias.get("errors") == {"destinations": "duplicate"}
        client.fetch.assert_not_called()
        duplicate = await flow.async_step_user(
            {"home": "Test", "destinations": ["S Test"]}
        )
        assert duplicate.get("errors") == {"destinations": "duplicate"}


def test_departure_is_timestamp() -> None:
    """The next departure must be a timezone-aware HA timestamp."""
    entry = MagicMock()
    entry.entry_id = "existing"
    entry.data = {"origin": {"name": "A"}}
    stamp = "2026-12-26T14:05:00+01:00"
    rows = [
        {"cancelled": True, "when": "2026-12-26T13:59:00+01:00"},
        {"cancelled": False, "when": "2026-12-26T14:01:00"},
        {"cancelled": False, "when": stamp},
    ]
    entry.runtime_data.data = {"departures": {"rows": rows}}
    sensor = TransitBoard(entry)
    assert sensor.unique_id == "existing"
    assert sensor.device_class == "timestamp"
    value = sensor.native_value
    assert value is not None
    assert value.isoformat() == stamp
    rows.clear()
    assert sensor.native_value is None


@pytest.mark.asyncio
async def test_quick_edit() -> None:
    """Change one destination without line discovery or a second entry."""
    entry = MagicMock()
    entry.options = {}
    entry.data = {
        "home": "A",
        "origin": {"name": "A", "id": "900000001"},
        "destinations": ["B"],
        "stops": [{"name": "B", "id": "900000002"}],
        "filter": ["S3"],
        "interval": 120,
    }
    flow = BerlinTransitFlow.async_get_options_flow(entry)
    assert isinstance(flow, EditRoute)
    flow.hass = MagicMock(data={})
    flow.handler = "existing"
    flow.hass.config_entries.async_get_known_entry.return_value = entry
    with (
        patch("custom_components.berlin_transit.config_flow.client_for"),
        patch(
            "custom_components.berlin_transit.config_flow.station",
            return_value={"name": "C", "id": "900000003"},
        ) as lookup,
        patch(
            "custom_components.berlin_transit.config_flow.available_lines"
        ) as lines,
        patch.object(flow, "async_create_entry"),
    ):
        result = await flow.async_step_init()
        assert result["data_schema"] is not None
        values = result["data_schema"]({})
        assert values["destinations"] == ["B"]
        values["destinations"] = ["C"]
        await flow.async_step_init(values)
        lookup.assert_awaited_once()
        lines.assert_not_awaited()
        update = flow.hass.config_entries.async_update_entry
        update.assert_called_once()
        assert update.call_args.args == (entry,)
        data = update.call_args.kwargs["data"]
        assert data["destinations"] == ["C"]
        assert data["filter"] == ["S3"]
        assert data["interval"] == entry.data["interval"]


@pytest.mark.asyncio
async def test_late_lines() -> None:
    """Discover services beyond the display limit in both provider formats."""
    client = MagicMock(spec=Client)
    stop: Station = {"id": "900120003", "name": "Test"}
    names = ["S5"] * 12 + ["S3"]
    client.fetch.side_effect = [
        ClientError,
        {"departures": [{"line": {"name": n}} for n in names]},
        ClientError,
        {"departures": []},
        [{"elements": [{"service": {"name": n}} for n in names]}],
    ]
    for _ in range(2):
        assert await available_lines(client, stop) == ({"S3", "S5"}, False)


@pytest.mark.asyncio
async def test_retry_without_saving() -> None:
    """No silent commit on outage, preserve the interval during recovery."""
    flow = BerlinTransitFlow()
    flow.hass = MagicMock(data={})
    client = MagicMock(spec=Client)
    client.fetch.side_effect = [
        [{"type": "stop", "name": "S Test Bhf (Berlin)", "id": "900000002"}],
        ClientError,
        ClientError,
        ClientError,
        {"id": "900000002", "lines": [{"name": "S3"}]},
    ]
    with (
        patch(
            "custom_components.berlin_transit.config_flow.client_for",
            return_value=client,
        ),
        patch.object(flow, "async_create_entry") as save,
    ):
        first = await flow.async_step_user({"home": "S Test"})
        assert first["step_id"] == "limited"
        assert first["data_schema"] is not None
        values = first["data_schema"]({"advanced": {"interval": 120}})
        assert values["retry"]
        loaded = await flow.async_step_limited(values)
        save.assert_not_called()
        assert loaded["step_id"] == "filter"
        assert loaded["data_schema"] is not None
        await flow.async_step_filter(loaded["data_schema"]({"lines": ["S3"]}))
        assert (
            save.call_args.kwargs["data"]["interval"]
            == values["advanced"]["interval"]
        )
        assert save.call_args.kwargs["data"]["filter"] == ["S3"]


@pytest.mark.asyncio
async def test_choice_labels() -> None:
    """Only show station IDs for ambiguous labels."""
    flow = BerlinTransitFlow()
    flow.hass = MagicMock(data={})
    client = MagicMock(spec=Client)
    client.fetch.return_value = [
        {"type": "stop", "name": name, "id": str(900000001 + i)}
        for i, name in enumerate(("West", "West", "Ost"))
    ]
    with patch(
        "custom_components.berlin_transit.config_flow.client_for",
        return_value=client,
    ):
        result = await flow.async_step_user({"home": "Test"})
        assert result["data_schema"] is not None
        fields = probatio.to_field_list(
            result["data_schema"], custom_serializer=custom_serializer
        )
        assert isinstance(fields, list)
        choices = fields[0]["selector"]["select"]["options"]
        assert [x["label"] for x in choices[:3]] == [
            "West · 900000001",
            "West · 900000002",
            "Ost",
        ]


@pytest.fixture(autouse=True)
def line_store() -> Iterator[AsyncMock]:
    """Isolate HA storage from all configuration forms."""
    with patch("custom_components.berlin_transit.config_flow.Store") as cls:
        store = AsyncMock()
        store.async_load.return_value = None
        cls.__getitem__.return_value.return_value = store
        yield store


@pytest.mark.asyncio
async def test_catalog_cache(line_store: AsyncMock) -> None:
    """Check restart, quota, isolation, partial responses and hard expiry."""
    hass = MagicMock()
    stop: Station = {"id": "900120003", "name": "Test"}
    other: Station = {"id": "900120004", "name": "Test"}
    full = ({"S3", "S5"}, True)
    partial = ({"S5"}, False)
    with (
        patch("custom_components.berlin_transit.config_flow.time") as clock,
        patch("custom_components.berlin_transit.config_flow.client_for"),
        patch(
            "custom_components.berlin_transit.config_flow.available_lines",
            side_effect=[full, partial, partial, partial, ({"S9"}, True)],
        ) as fetch,
    ):
        clock.return_value = 0
        cache = LineCache(hass)
        assert await cache.lookup(hass, stop) == full
        line_store.async_load.return_value = (
            line_store.async_save.call_args.args[0]
        )
        cache = LineCache(hass)
        clock.return_value = DAY - 1
        assert await cache.lookup(hass, stop) == full
        fetch.assert_awaited_once()
        assert await cache.lookup(hass, other) == partial
        clock.return_value = DAY
        assert await cache.lookup(hass, stop) == (full[0], False)
        clock.return_value = MAX_AGE
        assert await cache.lookup(hass, stop) == partial
        line_store.async_save.assert_awaited_once()
        assert await cache.lookup(hass, stop) == ({"S9"}, True)
        assert await cache.lookup(hass, stop) == ({"S9"}, True)
