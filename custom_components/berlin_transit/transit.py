# Copyright 2026 StasonJatham
"""Normalize external JSON before passing it to the frontend."""

import logging
import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from html import unescape
from typing import NotRequired, TypedDict, cast
from zoneinfo import ZoneInfo

from aiohttp import ClientError
from homeassistant.util.dt import parse_duration

from .client import BVG, VBB, Client

MAX_TEXT = 8192
TZ = ZoneInfo("Europe/Berlin")
ERRORS = (
    ClientError,
    TimeoutError,
    ValueError,
    TypeError,
    KeyError,
    OverflowError,
    RecursionError,
)
_LOG = logging.getLogger(__name__)

type Record = Mapping[str, object]


class Station(TypedDict):
    """Resolved VBB station."""

    id: str
    name: str


class Stop(TypedDict):
    """Intermediate call without provider metadata."""

    name: str
    time: str | None
    cancelled: bool


class Leg(TypedDict):
    """One ride or walk in travel order."""

    line: str | None
    direction: str | None
    origin: str | None
    destination: str | None
    departure: str | None
    arrival: str | None
    planned_departure: str | None
    planned_arrival: str | None
    start_track: str | None
    end_track: str | None
    cancelled: bool
    reachable: bool
    stops: list[Stop]
    alerts: list[str]
    live: bool


class Row(TypedDict):
    """One departure or itinerary."""

    line: str
    when: str
    planned: str | None
    delay: int | None
    cancelled: bool
    platform: str | None
    alerts: list[str]
    direction: NotRequired[str | None]
    legs: NotRequired[list[Leg]]
    destination: NotRequired[str]
    via: NotRequired[str]
    arrival: NotRequired[str | None]


class Board(TypedDict):
    """Limited rows and provider information for one query."""

    source: str
    name: str
    rows: list[Row]
    alerts: list[str]


def obj(value: object) -> Record:
    """Reject malformed objects. JSON object keys are always strings."""
    if not isinstance(value, dict):
        raise TypeError
    return cast("Record", value)


def items(value: object) -> list[Record]:
    """Reject malformed lists."""
    if not isinstance(value, list):
        raise TypeError
    return [obj(x) for x in value]


def text(value: object) -> str:
    """Require bounded, nonempty provider text."""
    if not isinstance(value, str) or not value or len(value) > MAX_TEXT:
        raise ValueError
    return value


def optional(value: object) -> str | None:
    """Allow missing values but reject non-text."""
    return text(value) if value else None


def number(value: object) -> int | None:
    """Keep unknown delay distinct from zero."""
    return value if type(value) is int else None


def station_name(name: str) -> str:
    """Ignore common suffixes, preserving platform and directional names."""
    clean = " ".join(name.casefold().split()).removesuffix(" (berlin)")
    return re.sub(r" (?:bhf\.?|bahnhof)$", "", clean)


def match_station(query: str, choices: list[tuple[str, str]]) -> Station:
    """Reject fuzzy guesses and ambiguous matches."""
    wanted = station_name(query)
    matches = {
        sid: name for sid, name in choices if station_name(name) == wanted
    }
    if not matches:
        matches = {
            sid: name
            for sid, name in choices
            if re.sub(r"^(?:s\+u|s|u) ", "", station_name(name)) == wanted
        }
    if len(matches) != 1:
        raise LookupError(query)
    sid, name = next(iter(matches.items()))
    if not re.fullmatch(r"9[0-9]{8}", sid):
        raise ValueError
    return {"id": sid, "name": name}


def line_key(name: str) -> str:
    """Normalize spaces and case for lookup and departure filtering."""
    return "".join(name.upper().split())


class StationChoiceError(LookupError):
    """Provide suggestions without ever accepting a fuzzy match."""

    def __init__(self, query: str, choices: list[tuple[str, str]]) -> None:
        """Keep only valid stop identifiers."""
        super().__init__(query)
        self.options = {
            sid: name
            for sid, name in choices
            if re.fullmatch(r"9[0-9]{8}", sid)
        }


