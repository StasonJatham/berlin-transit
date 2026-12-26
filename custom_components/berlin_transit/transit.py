"""Normalize VBB and BVG responses. Only station data leaves Home Assistant."""

import asyncio
import logging
import re
from datetime import datetime, timedelta
from html import unescape
from zoneinfo import ZoneInfo

from aiohttp import ClientError

VBB = "https://v6.vbb.transport.rest/"
BVG = "https://www.bvg.de/"
TZ = ZoneInfo("Europe/Berlin")
ERRORS = (
    ClientError,
    TimeoutError,
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
    IndexError,
)
_LOG = logging.getLogger(__name__)


async def fetch(session, url, **params):
    async with asyncio.timeout(9):
        async with session.get(
            url, params=params, headers={"Accept": "application/json", "Referer": BVG}
        ) as response:
            response.raise_for_status()
            return await response.json(content_type=None)


async def station(session, query):
    query = query.strip()
    if re.fullmatch(r"9[0-9]{8}", query):
        r = await fetch(session, VBB + "stops/" + query)
        return {"id": query, "name": r["name"]}
    try:
        items = await fetch(
            session,
            VBB + "locations",
            query=query,
            results=5,
            addresses="false",
            poi="false",
        )
        choices = [
            (s["id"], s["name"]) for s in items if s.get("type") in ("station", "stop")
        ]
    except ERRORS:
        items = await fetch(
            session, BVG + "api/search/v1/locations/byName/de", input=query
        )
        choices = [
            (m[1], s["name"])
            for s in items
            if s.get("type") == "HST" and (m := re.search(r"@L=(9\d{8})@", s["id"]))
        ]
    if not choices:
        raise LookupError(query)
    sid, name = next(
        (p for p in choices if p[1].casefold() == query.casefold()), choices[0]
    )
    if not re.fullmatch(r"\d+", sid):
        raise ValueError("Invalid stop")
    return {"id": sid, "name": name}


def messages(items):
    result = []
    for item in items:
        for m in item.get("remarks") or []:
            if m.get("type") in ("warning", "status", "disruption") or re.search(
                r"baustelle|bauarbeiten|ersatzverkehr|ausfall|entfällt|sperrung",
                str(m.get("text")),
                re.I,
            ):
                text = " ".join(
                    dict.fromkeys(filter(None, [m.get("summary"), m.get("text")]))
                )
                text = " ".join(unescape(re.sub("<[^>]+>", " ", text)).split())
                if text:
                    result.append(text[:400])
    return list(dict.fromkeys(result))


def primary(raw, dest):
    if not dest:
        return [
            {
                "line": d["line"]["name"],
                "direction": d.get("direction"),
                "when": d.get("when") or d["plannedWhen"],
                "planned": d.get("plannedWhen"),
                "delay": d.get("delay"),
                "platform": d.get("platform") or d.get("plannedPlatform"),
                "cancelled": bool(d.get("cancelled")),
                "alerts": messages([d]),
            }
            for d in raw["departures"]
            if d.get("line")
        ]
    rows = []
    for j in raw["journeys"]:
        legs = j["legs"]
        rides = [l for l in legs if l.get("line")]
        if not rides:
            continue
        a, b = rides[0], legs[-1]
        rows.append(
            {
                "destination": dest["name"],
                "line": " → ".join(l["line"]["name"] for l in rides),
                "via": " · ".join(l["destination"]["name"] for l in rides[:-1]),
                "when": a.get("departure") or a["plannedDeparture"],
                "planned": a.get("plannedDeparture"),
                "arrival": b.get("arrival") or b.get("plannedArrival"),
                "delay": a.get("departureDelay"),
                "platform": a.get("departurePlatform")
                or a.get("plannedDeparturePlatform"),
                "cancelled": any(l.get("cancelled") for l in [j, *legs]),
                "alerts": messages([j, *legs]),
            }
        )
    return rows


def bvg_time(t):
    dt = datetime.fromisoformat(t["date"] + "T" + t["time"]).replace(tzinfo=TZ)
    m = re.fullmatch(r"(-?)PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", t.get("delay") or "")
    sec = (
        sum(int(n or 0) * k for n, k in zip(m.groups()[1:], (3600, 60)))
        * (-1 if m[1] else 1)
        if m
        else None
    )
    return (dt + timedelta(seconds=sec or 0)).isoformat(), dt.isoformat(), sec


def backup(raw, dest):
    rows = []
    for x in (
        raw["connections"] if dest else [e for day in raw for e in day["elements"]]
    ):
        s = x["summary"] if dest else x
        t = s["departure"]
        when, planned, delay = bvg_time(t)
        row = {
            "when": when,
            "planned": planned,
            "delay": delay,
            "cancelled": any(
                y.get("cancelled") or y.get("isCancelled")
                for y in (x, s, t, *x.get("legs", []))
            ),
            "alerts": ["BVG meldet Einschränkungen"] if s.get("hasWarnings") else [],
        }
        if dest:
            rides = [l for l in x["legs"] if l.get("service", {}).get("name")]
            if not rides:
                continue
            row.update(
                destination=dest["name"],
                line=" → ".join(l["service"]["name"] for l in rides),
                via=" · ".join(l["arrivalStop"]["name"] for l in rides[:-1]),
                arrival=bvg_time(s["arrival"])[0],
                platform=rides[0]["departureStop"].get("track"),
            )
        else:
            row.update(
                line=x["service"]["name"],
                direction=x["service"].get("direction"),
                platform=x.get("track") or t.get("track"),
            )
        rows.append(row)
    return rows


async def board(session, home, dest=None, lines=()):
    for source in ("VBB", "BVG"):
        try:
            if source == "VBB":
                path, params = (
                    ("journeys", {"from": home["id"], "to": dest["id"], "results": 3})
                    if dest
                    else (
                        "stops/" + home["id"] + "/departures",
                        {"duration": 60, "results": 100},
                    )
                )
                rows = primary(
                    await fetch(session, VBB + path, remarks="true", **params), dest
                )
            else:
                path, params = (
                    (
                        "connections",
                        {
                            "language": "de",
                            "SID": home["id"],
                            "ZID": dest["id"],
                            "timeSel": "depart",
                            "products": 127,
                        },
                    )
                    if dest
                    else (
                        "departureBoard",
                        {"lang": "de", "locationName": home["name"], "maxJourneys": 60},
                    )
                )
                rows = backup(
                    await fetch(
                        session, BVG + "connection-search/v1/" + path, **params
                    ),
                    dest,
                )
            selected = [
                r for r in rows if dest or not lines or r["line"].upper() in lines
            ]
            selected.sort(key=lambda r: datetime.fromisoformat(r["when"]).timestamp())
            return {
                "name": (dest or home)["name"],
                "source": source,
                "rows": selected[: 3 if dest else 10],
                "alerts": list(dict.fromkeys(m for r in selected for m in r["alerts"]))[
                    :6
                ],
            }
        except ERRORS as exc:
            _LOG.debug("%s request failed (%s)", source, type(exc).__name__)
    return {
        "name": (dest or home)["name"],
        "source": "offline",
        "rows": [],
        "alerts": [],
    }
