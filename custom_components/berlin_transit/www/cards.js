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
ha-card header button.edit{margin-left:auto;display:grid;place-items:center;flex:none;width:38px;height:38px;border:none;border-radius:50%;background:var(--secondary-background-color);cursor:pointer}
.morning header button.edit{margin:-8px 0 -8px 0}
.morning header small{margin-left:auto;white-space:nowrap}
.stations:not([hidden]){display:grid;gap:12px;padding:14px 0;font-size:14px;border-bottom:1px solid var(--divider-color)}
.morning .stations{padding:16px}
.stations input,.stations textarea{display:block;width:100%;box-sizing:border-box;font:inherit;font-size:16px;padding:10px;margin-top:5px;border-radius:9px;color:inherit;background:var(--secondary-background-color);border:1px solid var(--divider-color)}
.stations [role=status]:empty{display:none}
.stations .actions{display:flex;gap:8px;flex-wrap:wrap}
ha-card .stations button{flex:1;padding:10px 8px;cursor:pointer;text-align:center;border-radius:10px;color:inherit;background:var(--secondary-background-color);border:none;font:inherit}
ha-card .stations button[type=submit]{background:#245eb4;color:white;font-weight:600}
.stations button:disabled{opacity:.55}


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
.morning{--gold:#915300;--green:#00694e;--sky:#00688f;--blue:#2760bc;--muted:var(--secondary-text-color,#59616d);--edge:var(--divider-color,#8884);overflow:hidden;padding:0;container-type:inline-size}
.morning.dark{--gold:#ffce73;--green:#7de4bb;--sky:#99dfff;--blue:#518dff}
.morning header,.morning footer,.pair,.badges,.hero,.tip,.access{display:flex;align-items:center;gap:8px}
.morning header,.morning footer,.pair{justify-content:space-between}
.morning header{font-size:14px;padding:14px 16px;margin:0;border-bottom:1px solid var(--edge)}
.morning header ha-icon{--mdc-icon-size:18px;color:var(--sky)}
.morning footer{padding:9px 16px;margin:0;border-top:1px solid var(--edge)}
.morning footer[hidden]{display:none}
.morning section{font-size:14px;line-height:1.35;overflow-wrap:anywhere}
.morning button{font:inherit;text-align:left;background:none;color:inherit;cursor:pointer;padding:0;border:none;width:100%;min-width:0}
.morning button:hover,.morning button[aria-expanded=true]{background:color-mix(in srgb,var(--sky) 7%,transparent)}
.morning button:focus-visible{outline:2px solid var(--sky);outline-offset:-2px}
.morning .choice,.hero,.tip,.access,.expanded{padding:13px 16px}
.choice+.choice,.expanded,.group+.group,.hero+.group{border-top:1px solid var(--edge)}
.pair strong{font-size:17px;letter-spacing:-.4px}
.pair+.pair{margin-top:7px}
.pair .arrival{font-size:23px}
.badges{flex-wrap:wrap;gap:5px;font-size:13px}
.badge{font-size:13px;font-weight:700;line-height:21px;padding:0 6px;border-radius:5px;background:#2461bb;color:#fff;white-space:nowrap}
.badge.s42{background:#a43d59}.badge.s41{background:#b3482e}.badge.s8{background:#88c761;color:#10250f}
.buffer{font-size:12px;padding:4px 7px;border-radius:7px;text-align:right;font-weight:600;flex-shrink:0;max-width:46%}
.safe,.buffer{color:var(--green)}.buffer{background:color-mix(in srgb,var(--green) 12%,transparent)}
.risk{color:var(--gold)}.buffer.risk,.tip{background:color-mix(in srgb,var(--gold) 12%,transparent);color:var(--gold)}
.morning .warn{color:var(--error-color,#c82e39)}
.tip{font-size:13px;padding-block:10px;font-weight:550}
.tip ha-icon{flex:none;--mdc-icon-size:17px}
.access{font-size:12px;color:var(--muted);background:color-mix(in srgb,currentColor 4%,transparent);padding-block:10px;justify-content:space-between}
.hero b{font-size:33px;letter-spacing:-1px}
.hero strong{margin-left:auto;color:var(--sky)}
.morning small{margin:0;color:var(--muted);font-size:12px}
.path{display:grid;grid-template-columns:1fr 1.65fr 1fr;margin:14px 0 9px}
.path div{position:relative;text-align:center;padding-top:14px}
.path div:first-child{text-align:left}.path div:last-child{text-align:right}
.path div:before{content:"";position:absolute;top:3px;left:0;right:0;height:4px;background:var(--blue)}
.path div:last-child:before{background:var(--rail)}
.path div:nth-child(2):not(:last-child):before{background:linear-gradient(to right,var(--blue) 50%,var(--rail) 50%)}
.path div:after{content:"";box-sizing:border-box;position:absolute;border-radius:50%;background:var(--ha-card-background,var(--card-background-color,#fff));border:3px solid var(--blue);width:12px;height:12px;top:-1px;left:calc(50% - 6px)}
.path div:first-child:after{left:0}.path div:last-child:after{left:auto;right:0;border-color:var(--rail)}
.path div:nth-child(2):not(:last-child):after{border-color:var(--primary-text-color,#283344)}
.path b{font-size:16px;white-space:nowrap}
.path small{margin-top:3px}
.matrix{overflow-x:auto}
.table{display:grid;grid-template-columns:72px repeat(var(--cols),minmax(96px,1fr));min-width:100%;width:max-content;max-width:100%}
.table>div,.table>button{padding:11px 6px;border-bottom:1px solid var(--edge);text-align:left}
.table>div:first-child,.table .start{padding-left:12px}
.table .label{font-size:12px;color:var(--muted);font-weight:600;align-self:stretch}
.table b{display:block;font-size:18px;margin-bottom:3px}
.table .first{background:color-mix(in srgb,var(--sky) 9%,transparent)}
.table .start.first{box-shadow:inset 3px 0 var(--sky)}
.table .mini{font-size:12px;display:block}
.expanded{background:color-mix(in srgb,var(--sky) 3%,transparent)}
.expanded h4{margin-top:0}
.morning section>p,.morning section>small{margin:10px 16px}
@container(max-width:345px){.path b{font-size:14px}.morning .choice,.hero,.expanded{padding:12px}.pair strong{font-size:15px}.pair{flex-wrap:wrap}.hero b{font-size:28px}.table{grid-template-columns:66px repeat(var(--cols),minmax(90px,1fr))}}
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
  return {hint,tight,missed,known,walk,gap,html:'<div class="interchange '+(missed?"warn":tight?"tight":"")+'">'+(label?'<strong>'+label+'</strong> · ':"")+details.map(d=>"<span>"+d+"</span>").join(" · ")+'</div>'};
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
const compactKinds=["overview","matrix","compare"];
const place=name=>short(name)?.replace(/^(S\+U|S|U) /,"").replace(/ Bhf$/,"");
const track=p=>p?"Gl. "+escapeText(p).replace(/^Gl\.\s*/,""):"";
function badge(name){
  const key=["S42","S41","S8"].includes(name)?name.toLowerCase():"";
  return '<span class="badge '+key+'">'+escapeText(name)+'</span>';
}
function journey(r){
  const legs=r.legs||[], rides=legs.filter(l=>l.line);
  const transfers=rides.slice(1).map((next,i)=>{
    const prev=rides[i];
    const walks=legs.slice(legs.indexOf(prev)+1,legs.indexOf(next));
    return {prev,next,...connection(prev,next,walks)};
  });
  const critical=transfers.find(t=>t.missed)||transfers.find(t=>t.tight)||transfers[0];
  const first=rides[0],last=rides.at(-1);
  const start=first?.line||r.line;
  const key=JSON.stringify([r.when,start,first?.origin,r.platform,first?.direction]);
  const risk=critical?.tight||critical?.missed;
  const hint=r.cancelled?"Fällt aus":critical?.hint||(rides.length?"Direkt":"Details");
  const shade=r.cancelled||critical?.missed?"warn":risk?"risk":critical&&!critical.known?"":"safe";
  return {r,rides,first,last,start,key,critical,transfers,hint,shade};
}
function rail(j){
  const {first,last,critical:t,r,rides,transfers}=j;
  const color=last?.line==="S42"?"#d66583":last?.line==="S41"?"#dd7451":last?.line==="S8"?"#79b85a":"var(--primary-color)";
  const center=transfers.length>1?
    '<div><b>'+transfers.length+' Umstiege</b><small>'+transfers.map(x=>place(x.prev.destination)).join(' · ')+'</small></div>':
    t?'<div><b>'+time(t.prev.arrival)+' – '+time(t.next.departure)+'</b><small>'+place(t.prev.destination)+'</small></div>':"";
  const meta=t?[t.gap>=0?duration(t.gap):"",[track(t.prev.end_track),track(t.next.start_track)].filter(Boolean).join(" → ")].filter(Boolean).join(" · "):short(first?.direction);
  return `<div class="path" style="--rail:${color};${center?"":"grid-template-columns:1fr 1fr"}">
    <div><b>${time(r.when)}</b><small>${track(r.platform)}</small></div>${center}
    <div><b>${time(r.arrival)}</b><small>${track(last?.end_track)}</small></div></div>
    <div class="pair"><span class="badges">${rides.map(l=>badge(l.line)).join(" → ")||badge(r.line)}</span><small>${meta||""}</small></div>`;
}
function compact(kind,data,selection){
  const now=Date.now();
  const boards=data.routes.map((b,index)=>{
    const trips=b.rows.filter(r=>Date.parse(r.when)>now-60000).map(journey);
    const chosen=trips.find(j=>!j.r.cancelled&&!j.critical?.missed)||trips.find(j=>!j.r.cancelled)||trips[0];
    return {b,index,trips,chosen};
  });
  if(!boards.length)return "<p>Keine Ziele eingerichtet</p>";
  const groups=new Map();
  const alerts=new Set(),walks=new Set();
  for(const {b,index,trips,chosen} of boards){
    for(const j of trips){
      if(!groups.has(j.key))groups.set(j.key,{...j,cells:[]});
      groups.get(j.key).cells[index]??=j;
      if(j.r.cancelled)alerts.add(time(j.r.when)+" · "+escapeText(j.r.line)+" nach "+place(b.name)+" fällt aus");
      if(j!==chosen&&kind!=="matrix")continue;
      if(j.r.delay>=60)alerts.add(escapeText(j.start)+" "+time(j.r.when)+" · +"+Math.round(j.r.delay/60)+" Min.");
      for(const l of j.rides){
        for(const [name,p] of [[l.origin,l.start_track],[l.destination,l.end_track]]){
          if(p?.includes(" statt "))alerts.add(place(name)+" · "+escapeText(l.line)+" "+track(p));
        }
      }
      for(const a of j.r.alerts||[])alerts.add(escapeText(a));
      for(const t of j.transfers)if(t.known)walks.add("Umstieg in "+place(t.prev.destination)+" · "+duration(t.walk)+" Fußweg");
    }
  }
  const departures=[...groups.values()].sort((a,b)=>Date.parse(a.r.when)-Date.parse(b.r.when));
  const banner=[...alerts].slice(0,2).map(a=>'<div class="tip"><ha-icon icon="mdi:alert-outline"></ha-icon><span>'+a+'</span></div>').join("");
  const first=boards.map(b=>b.chosen).filter(Boolean).sort((a,b)=>Date.parse(a.r.when)-Date.parse(b.r.when))[0];
  const common=first&&boards.every(({chosen})=>!chosen||chosen.key===first.key);
  const empty=b=>b.source==="offline"?"Keine Verbindung":"Keine weitere Fahrt";
  const access=walks.size===1?'<div class="access">'+[...walks][0]+'</div>':"";
  const target=(j,i)=>i+"-"+Date.parse(j.r.planned||j.r.when)+"-"+encodeURIComponent(j.r.line);
  const button=(j,i,cls,body)=>'<button class="'+cls+'" data-route="'+target(j,i)+'" aria-expanded="'+(selection===target(j,i))+'">'+body+'</button>';
  function detail({index,b,trips}){
    const j=trips.find(x=>target(x,index)===selection);
    if(!j)return "";
    return '<div class="expanded"><h4>'+short(b.name)+'</h4>'+trips.map(x=>itinerary(x.r,x===j,target(x,index))).join("")+'</div>';
  }
  if(kind==="matrix"&&first){
    const same=departures.every(j=>j.start===first.start);
    const table='<div class="label">'+(same?badge(first.start)+' ab':'Start')+'</div>'+boards.map(({b})=>'<div class="label">'+place(b.name)+'</div>').join("")+
      departures.map((j,n)=>{
        const cls=n===0?"first":"";
        return '<div class="start '+cls+'"><b>'+time(j.r.when)+'</b><small>'+(same?"":badge(j.start)+" ")+track(j.r.platform)+'</small></div>'+
          boards.map(({index,b})=>{
            const x=j.cells[index];
            return x?button(x,index,cls,'<b>'+(x.r.cancelled?"–":time(x.r.arrival))+'</b><span class="mini '+x.shade+'">'+x.hint+'</span>'):'<div class="'+cls+'">'+(b.source==="offline"?"Offline":"–")+'</div>';
          }).join("");
      }).join("");
    return '<div class="matrix"><div class="table" style="--cols:'+boards.length+'">'+table+'</div></div>'+banner+access+boards.map(detail).join("");
  }
  const list=boards.map(board=>{
    const {index,b,chosen:j}=board;
    if(!j)return '<div class="group choice">'+place(b.name)+' · '+empty(b)+'</div>';
    const pill='<span class="buffer '+j.shade+'">'+j.hint+'</span>';
    const overview=kind==="overview";
    const line=common?badge(j.last?.line||j.start)+" "+track(j.last?.start_track):badge(j.start)+" "+time(j.r.when);
    const title='<div class="pair"><strong>'+place(b.name)+'</strong>'+(overview?'<strong class="arrival">'+time(j.r.arrival)+'</strong>':pill)+'</div>';
    const body=overview?'<div class="pair"><span class="badges">'+line+'</span>'+pill+'</div>':rail(j);
    return '<div class="group">'+button(j,index,"choice",title+body)+detail(board)+'</div>';
  }).join("");
  if(kind!=="overview"||!common)return list+banner+access;
  const wait=Math.max(0,Math.ceil((Date.parse(first.r.when)-now)/60000));
  const hero='<div class="hero">'+badge(first.start)+'<b>'+time(first.r.when)+'</b><small>'+track(first.r.platform)+'</small><strong>'+(wait?"in "+wait+" Min.":"Jetzt")+'</strong></div>';
  const later=departures.filter(j=>j.start===first.start&&Date.parse(j.r.when)>Date.parse(first.r.when)&&j.cells.some(x=>!x.r.cancelled)).slice(0,2);
  return hero+banner+list+(later.length?'<div class="access">Nächste '+escapeText(first.start)+'<b>'+later.map(j=>time(j.r.when)).join(" · ")+'</b></div>':"");
}

// Reuse HA's admin-only reconfigure flow and its shared provider budget.
async function stations(hass,entity,edit){
  const manifest=await hass.callWS({type:"manifest/get",integration:"berlin_transit"});
  if(!manifest.version||/^1\.[0-4]\./.test(manifest.version))throw Error("restart");
  const reg=await hass.callWS({type:"config/entity_registry/get",entity_id:entity});
  if(!reg.config_entry_id||reg.platform!=="berlin_transit")throw Error("Wrong entry");
  const path="config/config_entries/flow";
  const f=await hass.callApi("POST",path,{handler:"berlin_transit",entry_id:reg.config_entry_id});
  if(!f.flow_id||f.step_id!=="reconfigure")throw Error("Unexpected flow");
  const url=path+"/"+f.flow_id;
  let finished=false;
  try{
    const old=Object.fromEntries(f.data_schema.map(s=>[s.name,s.default]));
    if(!old.home||!old.interval)throw Error("Missing settings");
    if(!edit)return old;
    if(["home","destinations","lines"].some(k=>old[k]!==edit.initial[k]))
      return "Strecke wurde inzwischen geändert. Bitte neu öffnen.";
    const result=await hass.callApi("POST",url,{...old,...edit.values});
    finished=result.type==="abort";
    if(finished&&result.reason==="reconfigure_successful")return "";
    const errors=result.errors||{};
    if(errors.lines)return "Linien am Start nicht bestätigt. Bitte prüfen oder den Filter leeren.";
    if(errors.home||errors.destinations||errors.base==="invalid")
      return (errors.home?"Abfahrt":"Ankunft")+": unbekannt, mehrdeutig oder doppelt. Genauen Namen mit S, U oder S+U oder die VBB-ID verwenden.";
    return "Fahrplanauskunft nicht erreichbar. Bitte später erneut versuchen.";
  }finally{
    if(!finished)await hass.callApi("DELETE",url);
  }
}
function stationEditor(card){
  const root=card.shadowRoot, head=root.querySelector("header");
  const existing=root.querySelector(".edit");
  if(!card.currentHass?.user?.is_admin){
    existing?.remove();root.querySelector(".stations")?.remove();return;
  }
  if(existing?.stationEntity===card.config.entity)return;
  existing?.remove();root.querySelector(".stations")?.remove();
  const toggle=document.createElement("button");
  toggle.stationEntity=card.config.entity;
  toggle.className="edit";
  toggle.title="Bahnhöfe ändern";
  toggle.setAttribute("aria-label",toggle.title);
  toggle.setAttribute("aria-expanded","false");
  toggle.innerHTML='<ha-icon icon="mdi:pencil-outline"></ha-icon>';
  head.append(toggle);
  const form=document.createElement("form");
  form.className="stations";
  form.hidden=true;
  head.after(form);
  form.innerHTML=`
    <label>Abfahrt<input name="home" required maxlength="120"></label>
    <label>Ankunft · ein Ziel pro Zeile, maximal vier<textarea name="destinations" rows="2"></textarea></label>
    <label>Abfahrtstafel · Linienfilter, leer für alle<input maxlength="120" name="lines" placeholder="z. B. S3, S5"></label>
    <small>Gilt für alle Karten dieses Sensors.</small>
    <div role="status"></div>
    <div class="actions"><button type="button">Abbrechen</button><button type="submit">Speichern</button></div>`;
  const msg=form.querySelector("[role=status]"),save=form.querySelector("[type=submit]");
  let initial;
  function show(open){
    form.hidden=!open;
    toggle.setAttribute("aria-expanded",String(open));
    if(!open)toggle.focus({preventScroll:true});
  }
  async function run(edit){
    msg.textContent=edit?"Prüfe Bahnhöfe …":"Lade Strecke …";
    toggle.disabled=true;
    for(const input of form.querySelectorAll("input,textarea,button"))input.disabled=true;
    try{
      const result=await stations(card.currentHass,toggle.stationEntity,edit);
      if(edit){
        msg.textContent=result;
        if(!result)show(false);
      }else{
        initial=result;
        for(const k of ["home","destinations","lines"])
          form.querySelector("[name="+k+"]").value=k==="destinations"?result[k].split(/,\s*/).join("\n"):result[k]||"";
        msg.textContent="";
      }
    }catch(err){msg.textContent=err.message==="restart"?"Update ausstehend. Bitte Home Assistant neu starten.":"Bahnhöfe konnten nicht bearbeitet werden. Bitte erneut öffnen.";}
    finally{
      toggle.disabled=false;
      for(const input of form.querySelectorAll("input,textarea,button"))input.disabled=false;
      save.disabled=!initial;
    }
  }
  toggle.onclick=()=>{
    show(form.hidden);
    if(!form.hidden){initial=null;form.reset();run();}
  };
  form.querySelector("[type=button]").onclick=()=>show(false);
  form.onsubmit=e=>{
    e.preventDefault();
    if(save.disabled)return;
    const stops=form.querySelector("textarea").value.split(/[,\n]/).map(s=>s.trim()).filter(Boolean);
    const values={home:form.querySelector("[name=home]").value.trim(),destinations:stops.join(", "),lines:form.querySelector("[name=lines]").value.trim()};
    if(!values.home||!stops.length||stops.length>4||stops.some(s=>s.length>120)){
      msg.textContent="Bitte einen Start und ein bis vier Ziele mit je maximal 120 Zeichen angeben.";return;
    }
    if(Object.keys(values).every(k=>values[k]===initial[k]))show(false);
    else run({initial,values});
  };
}


export function draw(kind){
  clearTimeout(this.tick);
  if(!this.isConnected)return;
  if(this.skin!==css){
    this.shadowRoot.querySelector("style").textContent=css;
    this.skin=css;
  }
  if(this.config)stationEditor(this);
  const mini=compactKinds.includes(kind);
  const data=this.last?.attributes;
  const age=Math.max(0,Date.now()-Date.parse(data?.updated));
  const remaining=Math.max(240000,(data?.interval || 90)*2000)-age;
  const stale=!data?.departures || this.last.state==="unavailable" || !(remaining>0);
  if(!stale)this.tick=setTimeout(()=>this.render(),(mini||kind==="routes")?Math.min(remaining,60000-Date.now()%60000):remaining);
  this.footer.hidden=stale||mini;
  if(mini&&this.header){
    const [station,stamp]=this.header.querySelectorAll("span,small");
    const name=data?.departures?.name?.replace(/ \(Berlin\)$/,"")||"Berlin Transit";
    if(station.textContent!==name)station.textContent=name;
    const label=stale?"":time(data.updated)+" Uhr";
    if(stamp.textContent!==label)stamp.textContent=label;
  }
  let body='<p class="warn">Keine aktuellen Fahrplandaten</p>';
  if(!stale){
    const boards=[data.departures,...data.routes];
    const shown=kind==="departures"?boards.slice(0,1):kind==="routes"?data.routes:boards;
    const sources=[...new Set(shown.map(b=>b.source))];
    body=mini?compact(kind,data,this.selection):kind==="departures"?rows(data.departures,6):kind==="alerts"?notices(boards):data.routes.map((b,i)=>"<h4>"+short(b.name)+"</h4>"+routeBoard(b,i)).join("")||"Keine Ziele eingerichtet";
    if(sources.includes("offline"))body+='<p class="warn">Daten teilweise nicht verfügbar</p>';
    if(sources.includes("BVG"))body+="<small>Ersatzquelle · Meldungen ggf. unvollständig</small>";
    if(!mini)body="<small>"+short(data.departures.name)+"</small>"+body;
    const source=sources.join(" / ");
    const stamp="Stand "+time(data.updated);
    const [label,updated]=this.footer.children;
    if(label.textContent!==source)label.textContent=source;
    if(updated.textContent!==stamp)updated.textContent=stamp;
  }
  if(this.markup!==body){
    const expanded=new Map();
    if((mini||kind==="routes")&&!stale){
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
export const release="1.5.0";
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
for(const [kind,title,icon] of [["departures","Abfahrten","train"],["routes","Verbindungen","transit-connection-variant"],["alerts","Verkehrsmeldungen","alert-circle-outline"],
  ["overview","Ziele auf einen Blick","train"],
  ["matrix","Abfahrtsmatrix","train"],
  ["compare","Strecken im Vergleich","train"]]){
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
      if(compactKinds.includes(kind)){
        this.shell=root.querySelector("ha-card");
        this.header=root.querySelector("header");
        this.shell.className="morning";
        this.header.innerHTML='<div class="badges"><ha-icon icon="mdi:train"></ha-icon><span>Berlin Transit</span></div><small></small>';
        this.content.onclick=e=>{
          const button=e.target.closest("button[data-route]");
          if(!button)return;
          const id=button.dataset.route;
          this.selection=this.selection===id?null:id;
          this.render();
          const focus=Array.from(this.content.querySelectorAll("button")).find(b=>b.dataset.route===id);
          focus?.focus({preventScroll:true});
          if(this.selection)this.content.querySelector(".expanded")?.scrollIntoView({block:"nearest"});
        };
      }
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
      this.shell?.classList.toggle("dark",hass.themes?.darkMode??window.matchMedia?.("(prefers-color-scheme: dark)").matches);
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