async def station(client: Client, query: str) -> Station:
    """Resolve a station by ID or by name."""
    query = query.strip()
    if re.fullmatch(r"9[0-9]{8}", query):
        result = obj(await client.fetch(VBB, "stops/" + query))
        if result["id"] != query:
            raise LookupError(query)
        return {"id": query, "name": text(result["name"])}
    if query.isdecimal():
        raise LookupError(query)
    try:
        raw = await client.fetch(
            VBB,
            "locations",
            query=query,
            results=10,
            addresses="false",
            poi="false",
        )
        choices = [
            (text(s["id"]), text(s["name"]))
            for s in items(raw)
            if s.get("type") in ("station", "stop")
        ]
    except ERRORS:
        raw = await client.fetch(
            BVG, "api/search/v1/locations/byName/de", input=query
        )
        choices = [
            (m[1], text(s["name"]))
            for s in items(raw)
            if s.get("type") == "HST"
            and (m := re.search(r"@L=(9[0-9]{8})@", text(s["id"])))
        ]
    try:
        return match_station(query, choices)
    except LookupError as exc:
        if not choices:
            raise
        raise StationChoiceError(query, choices) from exc


def messages(records: Iterable[Record]) -> list[str]:
    """Extract safety and service notices as text."""
    result = []
    for record in records:
        for remark in items(record.get("remarks") or []):
            body = optional(remark.get("text")) or ""
            if remark.get("type") in (
                "warning",
                "status",
                "disruption",
            ) or re.search(
                r"baustelle|bauarbeiten|ersatzverkehr|"
                r"ausfall|entfällt|sperrung|schienenersatz|\bsev\b|"
                r"umleitung|störung",
                f"{remark.get('summary') or ''} {body}",
                re.IGNORECASE,
            ):
                summary = optional(remark.get("summary"))
                content = (
                    f"{summary} {body}"
                    if summary and summary != body
                    else body
                )
                clean = " ".join(
                    unescape(re.sub("<[^<>]*>", " ", content)).split()
                )
                if clean:
                    result.append(clean[:400])
    return list(dict.fromkeys(result, True))[:4]


def track(record: Record, side: str) -> str | None:
    """Keep actual and changed planned tracks visible."""
    current = optional(record.get(side + "Platform"))
    planned = optional(record.get("planned" + side.title() + "Platform"))
    if current and planned and current != planned:
        return f"{current} statt {planned}"
    return current or planned


def vbb_leg(leg: Record) -> Leg:
    """Extract the actual times and retain timetable fallback."""
    start = optional(leg.get("plannedDeparture"))
    end = optional(leg.get("plannedArrival"))
    calls = items(leg.get("stopovers") or [])
    stops = [
        Stop(
            name=text(obj(stop["stop"])["name"]),
            time=optional(
                stop.get("arrival")
                or stop.get("departure")
                or stop.get("plannedArrival")
            ),
            cancelled=bool(stop.get("cancelled")),
        )
        for stop in calls[1:-1]
    ]
    notices = messages([leg, *calls])
    notices.extend(
        f"Halt entfällt: {s['name']}" for s in stops if s["cancelled"]
    )
    return Leg(
        line=optional(obj(leg.get("line") or {}).get("name")),
        direction=optional(leg.get("direction")),
        origin=optional(obj(leg.get("origin") or {}).get("name")),
        destination=optional(obj(leg.get("destination") or {}).get("name")),
        departure=optional(leg.get("departure")) or start,
        arrival=optional(leg.get("arrival")) or end,
        planned_departure=start,
        planned_arrival=end,
        start_track=track(leg, "departure"),
        end_track=track(leg, "arrival"),
        cancelled=bool(leg.get("cancelled")),
        reachable=leg.get("reachable") is not False,
        stops=stops,
        alerts=notices,
        live=number(leg.get("departureDelay")) is not None,
    )


def bvg_leg(leg: Record) -> Leg:
    """BVG does not provide intermediate stations in the summary."""
    service = obj(leg.get("service") or {})
    origin = obj(leg.get("departureStop") or {})
    dest = obj(leg.get("arrivalStop") or {})
    start, planned_start, delay = (
        bvg_time(obj(leg["departure"]))
        if leg.get("departure")
        else (None, None, None)
    )
    end, planned_end, _ = (
        bvg_time(obj(leg["arrival"]))
        if leg.get("arrival")
        else (None, None, None)
    )
    return Leg(
        line=optional(service.get("name")),
        direction=optional(service.get("direction")),
        origin=optional(origin.get("name")),
        destination=optional(dest.get("name")),
        departure=start,
        arrival=end,
        planned_departure=planned_start,
        planned_arrival=planned_end,
        start_track=optional(origin.get("track")),
        end_track=optional(dest.get("track")),
        cancelled=bool(leg.get("cancelled") or leg.get("isCancelled")),
        reachable=leg.get("reachable") is not False,
        stops=[],
        alerts=["BVG meldet Einschränkungen"]
        if leg.get("hasWarnings")
        else [],
        live=delay is not None,
    )


