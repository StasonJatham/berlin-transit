import assert from "node:assert/strict";
import test from "node:test";

// Count DOM writes without a browser dependency or timing thresholds.
const types = new Map();
globalThis.window = Object.assign(new EventTarget(), { customCards: [] });
globalThis.customElements = {
  get: name => types.get(name),
  define: (name, ctor) => types.set(name, ctor),
};
globalThis.HTMLElement = class {
  isConnected = true;
  writes = 0;
  attachShadow() {
    const host = this;
    const section = { querySelectorAll: () => [], set innerHTML(value) { host.writes++; host.html = value; } };
    const footer = { children: [{}, {}] };
    const header = {querySelectorAll:()=>[{},{}]};
    const shell = {classList:{toggle(){}}};
    return this.shadowRoot={ querySelector: name => ({ section, footer, header, "ha-card":shell })[name] };
  }
};
const {release} = await import("./custom_components/berlin_transit/www/cards.js");
test("dashboard release matches the integration", async () => {
  const {readFile} = await import("node:fs/promises");
  const file = new URL("./custom_components/berlin_transit/manifest.json",import.meta.url);
  assert.equal(release,JSON.parse(await readFile(file,"utf8")).version);
});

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
      card.hass = { user: {is_admin:true}, states: { "sensor.board": { attributes, state: "ok" } } };
    }
    try {
      refresh(-90000, false);
      assert.doesNotMatch(card.html, /<form|mdi:pencil|Bahnhöfe ändern/);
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
assert.equal(types.size, 6);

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

test("route buffers use actual times, not just planned intervals", () => {
  const Card = types.get("berlin-routes");
  const card = new Card();
  card.setConfig({entity:"route"});
  const t = mins => new Date(Date.UTC(2026,1,1,23,58+mins)).toISOString();
  const first = {line:"S3",arrival:t(0),end_track:"5",stops:[{name:"<svg>",time:t(-2)}]};
  const walk = {planned_departure:t(0),planned_arrival:t(2)};
  const second = {line:"S42",departure:t(3),start_track:"12",alerts:["Ersatzverkehr"]};
  function show(legs) {
    const route = {line:"S3 → S42",when:t(-10),arrival:t(12),legs};
    const board = {source:"VBB",rows:[route],name:"Test"};
    card.hass={states:{route:{attributes:{updated:new Date().toISOString(),departures:board,routes:[board]}}}};
  }
  try {
    show([first,walk,second]);
    assert.match(card.html,/1 Min. Puffer/);
    assert.match(card.html,/2 Min. Fußweg/);
    assert.match(card.html,/Gl. 5.*Gl. 12/s);
    assert.match(card.html,/Ersatzverkehr/);
    assert.match(card.html,/&lt;svg&gt;/);
    first.arrival=t(2);
    show([first,walk,second]);
    assert.match(card.html,/Anschluss gefährdet/);
    show([first,second]);
    assert.match(card.html,/Gehzeit unbekannt/);
    assert.doesNotMatch(card.html,/Puffer/);
  } finally {card.disconnectedCallback();}
});

test("matrix groups shared departures and keeps different departures separate", () => {
  const card = new (types.get("berlin-matrix"))();
  card.setConfig({entity:"route"});
  const t = mins => new Date(Date.now()+mins*60000).toISOString();
  const trip = {line:"S3",when:t(5),arrival:t(25),legs:[{line:"S3"}]};
  const a = {name:"Nord",source:"VBB",rows:[trip]};
  const b = {...a,name:"Süd",rows:[{...trip,arrival:t(30)}]};
  function count() {
    card.hass={states:{route:{attributes:{updated:new Date().toISOString(),departures:a,routes:[a,b]}}}};
    return (card.html.match(/class="start /g)||[]).length;
  }
  try {
    assert.equal(count(),1);
    b.rows[0].when=t(15);
    assert.equal(count(),2);
  } finally {card.disconnectedCallback();}
});
