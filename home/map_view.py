"""Interactive school map rendered with deck.gl + MapLibre inside a Streamlit HTML component.
Why not st.pydeck_chart: we need (a) a glow on the hovered school's catchment ring (cross-layer highlight) and
(b) our own hover rule: dots win; optionally 'smallest catchment containing the cursor' wins.
"""
import json
import math

TEMPLATE = r"""<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://unpkg.com/maplibre-gl@3.6.2/dist/maplibre-gl.css">
<style>html,body,#map{margin:0;height:100%;width:100%;font-family:system-ui,sans-serif}
#tip{position:absolute;pointer-events:none;display:none;z-index:9;background:#1d222b;color:#e8ebf2;border-radius:10px;padding:12px 14px;max-width:340px;box-shadow:0 4px 16px rgba(0,0,0,.35);font-size:13px}
#tip table{border-collapse:collapse;width:100%}</style></head><body><div id="map"></div><div id="tip"></div>
<script src="https://unpkg.com/maplibre-gl@3.6.2/dist/maplibre-gl.js"></script>
<script src="https://unpkg.com/deck.gl@8.9.36/dist.min.js"></script>
<script>
const D = __DATA__;
const S = D.schools;
const map = new maplibregl.Map({container:'map', style:'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json',
  center:[D.view.lon, D.view.lat], zoom:D.view.zoom});
map.addControl(new maplibregl.NavigationControl({showCompass:false}), 'top-right');
let hov = -1;
const px = {pixels:'pixels'};

function glowLayers(i){
  if(i < 0) return [];
  const s = S[i], col = [s.lr, s.lg, s.lb];
  const base = {data:[s], getPosition:d=>[d.lon,d.lat], filled:false, stroked:true, lineWidthUnits:'pixels', pickable:false,
                getRadius: s.has ? s.radius : 60, radiusMinPixels: s.has ? 4 : 13};
  return [
    new deck.ScatterplotLayer({...base, id:'glow_outer', getLineColor:[...col,45], getLineWidth:16}),
    new deck.ScatterplotLayer({...base, id:'glow_mid',   getLineColor:[...col,95], getLineWidth:9}),
    new deck.ScatterplotLayer({...base, id:'glow_core',  getLineColor:[...col,255], getLineWidth:3.5}),
  ];
}
function build(){
  const L = [];
  if(D.overlay) L.push(new deck.HeatmapLayer({id:'ov', data:D.overlay, getPosition:d=>[d.lon,d.lat], getWeight:d=>d.value, radiusPixels:50, opacity:.5}));
  if(D.showB) L.push(new deck.GeoJsonLayer({id:'b', data:D.boroughs, stroked:true, filled:true, getFillColor:[120,120,120,12], getLineColor:[90,90,110,200], lineWidthMinPixels:1.5, pickable:false}));
  if(D.showO) L.push(new deck.GeoJsonLayer({id:'o', data:D.outline, stroked:true, filled:false, getLineColor:[20,20,60,255], lineWidthMinPixels:3.5, pickable:false}));
  if(D.showL) L.push(new deck.TextLayer({id:'l', data:D.labels, getPosition:d=>[d.lon,d.lat], getText:d=>d.name, getSize:14, getColor:[60,60,80,220]}));
  L.push(new deck.ScatterplotLayer({id:'areas', data:D.order.map(i=>S[i]), getPosition:d=>[d.lon,d.lat], getRadius:d=>d.radius,
    getFillColor:d=>[d.r,d.g,d.b,d.alpha], getLineColor:d=>[d.lr2,d.lg2,d.lb2], getLineWidth:d=>d.lw, lineWidthUnits:'pixels',
    stroked:true, radiusMinPixels:4, pickable:false}));
  L.push(...glowLayers(hov));
  L.push(new deck.ScatterplotLayer({id:'dots', data:S, getPosition:d=>[d.lon,d.lat], getRadius:60, radiusMinPixels:6, radiusMaxPixels:10,
    getFillColor:d=>[d.r,d.g,d.b,255], getLineColor:d=>[d.dr,d.dg,d.db], getLineWidth:d=>d.dw, lineWidthUnits:'pixels', stroked:true, pickable:true}));
  if(D.pin){
    L.push(new deck.ScatterplotLayer({id:'pin1', data:[D.pin], getPosition:d=>[d.lon,d.lat], getRadius:1, radiusMinPixels:20, getFillColor:[37,99,235,70]}));
    L.push(new deck.ScatterplotLayer({id:'pin2', data:[D.pin], getPosition:d=>[d.lon,d.lat], getRadius:1, radiusMinPixels:8, getFillColor:[37,99,235,255],
      getLineColor:[255,255,255], getLineWidth:3, lineWidthUnits:'pixels', stroked:true}));
  }
  return L;
}
const overlay = new deck.MapboxOverlay({layers: build(), pickingRadius: 10, onHover: onHover});
map.addControl(overlay);

function metres(lon1,lat1,lon2,lat2){const p=Math.PI/180,a=Math.sin((lat2-lat1)*p/2)**2+Math.cos(lat1*p)*Math.cos(lat2*p)*Math.sin((lon2-lon1)*p/2)**2;return 12742000*Math.asin(Math.sqrt(a));}
function onHover(info){
  let i = -1;
  if(info && info.layer && info.layer.id==='dots' && info.index>=0) i = info.index;          // rule 1: the dot under the cursor
  else if(D.hoverInside && info && info.coordinate){                                             // rule 2: smallest circle containing the cursor
    let best=Infinity;
    for(const k of D.order){const s=S[k]; if(metres(s.lon,s.lat,info.coordinate[0],info.coordinate[1])<=s.radius && s.radius<best){best=s.radius;i=k;}}
  }
  const tip=document.getElementById('tip');
  if(i!==hov){hov=i; overlay.setProps({layers: build()});}
  if(i<0){tip.style.display='none';return;}
  tip.innerHTML=S[i].tip; tip.style.display='block';
  const W=window.innerWidth,H=window.innerHeight,r=tip.getBoundingClientRect();
  let x=info.x+16,y=info.y+16; if(x+r.width>W-8)x=info.x-r.width-16; if(y+r.height>H-8)y=Math.max(8,H-r.height-8);
  tip.style.left=Math.max(8,x)+'px'; tip.style.top=y+'px';
}
</script></body></html>"""


def _clean(v):
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    return v


def render(payload: dict) -> str:
    js = json.dumps(payload, default=lambda o: _clean(float(o)) if hasattr(o, "__float__") else str(o), allow_nan=False)
    return TEMPLATE.replace("__DATA__", js.replace("</", "<\\/"))