def primary(
    raw: object, dest: Station | None, lines: Sequence[str] = ()
) -> list[Row]:
    """Normalize transport.rest departures or multi-leg journeys."""
    data = obj(raw)
    rows: list[Row] = []
    if not dest:
        for d in items(data["departures"]):
            if not d.get("line"):
                continue
            line = service_name(d["line"])
            if not line:
                continue
            if lines and line_key(line) not in lines:
                continue
            rows.append(
                Row(
                    line=line,
                    direction=optional(d.get("direction")),
                    when=text(d.get("when") or d["plannedWhen"]),
                    planned=optional(d.get("plannedWhen")),
                    delay=number(d.get("delay")),
                    platform=optional(
                        d.get("platform") or d.get("plannedPlatform")
                    ),
                    cancelled=bool(d.get("cancelled")),
                    alerts=messages([d]),
                )
            )
        return rows
    for journey in items(data["journeys"]):
        legs = items(journey["legs"])
        rides = [leg for leg in legs if leg.get("line")]
        if not rides:
            continue
        first, last = legs[0], legs[-1]
        sections = [vbb_leg(leg) for leg in legs]
        rows.append(
            Row(
                legs=sections,
                destination=dest["name"],
                line=" → ".join(
                    text(obj(leg["line"])["name"]) for leg in rides
                ),
                via=" · ".join(
                    text(obj(leg["destination"])["name"]) for leg in rides[:-1]
                ),
                when=text(first.get("departure") or first["plannedDeparture"]),
                planned=optional(first.get("plannedDeparture")),
                arrival=optional(
                    last.get("arrival") or last.get("plannedArrival")
                ),
                delay=number(first.get("departureDelay")),
                platform=optional(
                    first.get("departurePlatform")
                    or first.get("plannedDeparturePlatform")
                ),
                cancelled=any(
                    leg.get("cancelled") for leg in [journey, *legs]
                ),
                alerts=list(
                    dict.fromkeys(
                        [
                            *messages([journey]),
                            *(
                                msg
                                for section in sections
                                for msg in section["alerts"]
                            ),
                        ],
                        True,
                    )
                ),
            )
        )
    return rows


def bvg_time(t: Record) -> tuple[str, str, int | None]:
    """Convert Berlin local time plus signed ISO delay."""
    dt = datetime.fromisoformat(
        text(t["date"]) + "T" + text(t["time"])
    ).replace(tzinfo=TZ)
    raw = optional(t.get("delay"))
    delay = parse_duration(raw) if raw else None
    if delay is None:
        return dt.isoformat(), dt.isoformat(), None
    actual = (dt.astimezone(UTC) + delay).astimezone(TZ)
    return actual.isoformat(), dt.isoformat(), int(delay.total_seconds())


def backup(
    raw: object, dest: Station | None, lines: Sequence[str] = ()
) -> list[Row]:
    """Normalize the BVG fallback."""
    rows = []
    entries = (
        items(obj(raw)["connections"])
        if dest
        else [e for day in items(raw) for e in items(day["elements"])]
    )
    for entry in entries:
        service = obj(entry["service"]) if not dest else {}
        line = "" if dest else service_name(service)
        if not dest and not line:
            continue
        if not dest and lines and line_key(line) not in lines:
            continue
        summary = obj(entry["summary"]) if dest else entry
        departure = obj(summary["departure"])
        when, planned, delay = bvg_time(departure)
        legs = items(entry.get("legs", []))
        row = Row(
            line=line,
            platform=None,
            when=when,
            planned=planned,
            delay=delay,
            cancelled=any(
                y.get("cancelled") or y.get("isCancelled")
                for y in (entry, summary, departure, *legs)
            ),
            alerts=["BVG meldet Einschränkungen"]
            if summary.get("hasWarnings")
            else [],
        )
        if dest:
            rides = [
                leg for leg in legs if obj(leg.get("service", {})).get("name")
            ]
            if not rides:
                continue
            row["legs"] = [bvg_leg(leg) for leg in legs]
            row.update(
                {
                    "destination": dest["name"],
                    "line": " → ".join(
                        text(obj(leg["service"])["name"]) for leg in rides
                    ),
                    "via": " · ".join(
                        text(obj(leg["arrivalStop"])["name"])
                        for leg in rides[:-1]
                    ),
                    "arrival": bvg_time(obj(summary["arrival"]))[0],
                    "platform": optional(
                        obj(rides[0]["departureStop"]).get("track")
                    ),
                }
            )
        else:
            row.update(
                {
                    "direction": optional(service.get("direction")),
                    "platform": optional(
                        entry.get("track") or departure.get("track")
                    ),
                }
            )
        rows.append(row)
    return rows


