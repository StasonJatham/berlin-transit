import assert from "node:assert/strict";
import test from "node:test";

// Count DOM writes without a browser dependency or timing thresholds.
const types = new Map();
globalThis.window = { customCards: [] };
globalThis.customElements = {
  get: name => types.get(name),
  define: (name, ctor) => types.set(name, ctor),
};
globalThis.HTMLElement = class {
  isConnected = true;
  writes = 0;
  attachShadow() {
    const host = this;
    const section = { set innerHTML(value) { host.writes++; host.html = value; } };
    const footer = { children: [{}, {}] };
    return { querySelector: name => ({ section, footer })[name] };
  }
};
await import("./custom_components/berlin_transit/www/cards.js");

for (const [name, Card] of types) {
  test(name + " only rewrites changed content", () => {
    const card = new Card();
    card.setConfig({ entity: "sensor.board" });
    const now = Date.now();
    function refresh(offset, cancelled) {
      const updated = new Date(now + offset).toISOString();
      const row = { line: "S1", when: new Date(now).toISOString(), cancelled };
      const board = { source: "VBB", rows: [row], alerts: [], name: "Test" };
      const attributes = { updated, departures: board, routes: [board] };
      card.hass = { states: { "sensor.board": { attributes, state: "ok" } } };
    }
    try {
      refresh(-90000, false);
      const writes = card.writes;
      const stamp = card.footer.children[1].textContent;
      refresh(0, false);
      assert.equal(card.writes, writes);
      assert.notEqual(card.footer.children[1].textContent, stamp);
      refresh(0, true);
      assert.match(card.html, /Fällt aus/);
      refresh(-300000, false);
      assert.equal(card.footer.hidden, true);
      assert.match(card.html, /Keine aktuellen/);
    } finally {
      card.disconnectedCallback();
    }
  });
}
assert.equal(types.size, 3);

test("late configuration and changing sensors render without another state event", () => {
  const Card = types.get("berlin-departures");
  const card = new Card();
  const sensor = name => ({state: "ok", attributes: {
    updated: new Date().toISOString(), departures: {name, source: "VBB", rows: []}, routes: [],
  }});
  try {
    card.hass = {states: {"sensor.a": sensor("Alpha"), "sensor.b": sensor("Beta")}};
    card.setConfig({entity: "sensor.a"});
    assert.match(card.html, /Alpha/);
    card.setConfig({entity: "sensor.b"});
    assert.match(card.html, /Beta/);
    card.hass = {connected: false};
    assert.match(card.html, /Keine aktuellen/);
  } finally {
    card.disconnectedCallback();
  }
});
