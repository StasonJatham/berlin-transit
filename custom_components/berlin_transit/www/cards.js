// The same coordinator powers all cards. Render provider text as plain text.
const escapeText = value => String(value ?? "").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
const clock = new Intl.DateTimeFormat("de-DE", {
  hour: "2-digit", minute: "2-digit", timeZone: "Europe/Berlin",
});
function time(value) {
  const ms = Date.parse(value);
  return Number.isFinite(ms) ? clock.format(ms) : "–";
}
const short = name => escapeText(name?.replace(/ \(Berlin\)$/,""));
const css = `
ha-card{padding:18px;color:var(--primary-text-color);font-variant-numeric:tabular-nums}
header,.row,footer{display:flex;align-items:center;gap:10px}
header{font-weight:600;font-size:17px;margin-bottom:12px}
ha-icon{color:var(--primary-color)}
.row{padding:10px 0;border-top:1px solid var(--divider-color);font-size:14px}
b{font-size:15px} .body{flex:1;min-width:0;overflow-wrap:anywhere}
small,footer{color:var(--secondary-text-color);font-size:12px}
small{display:block;margin-top:3px}
footer[hidden]{display:none}
footer{justify-content:space-between;margin-top:12px}
.line{display:inline-block;background:color-mix(in srgb,var(--primary-color) 14%,transparent);padding:3px 7px;border-radius:7px;font-weight:600}
.warn{color:var(--error-color);font-weight:600} .right{text-align:right;white-space:nowrap}
h4{margin:16px 0 6px;font-size:15px} p{line-height:1.45;margin:8px 0}
`;
function row(r) {
  const delay = Math.round(r.delay / 60);
  const state = r.cancelled ? "Fällt aus" : delay>0 ? "+"+delay+" min" : r.delay==null ? "Plan" : "";
  const detail = [r.platform && "Gl. "+escapeText(r.platform).replace(/^Gl\.\s*/,""),short(r.via)].filter(Boolean).join(" · ");
  return `<div class="row"><b>${time(r.when)}</b><div class="body"><span class="line">${escapeText(r.line)}</span> ${short(r.direction)}<small>${detail}</small></div><div class="right">${r.arrival && !r.cancelled ? "→ "+time(r.arrival) : ""}<small class="${r.cancelled||delay>0?"warn":""}">${state}</small></div></div>`;
}
function rows(board,count) {
  if(board.source==="offline") return '<p class="warn">Keine Verbindung</p>';
  return board.rows.slice(0,count).map(row).join("") || "<p>Keine Fahrten im Zeitfenster</p>";
}
function notices(boards) {
  const notes=new Set();
  for(const b of boards) {
    for(const r of b.rows) {
      if(r.cancelled || r.delay>=60) notes.add(time(r.when)+" · "+r.line+" "+(r.direction||r.destination)+" · "+(r.cancelled?"Fällt aus":"+"+Math.round(r.delay/60)+" min"));
    }
    for(const msg of b.alerts) notes.add(msg);
  }
  return [...notes].map(n=>'<div class="row"><div class="body">'+escapeText(n)+'</div></div>').join("") || "<p>Keine Meldungen in den gelieferten Fahrten</p>";
}
window.customCards ??= [];
for(const [kind,title,icon] of [["departures","Abfahrten","train"],["routes","Verbindungen","transit-connection-variant"],["alerts","Verkehrsmeldungen","alert-circle-outline"]]){
  const type="berlin-"+kind;
  if(customElements.get(type)) continue;
  class TransitCard extends HTMLElement {
    static getStubConfig(hass) {
      return {entity:Object.keys(hass.states).find(k=>hass.states[k].attributes.departures?.rows && hass.states[k].attributes.routes) || "sensor.berlin_transit"};
    }
    static getConfigForm(){return {schema:[{name:"entity",required:true,selector:{entity:{integration:"berlin_transit"}}}]};}
    constructor(){
      super();
      const root = this.attachShadow({mode:"open"});
      root.innerHTML = `<style>${css}</style><ha-card>` +
        `<header><ha-icon icon="mdi:${icon}"></ha-icon>${title}</header>` +
        "<section></section><footer hidden><span></span><span></span></footer></ha-card>";
      this.content = root.querySelector("section");
      this.footer = root.querySelector("footer");
    }
    connectedCallback(){this.render();}
    disconnectedCallback(){clearTimeout(this.tick);}
    setConfig(config){
      if(this.config?.entity !== config.entity) this.last=null;
      this.config=config;
      if(this.currentHass)this.hass=this.currentHass;
      else this.render();
    }
    set hass(hass){
      this.currentHass=hass;
      if(!this.config)return;
      const entity=hass.connected===false ? null : hass.states[this.config.entity];
      if(this.last===entity)return;
      this.last=entity;
      this.render();
    }
    render(){
      clearTimeout(this.tick);
      if(!this.isConnected)return;
      const data=this.last?.attributes;
      const age=Math.max(0,Date.now()-Date.parse(data?.updated));
      const remaining=Math.max(240000,(data?.interval || 90)*2000)-age;
      const stale=!data?.departures || this.last.state==="unavailable" || !(remaining>0);
      if(!stale)this.tick=setTimeout(()=>this.render(),remaining);
      this.footer.hidden=stale;
      let body='<p class="warn">Keine aktuellen Fahrplandaten</p>';
      if(!stale){
        const boards=[data.departures,...data.routes];
        const shown=kind==="departures"?boards.slice(0,1):kind==="routes"?data.routes:boards;
        const sources=[...new Set(shown.map(b=>b.source))];
        body=kind==="departures"?rows(data.departures,6):kind==="alerts"?notices(boards):data.routes.map(b=>"<h4>"+short(b.name)+"</h4>"+rows(b,2)).join("")||"Keine Ziele eingerichtet";
        if(sources.includes("offline"))body+='<p class="warn">Daten teilweise nicht verfügbar</p>';
        if(sources.includes("BVG"))body+="<small>Ersatzquelle · Meldungen ggf. unvollständig</small>";
        body="<small>"+short(data.departures.name)+"</small>"+body;
        const source=sources.join(" / ");
        const stamp="Stand "+time(data.updated);
        const [label,updated]=this.footer.children;
        if(label.textContent!==source)label.textContent=source;
        if(updated.textContent!==stamp)updated.textContent=stamp;
      }
      if(this.markup!==body){
        this.content.innerHTML=body;
        this.markup=body;
      }
    }
    getCardSize(){return kind==="alerts"?3:6;}
  }
  customElements.define(type,TransitCard);
  window.customCards.push({type,name:"Berlin Transit · "+title,description:"VBB / BVG · "+title});
}
