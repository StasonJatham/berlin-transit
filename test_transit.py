import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "custom_components/berlin_transit"))
from transit import backup, bvg_time, primary  # noqa: E402

stamp = "2026-01-02T10:00:00+01:00"
trip = {
    "line": {"name": "S1"},
    "when": None,
    "plannedWhen": stamp,
    "cancelled": True,
    "remarks": [{"type": "warning", "text": "<b>Bauarbeiten</b>"}],
}
row = primary({"departures": [trip]}, None)[0]
assert row["cancelled"] and row["when"] == stamp and row["alerts"] == ["Bauarbeiten"]
a = {"date": "2026-01-01", "time": "23:58:00", "delay": "PT3M"}
assert bvg_time(a) == ("2026-01-02T00:01:00+01:00", "2026-01-01T23:58:00+01:00", 180)
assert (
    backup([{"elements": [{"departure": a, "service": {"name": "U2"}}]}], None)[0][
        "delay"
    ]
    == 180
)
legs = [
    {"line": {"name": "U1"}, "departure": stamp, "destination": {"name": "Test"}},
    {"line": {"name": "U2"}, "cancelled": True},
]
r = primary({"journeys": [{"legs": legs}]}, {"name": "Ziel"})[0]
assert r["cancelled"] and r["via"] == "Test" and r["line"] == "U1 → U2"