def service_name(value: object) -> str:
    """Skip broken services without hiding other lines."""
    if not isinstance(value, dict):
        return ""
    name = obj(value).get("name")
    return (
        name.strip() if isinstance(name, str) and len(name) <= MAX_TEXT else ""
    )


async def departures(
    client: Client, home: Station, source: str, lines: Sequence[str] = ()
) -> object:
    """Reuse the normal station requests before dashboard truncation."""
    if source == "VBB":
        return await client.fetch(
            VBB,
            "stops/" + home["id"] + "/departures",
            tram="false"
            if lines and all(re.fullmatch(r"S[0-9]+", line) for line in lines)
            else "true",
            duration=60,
            results=100,
            pretty="false",
            remarks="true",
        )
    return await client.fetch(
        BVG,
        "connection-search/v1/departureBoard",
        lang="de",
        locationName=home["name"],
        maxJourneys=60,
    )


async def board(
    client: Client,
    home: Station,
    dest: Station | None = None,
    lines: Sequence[str] = (),
) -> Board:
    """Try primary then fallback, preserving explicit offline state."""
    for source in ("VBB", "BVG"):
        try:
            if source == "VBB":
                raw = (
                    await client.fetch(
                        VBB,
                        "journeys",
                        **{
                            "from": home["id"],
                            "to": dest["id"],
                            "results": "3",
                            "stopovers": "true",
                            "remarks": "true",
                            "pretty": "false",
                        },
                    )
                    if dest
                    else await departures(client, home, source, lines)
                )
                selected = primary(raw, dest, lines)
            else:
                root = "connection-search/v1/"
                raw = (
                    await client.fetch(
                        BVG,
                        root + "connections",
                        language="de",
                        SID=home["id"],
                        ZID=dest["id"],
                        timeSel="depart",
                        products=127,
                    )
                    if dest
                    else await departures(client, home, source)
                )
                selected = backup(raw, dest, lines)
            selected.sort(
                key=lambda r: datetime.fromisoformat(r["when"]).timestamp()
            )
            return {
                "name": (dest or home)["name"],
                "source": source,
                "rows": selected[: 3 if dest else 10],
                "alerts": list(
                    dict.fromkeys(
                        (m for r in selected for m in r["alerts"]), True
                    )
                )[:6],
            }
        except ERRORS as exc:
            _LOG.debug("%s request failed (%s)", source, type(exc).__name__)
    return {
        "name": (dest or home)["name"],
        "source": "offline",
        "rows": [],
        "alerts": [],
    }


def service_names(values: object) -> set[str]:
    """Collect valid names even when a sibling entry is empty."""
    if not isinstance(values, list):
        return set()
    return {
        line_key(name)
        for v in cast("list[object]", values)
        if (name := service_name(v))
    }


async def available_lines(
    client: Client, home: Station
) -> tuple[set[str], bool]:
    """Return station metadata or clearly marked departure-based choices."""
    try:
        stop = obj(
            await client.fetch(VBB, "stops/" + home["id"], linesOfStops="true")
        )
        if stop["id"] == home["id"] and (
            lines := service_names(stop.get("lines"))
        ):
            return lines, True
    except ERRORS:
        _LOG.debug("Station line lookup unavailable")
    for source in ("VBB", "BVG"):
        try:
            raw = await departures(client, home, source)
            services = (
                [r.get("line") for r in items(obj(raw)["departures"])]
                if source == "VBB"
                else [
                    r.get("service")
                    for day in items(raw)
                    for r in items(day["elements"])
                ]
            )
            if lines := service_names(services):
                return lines, False
        except ERRORS:
            _LOG.debug("%s departure lookup unavailable", source)
    return set(), False
