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
.itinerary{border-top:1px solid var(--divider-color);font-size:14px;overflow-wrap:anywhere}
.itinerary summary{cursor:pointer;list-style:none;padding:12px 0}
summary::-webkit-details-marker{display:none}
.itinerary>summary:after{content:"";float:right;width:7px;height:7px;border:solid currentColor;border-width:0 2px 2px 0;transform:rotate(45deg);margin:5px 4px}
.itinerary[open]>summary:after{transform:rotate(225deg);margin-top:9px}
.overview{display:inline-flex;flex-wrap:wrap;gap:4px 10px;align-items:center;width:calc(100% - 24px)}
.overview b{font-size:17px}
.overview small{margin:0}
.overview .sub{flex-basis:100%;font-size:13px}
.trip{padding-bottom:12px}
.ride{--rail:var(--primary-color);display:grid;grid-template-columns:42px 14px minmax(0,1fr) auto;gap:6px;align-items:center;position:relative}
.ride:before{content:"";position:absolute;left:54px;width:3px;top:10px;bottom:10px;background:var(--rail)}
.ride i{background:var(--ha-card-background,var(--card-background-color,#fff));border:3px solid var(--rail);border-radius:50%;height:8px;width:8px;z-index:1;justify-self:center}
.ride time{font-weight:600;white-space:nowrap}
.ride .via{grid-column:3/-1;padding:2px 0;color:var(--secondary-text-color);font-size:13px}
.ride summary{padding:7px 0;color:var(--primary-color);list-style:inside disclosure-closed}
.ride details[open] summary{list-style-type:disclosure-open}
.ride .line{color:var(--primary-text-color);margin-right:4px}
.ride .track{font-size:12px;max-width:70px;text-align:right}
.interchange,.notice{font-size:13px;line-height:1.45;margin:10px 0;padding:8px 10px;background:color-mix(in srgb,currentColor 6%,transparent);border-radius:8px}
.tight{color:var(--primary-text-color);border-inline-start:3px solid var(--warning-color,#e89b12);background:color-mix(in srgb,var(--warning-color,#e89b12) 13%,transparent)}
.trip .notice{border-inline-start:3px solid var(--error-color)}
.overview .soon{font-weight:600;color:var(--primary-color)}
.caution{color:var(--primary-text-color);text-decoration:underline;text-decoration-color:var(--warning-color,#e89b12);text-decoration-thickness:2px;text-underline-offset:3px}
.ride .via .line{color:var(--primary-text-color);background:color-mix(in srgb,var(--rail) 17%,transparent)}
.ride .via summary{min-height:20px}
.interchange span{white-space:nowrap}
.ride+.ride{margin-top:12px}
`;
const minutes = (start,end) => (Date.parse(end)-Date.parse(start))/60000;
const duration = n => Number.isFinite(n) ? Math.floor(n)+" Min." : "–";
function connection(prev,next,walks){
  const gap=minutes(prev.arrival,next.departure);
  const walk=walks.length ? walks.reduce((sum,l)=>sum+minutes(l.planned_departure||l.departure,l.planned_arrival||l.arrival),0) : NaN;
  const known=Number.isFinite(walk)&&walk>=0&&Number.isFinite(gap);
  const spare=known?gap-walk:gap;
  const missed=next.reachable===false || spare<0 || gap===0;
  const tight=!missed && spare<=(known?2:4);
  const label=missed?"Anschluss gefährdet":tight?"Knapp":"";
  const hint=missed?label:known?duration(spare)+" Puffer":Number.isFinite(gap)?duration(gap)+" Umstieg":"Umstieg offen";
  const details=[gap>=0?duration(gap)+" Umstieg":"Umstiegszeit unbekannt"];
  if(known)details.push(duration(walk)+" Fußweg",spare<0?duration(-spare)+" fehlen":duration(spare)+" Puffer");
  else details.push("Gehzeit unbekannt");
  if(gap<0)details[0]="Abfahrt vor Ankunft";
  if(next.reachable===false)details[0]="Anschluss laut Anbieter nicht erreichbar";
  return {hint,tight,missed,html:'<div class="interchange '+(missed?"warn":tight?"tight":"")+'">'+(label?'<strong>'+label+'</strong> · ':"")+details.map(d=>"<span>"+d+"</span>").join(" · ")+'</div>'};
}
function ride(l){
  const point=(stamp,planned,name,platform)=>{
    const delay=Math.round(minutes(planned,stamp));
    const track=platform?escapeText(platform).replace(/^Gl\.\s*/,""):"";
    return `<time>${time(stamp)}${delay>0?'<small class="warn">+'+delay+'</small>':""}</time><i></i><strong>${short(name)||"–"}</strong><span class="track">${track?"Gl. "+track:""}</span>`;
  };
  const stops=l.stops||[];
  const mid=stops.length?`<details><summary>${stops.length} Zwischenhalt${stops.length===1?"":"e"}</summary>${stops.map(s=>'<div class="'+(s.cancelled?'warn':'')+'">'+time(s.time)+' '+short(s.name)+(s.cancelled?' · entfällt':'')+'</div>').join("")}</details>`:"";
  return '<div class="ride">'+point(l.departure,l.planned_departure,l.origin,l.start_track)+
    '<div class="via"><span class="line">'+escapeText(l.line||"Fußweg")+'</span>'+short(l.direction)+
    (l.cancelled?' <strong class="warn">Fällt aus</strong>':l.line&&!l.live?' · Plan':'')+mid+'</div>'+
    point(l.arrival,l.planned_arrival,l.destination,l.end_track)+'</div>';
}
function itinerary(r,open,key){
  if(!r.legs?.length)return row(r);
  const notes=new Set(r.alerts||[]);
  const flags=new Set();
  const hints=[];
  let prev=null,walks=[],body="";
  for(const leg of r.legs){
    for(const note of leg.alerts||[])notes.add(note);
    if(!leg.line){walks.push(leg);continue;}
    if(prev){
      const transfer=connection(prev,leg,walks);
      if(transfer.missed)flags.add(transfer.hint);
      else hints.push(transfer.tight?'<strong class="caution">Knapp · '+transfer.hint+'</strong>':transfer.hint);
      body+=transfer.html;
      if(walks.length&&prev.destination!==leg.origin)body+=walks.map(ride).join("");
    }else body+=walks.map(ride).join("");
    walks=[];
    body+=ride(leg);
    prev=leg;
  }
  body+=walks.map(ride).join("");
  if(r.cancelled)flags.add("Fällt aus");
  if(/ersatzverkehr|schienenersatz|\bsev\b/i.test([r.line,...notes].join(" ")))flags.add("Ersatzverkehr");
  else if(notes.size)flags.add("Hinweis");
  const warnings=[...notes].map(n=>'<p class="notice">'+escapeText(n)+'</p>').join("");
  const delay=Math.round(r.delay/60);
  const alert=[delay>0?'+'+delay+' Min.':"",...flags].filter(Boolean).join(" · ");
  const span=minutes(r.when,r.arrival);
  const wait=Math.ceil((Date.parse(r.when)-Date.now())/60000);
  const due=r.cancelled||!Number.isFinite(wait)?"":wait<0?"Abfahrtszeit vorbei":wait===0?"Jetzt":"in "+wait+" Min.";
  return `<details class="itinerary" data-trip="${key}" ${open?"open data-default":""}><summary><span class="overview"><b>${time(r.when)} → ${time(r.arrival)}</b><small class="soon">${due}</small><small>${span>=0?duration(span):""}</small><span class="sub">${escapeText(r.line)}${hints.length&&!r.cancelled?" · "+hints.join(" / "):""}${alert?' · <strong class="warn">'+alert+'</strong>':""}</span></span></summary><div class="trip">${warnings}${body}</div></details>`;
}
function routeBoard(b,index){
  if(!b.rows.length||b.source==="offline")return rows(b,3);
  const first=b.rows.findIndex(r=>!r.cancelled&&Date.parse(r.when)>=Date.now()-60000);
  return b.rows.map((r,i)=>itinerary(r,i===Math.max(first,0),index+"-"+Date.parse(r.planned||r.when)+"-"+encodeURIComponent(r.line))).join("");
}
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
export function draw(kind){
  clearTimeout(this.tick);
  if(!this.isConnected)return;
  if(this.skin!==css){
    this.shadowRoot.querySelector("style").textContent=css;
    this.skin=css;
  }
  const data=this.last?.attributes;
  const age=Math.max(0,Date.now()-Date.parse(data?.updated));
  const remaining=Math.max(240000,(data?.interval || 90)*2000)-age;
  const stale=!data?.departures || this.last.state==="unavailable" || !(remaining>0);
  if(!stale)this.tick=setTimeout(()=>this.render(),kind==="routes"?Math.min(remaining,60000-Date.now()%60000):remaining);
  this.footer.hidden=stale;
  let body='<p class="warn">Keine aktuellen Fahrplandaten</p>';
  if(!stale){
    const boards=[data.departures,...data.routes];
    const shown=kind==="departures"?boards.slice(0,1):kind==="routes"?data.routes:boards;
    const sources=[...new Set(shown.map(b=>b.source))];
    body=kind==="departures"?rows(data.departures,6):kind==="alerts"?notices(boards):data.routes.map((b,i)=>"<h4>"+short(b.name)+"</h4>"+routeBoard(b,i)).join("")||"Keine Ziele eingerichtet";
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
    const expanded=new Map();
    if(kind==="routes"&&!stale){
      for(const d of this.content.querySelectorAll(".itinerary")){
        if(d.open!==d.hasAttribute("data-default")||d.querySelector("details[open]")){
          expanded.set(d.dataset.trip,[d.open,...Array.from(d.querySelectorAll("details"),e=>e.open)]);
        }
      }
    }
    this.content.innerHTML=body;
    if(expanded.size){
      for(const d of this.content.querySelectorAll(".itinerary")){
        const state=expanded.get(d.dataset.trip);
        if(state)[d,...d.querySelectorAll("details")].forEach((el,i)=>el.open=!!state[i]);
      }
    }
    this.markup=body;
  }
}

// HA pushes installed-version changes. One module fetch for all mounted cards.
export const release="1.3.0";
let active=release, renderer=draw, loading=false, retryAfter=0;
const refreshed="berlin-transit-renderer";
async function upgrade(version){
  if(!version||version===active||loading||Date.now()<retryAfter||
     !/^v?\d+\.\d+\.\d+$/.test(version))return;
  loading=true;
  try{
    const url=new URL(import.meta.url);
    url.search="?installed="+version+"&retry="+retryAfter;
    const mod=await import(url.href);
    if(mod.release!==version||typeof mod.draw!=="function")throw Error("Version mismatch");
    renderer=mod.draw;
    active=version;
    retryAfter=0;
    window.dispatchEvent(new Event(refreshed));
  }catch{
    retryAfter=Date.now()+60000;
    console.warn("Berlin Transit: Kartenupdate ausstehend",version);
  }finally{loading=false;}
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
      this.skin=css;
      this.redraw=()=>this.render();
      const root = this.attachShadow({mode:"open"});
      root.innerHTML = `<style>${css}</style><ha-card>` +
        `<header><ha-icon icon="mdi:${icon}"></ha-icon>${title}</header>` +
        "<section></section><footer hidden><span></span><span></span></footer></ha-card>";
      this.content = root.querySelector("section");
      this.footer = root.querySelector("footer");
    }
    connectedCallback(){window.addEventListener(refreshed,this.redraw);this.render();}
    disconnectedCallback(){window.removeEventListener(refreshed,this.redraw);clearTimeout(this.tick);}
    setConfig(config){
      if(this.config?.entity !== config.entity) this.last=null;
      this.config=config;
      if(this.currentHass)this.hass=this.currentHass;
      else this.render();
    }
    set hass(hass){
      this.currentHass=hass;
      const update=hass.states?.["update.berlin_transit"];
      if(update && hass.connected!==false && !update.attributes.in_progress){
        const version=update.attributes.installed_version?.replace(/^v/,"");
        if(version!==active)upgrade(version);
      }
      if(!this.config)return;
      const entity=hass.connected===false ? null : hass.states[this.config.entity];
      if(this.last===entity)return;
      this.last=entity;
      this.render();
    }
    render(){renderer.call(this,kind);}
    getCardSize(){return kind==="alerts"?3:kind==="routes"?15:6;}
  }
  customElements.define(type,TransitCard);
  window.customCards.push({type,name:"Berlin Transit · "+title,description:"VBB / BVG · "+title});
}
