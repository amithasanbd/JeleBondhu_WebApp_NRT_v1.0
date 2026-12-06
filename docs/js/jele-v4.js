/* JeleBondhu DTO V4 — no hard-gate relaxation. Data provenance is visible. */
(()=>{"use strict";
const BASE="data/", $=id=>document.getElementById(id);
const NAMES=["VERY LOW","LOW","FAIR","MODERATE","HIGH","VERY HIGH"];
const NAMES_BN=["অত্যন্ত কম","কম","মোটামুটি","মধ্যম","বেশি","অত্যন্ত বেশি"];
const STATE_BN={NO_GO:"যাবেন না",NO_ADVISORY:"যাত্রার পরামর্শ নেই",UNKNOWN:"তথ্য অজানা",CAUTION:"সতর্ক থাকুন",LOW_POTENTIAL:"কম সম্ভাবনা",FAVOURABLE:"অনুকূল"};
function cn(i){return i<0?"—":(S.lang==="bn"?NAMES_BN:NAMES)[i]}
function sl(s){return S.lang==="bn"?(STATE_BN[s]||s):String(s).replace(/_/g," ")}
const COLORS=["#244bb7","#1584bd","#09a89f","#e0c74c","#f28c32","#e83d48"];
const STATES=["NO_GO","NO_ADVISORY","UNKNOWN","CAUTION","LOW_POTENTIAL","FAVOURABLE"];
const STATECOLOR={NO_GO:"#c73d43",NO_ADVISORY:"#74818a",UNKNOWN:"#8e71b4",CAUTION:"#db9a2d",LOW_POTENTIAL:"#3879a7",FAVOURABLE:"#168b64"};
const dict={
en:{
 research:"Bangladesh marine research prototype",workspaces:"WORKSPACES",nav_map:"PFZ intelligence map",nav_fisher:"Fisher advisory",nav_weather:"Marine conditions",nav_landings:"Landing centres",nav_science:"Scientific evidence",
 sidebar_note:"Six classes show relative environmental potential, not predicted fish catches or clearance to sail.",legacy_science:"Original scientific interface ↗",legacy_fisher:"Original fisher interface ↗",footer_brand:"Friend of fishermen · Guided by ocean intelligence",
 eyebrow:"BANGLADESH EXCLUSIVE ECONOMIC ZONE",title:"Live ocean and environmental PFZ explorer",subtitle:"Research-model suitability · NRT marine forecasts · transparent safety restrictions",
 gps:"⌖ Find my location",gps_short:"⌖ GPS",refresh:"↻ Refresh",safety_title:"Research guidance only",safety_detail:"Official BMD warnings and fisheries restrictions require independent verification. High PAI never means safe passage.",official_bmd:"Check official BMD ↗",
 stations:"EEZ research cells",grid:"2,125-point analytical lattice",pai_coverage:"PAI coverage",valid_cells:"Cells with a valid score",forecast_time:"Data issued (BST)",calibration:"PAI-NRT validation",experimental:"Experimental until independently calibrated",
 map_kicker:"GEOAI · DIGITAL TWIN OCEAN",map_title:"Bangladesh EEZ environmental suitability zoning",map_sub:"Six relative PAI classes for each time-matched ocean forecast, separate from vessel permissions.",map_layer:"Map layer",vessel:"Vessel",now:"NOW",h24:"+24 HOURS",h48:"+48 HOURS",h72:"+72 HOURS",
 grounds:"Fishing grounds",landing_overlay:"Landings",mpa:"MPA candidates",ifa:"IFA outline",lite:"Low-data mode",map_loading:"Loading EEZ map…",
 station_detail:"SELECTED RESEARCH CELL",env_potential:"Environmental PAI (research)",trip_verdict:"Trip advisory — separate safety gate",filter1:"Ecological suitability",filter2:"Vessel & marine safety",filter3:"Regulatory sustainability",components:"MODEL COMPONENTS",depth:"Depth",
 get_weather:"◉ Fetch live wave, wind & SST",favorite:"☆ Save this area",not_legal:"PAI is not predicted catch, safety clearance or a fishing licence.",
 fisher_kicker:"FISHER-FIRST · বাংলা / EN",fisher_title:"Fisher advisory — four essential answers",speak:"🔊 Listen",where:"Where might fish find suitable conditions?",sea:"What is the sea like?",when:"When can I depart?",legal:"Are there fishing restrictions?",ecology_only:"Environmental potential only",openmeteo_label:"Latest available point forecast",never_infer:"Unverified warnings never mean clearance",verify_dof:"Verify current DoF instructions",
 weather_kicker:"ON-DEMAND PROVIDER FORECAST",weather_title:"Marine weather & ocean conditions",wave:"Wave",swell:"Swell",wind:"Wind",gust:"Gust",sst:"SST",sss:"SSS (CMEMS)",period:"Wave period",current:"Current",
 local:"LOCATION & COASTAL PORTS",nearby:"Nearest fish landing centres",gps_hint:"Allow location permission for nearby-landing distances. Coordinates stay in your browser.",distance_note:"Straight-line distances, not navigational routes. Landing locations are project-supplied and not field-verified.",
 audit:"TRANSPARENT SCIENTIFIC EVIDENCE",evidence_title:"Why this is a research prototype",warn:"BMD warning verification",pai_cal:"PAI-NRT calibration",six_method:"Six-class method",relative_sextiles:"Within-forecast spatial sextiles",closure:"Fisheries closure calendar",data_mode:"Publication mode",species:"Species prediction",not_validated:"Not independently validated",manifest:"Data manifest ↗",csv:"↓ Download research PAI CSV",
 hotspots_kicker:"EEZ-WIDE ECOLOGICAL RANKING",hotspots_title:"Top environmental PFZ research locations",hotspots_note:"Ranked by experimental PAI, NOT confirmed catches or permitted fishing sites.",station_search:"Find station ID",search:"Find",species_profiles:"Species profiles (26)",species_disclaimer:"Descriptive only. No approved species-specific predictive model; species selection does not change PFZ.",
 footer_research:"Research prototype only. No guaranteed catches, safe sailing, or permission to fish.",unavailable:"Unavailable",no_advisory:"NO ADVISORY",unknown:"UNKNOWN",awaiting:"Data pending",not_current:"Expired / not current",valid:"Forecast data current",gps_prompt:"Allow GPS access in your browser, or select a station on the map.",gps_denied:"Location unavailable or permission denied. Distances use selected cell instead.",
 six_desc:"Six classes are relative EEZ sextiles for the chosen forecast; not historical PAI thresholds, catch probabilities, or safety recommendations.",ocean_missing:"PAI not available at this valid hour. No current values were substituted.",bmd_missing:"BMD bulletin not verified — NO ADVISORY.",no_favourable:"Favourable fishing-trip release requires independent calibration and verified official warnings.",reg_check:"Check official fisheries regulations",nrt:"NRT dataset",stale:"Expired NRT data — not a current advisory",missing_source:"Cannot load the data source",weather_missing:"Live point forecast unavailable",weather_current:"Open-Meteo forecast",fav:"Environmental potential: very high (experimental)",landing_from_gps:"Distances measured from your GPS position",landing_from_cell:"Distances measured from selected EEZ cell"
},
bn:{
 research:"বাংলাদেশের সামুদ্রিক গবেষণা প্রোটোটাইপ",workspaces:"অ্যাপের বিভাগ",nav_map:"সম্ভাব্য মাছের এলাকা",nav_fisher:"জেলেদের পরামর্শ",nav_weather:"সমুদ্রের আবহাওয়া",nav_landings:"মাছ অবতরণ কেন্দ্র",nav_science:"বৈজ্ঞানিক তথ্য",
 sidebar_note:"ছয় রং পরিবেশগত সম্ভাবনা বোঝায়; মাছ পাওয়ার নিশ্চয়তা বা সমুদ্রে যাওয়ার অনুমতি নয়।",legacy_science:"পুরোনো বিজ্ঞানী পৃষ্ঠা ↗",legacy_fisher:"পুরোনো জেলে পৃষ্ঠা ↗",footer_brand:"জেলেদের বন্ধু · সমুদ্রের তথ্যের সহায়তা",
 eyebrow:"বাংলাদেশের একচেটিয়া অর্থনৈতিক সমুদ্র এলাকা",title:"জেলেবন্ধু: সমুদ্র ও সম্ভাব্য মাছের এলাকার তথ্য",subtitle:"গবেষণাভিত্তিক সম্ভাবনা · সামুদ্রিক পূর্বাভাস · সতর্কতা ও নিষেধাজ্ঞা",
 gps:"⌖ আমার অবস্থান",gps_short:"⌖ জিপিএস",refresh:"↻ হালনাগাদ",safety_title:"গবেষণার তথ্য—ভ্রমণ অনুমতি নয়",safety_detail:"সরকারি আবহাওয়া সতর্কতা ও মাছ ধরার বিধি আলাদাভাবে যাচাই করুন। বেশি PAI মানেই নিরাপদ সমুদ্রযাত্রা নয়।",official_bmd:"বিএমডির সতর্কবার্তা ↗",
 stations:"গবেষণার সমুদ্রকোষ",grid:"২,১২৫টি গবেষণা কোষ",pai_coverage:"PAI তথ্য আছে",valid_cells:"যেসব কোষে মান আছে",forecast_time:"প্রকাশের সময় (বিডিটি)",calibration:"মডেলের যাচাই",experimental:"স্বাধীন যাচাই শেষ হয়নি",
 map_kicker:"জিওএআই · ডিজিটাল টুইন ওশান",map_title:"বাংলাদেশ EEZ-এর পরিবেশগত মাছের সম্ভাবনার মানচিত্র",map_sub:"আসল সমুদ্র-পূর্বাভাসের ভিত্তিতে ছয় শ্রেণি; নিরাপদ যাত্রার অনুমতির সঙ্গে এক নয়।",map_layer:"মানচিত্রের বিষয়",vessel:"নৌযান",now:"এখন",h24:"২৪ ঘণ্টা",h48:"৪৮ ঘণ্টা",h72:"৭২ ঘণ্টা",
 grounds:"মাছ ধরার মাঠ",landing_overlay:"অবতরণ কেন্দ্র",mpa:"সংরক্ষিত এলাকার প্রার্থী সীমানা",ifa:"উপকূলীয় এলাকা",lite:"কম ডাটা",map_loading:"মানচিত্র লোড হচ্ছে…",
 station_detail:"নির্বাচিত গবেষণা কোষ",env_potential:"পরিবেশগত PAI (গবেষণা)",trip_verdict:"সমুদ্রযাত্রার পরামর্শ—নিরাপত্তা আলাদা",filter1:"পরিবেশগত সম্ভাবনা",filter2:"নৌযান ও সমুদ্রের নিরাপত্তা",filter3:"মাছ ধরার নিয়ম ও সংরক্ষণ",components:"মডেলের সূচক",depth:"গভীরতা",
 get_weather:"◉ ঢেউ, বাতাস ও SST দেখুন",favorite:"☆ এলাকাটি সংরক্ষণ করুন",not_legal:"PAI মাছ ধরা, নিরাপত্তা বা সরকারি অনুমতির নিশ্চয়তা নয়।",
 fisher_kicker:"জেলে-বান্ধব · বাংলা / EN",fisher_title:"জেলেদের জন্য চারটি জরুরি তথ্য",speak:"🔊 শুনুন",where:"কোথায় মাছের উপযোগী পরিবেশ?",sea:"সমুদ্রের অবস্থা কেমন?",when:"কখন যাওয়া যাবে?",legal:"মাছ ধরার নিষেধাজ্ঞা আছে?",ecology_only:"শুধু পরিবেশগত সম্ভাবনা",openmeteo_label:"সর্বশেষ প্রাপ্ত আবহাওয়া তথ্য",never_infer:"সতর্কতা যাচাই ছাড়া যাত্রার অনুমতি নয়",verify_dof:"মৎস্য অধিদপ্তরের নির্দেশনা দেখুন",
 weather_kicker:"সরাসরি সরবরাহকারীর পূর্বাভাস",weather_title:"সমুদ্রের আবহাওয়া ও অবস্থা",wave:"ঢেউ",swell:"সোয়েল",wind:"বাতাস",gust:"দমকা বাতাস",sst:"সমুদ্রপৃষ্ঠের তাপমাত্রা",sss:"লবণাক্ততা (CMEMS)",period:"ঢেউয়ের সময়কাল",current:"স্রোত",
 local:"অবস্থান ও উপকূলীয় কেন্দ্র",nearby:"কাছের মাছ অবতরণ কেন্দ্র",gps_hint:"অনুমতি দিলে কাছের কেন্দ্র দেখাবে। জিপিএস তথ্য আপনার ব্রাউজারেই থাকবে।",distance_note:"সোজা রেখার দূরত্ব, নৌপথ নয়। অবস্থানগুলো প্রকল্পে সরবরাহকৃত, মাঠে যাচাইকৃত নয়।",
 audit:"স্বচ্ছ বৈজ্ঞানিক তথ্য",evidence_title:"কেন এটি গবেষণা প্রোটোটাইপ",warn:"বিএমডি সতর্কতার যাচাই",pai_cal:"PAI-NRT-এর ক্যালিব্রেশন",six_method:"ছয় শ্রেণির পদ্ধতি",relative_sextiles:"সেই পূর্বাভাসের ছয় সমান অংশ",closure:"মৎস্য নিষেধাজ্ঞার তালিকা",data_mode:"প্রকাশনার ধরন",species:"প্রজাতিভিত্তিক পূর্বাভাস",not_validated:"স্বাধীনভাবে যাচাইকৃত নয়",manifest:"তথ্যের উৎস ↗",csv:"↓ গবেষণার PAI CSV নামান",
 hotspots_kicker:"EEZ জুড়ে পরিবেশগত সম্ভাবনা",hotspots_title:"উচ্চ পরিবেশগত সম্ভাবনার গবেষণা কোষ",hotspots_note:"পরীক্ষামূলক PAI অনুযায়ী ক্রম। মাছ পাওয়া বা মাছ ধরার অনুমতি নয়।",station_search:"স্টেশন আইডি খুঁজুন",search:"খুঁজুন",species_profiles:"২৬ প্রজাতির পরিচিতি",species_disclaimer:"শুধু বর্ণনামূলক তথ্য। অনুমোদিত প্রজাতি-নির্দিষ্ট পূর্বাভাস নেই; প্রজাতি নির্বাচন করলে PAI মানচিত্র বদলায় না।",
 footer_research:"শুধু গবেষণার প্রোটোটাইপ। মাছ, নিরাপদ যাত্রা বা মাছ ধরার অনুমতির নিশ্চয়তা নেই।",unavailable:"পাওয়া যায়নি",no_advisory:"যাত্রার পরামর্শ নেই",unknown:"অজানা",awaiting:"তথ্য আসছে",not_current:"মেয়াদ শেষ",valid:"পূর্বাভাস হালনাগাদ",gps_prompt:"ব্রাউজারে GPS অনুমতি দিন, অথবা মানচিত্রে কোষ বেছে নিন।",gps_denied:"GPS পাওয়া যায়নি। নির্বাচিত কোষ থেকে দূরত্ব দেখানো হচ্ছে।",
 six_desc:"ছয় শ্রেণি নির্বাচিত পূর্বাভাসে EEZ-এর আপেক্ষিক স্কোর; মাছের সম্ভাবনা, অতীতের PAI সীমা বা নিরাপদ যাত্রার অনুমতি নয়।",ocean_missing:"এই সময়ের জন্য PAI নেই। বর্তমান মানকে ভবিষ্যতের মান ধরা হয়নি।",bmd_missing:"BMD সতর্কতা যাচাই হয়নি—যাত্রার পরামর্শ নেই।",no_favourable:"উপযুক্ত যাত্রার পরামর্শের আগে স্বাধীন ক্যালিব্রেশন ও সরকারি সতর্কতা যাচাই প্রয়োজন।",reg_check:"সরকারি মৎস্য বিধি যাচাই করুন",nrt:"NRT তথ্য",stale:"NRT তথ্যের মেয়াদ শেষ—হালনাগাদ পরামর্শ নয়",missing_source:"উৎসের তথ্য লোড হয়নি",weather_missing:"আবহাওয়ার পূর্বাভাস পাওয়া যায়নি",weather_current:"Open-Meteo পূর্বাভাস",fav:"পরিবেশগত সম্ভাবনা: অত্যন্ত বেশি (পরীক্ষামূলক)",landing_from_gps:"GPS থেকে দূরত্ব হিসাব",landing_from_cell:"নির্বাচিত সমুদ্র কোষ থেকে দূরত্ব হিসাব"
}};
const S={lang:localStorage.getItem("jb.v4.lang")||"bn",mode:"scientific",manifest:null,fl:null,geo:null,details:null,stations:[],landing:[],features:[],h:0,layer:"pai",vessel:"COUNTRY",sel:0,
 forecast:{},m:null,grid:[],overlay:{},low:localStorage.getItem("jb.v4.lite")==="1"||["slow-2g","2g"].includes(navigator.connection?.effectiveType),gps:null,gpsMarker:null,wx:null,wxLoc:null,base:null,bounds:null,edges:[],score:[],onTime:false};
function tr(k){return (dict[S.lang]||dict.en)[k]||dict.en[k]||k}
function set(id,val){let e=$(id);if(e)e.textContent=val??"—";}
function num(x,d=2){return x!=null&&Number.isFinite(Number(x))?Number(x).toFixed(d):"—"}
function fmt(t){if(!t)return "—";let d=new Date(String(t).replace(/Z$/,"")+"Z");return isNaN(d)?"—":new Intl.DateTimeFormat(S.lang==="bn"?"bn-BD":"en-GB",{timeZone:"Asia/Dhaka",day:"2-digit",month:"short",hour:"2-digit",minute:"2-digit"}).format(d)+" BST";}
function deg(x){return Number(x).toFixed(4)+"°"}
function source(path){return BASE+path+"?v="+encodeURIComponent(S.manifest?.advisory_run_utc||Date.now())}
async function getJSON(url){let r=await fetch(url,{cache:"no-store",credentials:"same-origin"});if(!r.ok)throw Error(url+" HTTP "+r.status);return r.json()}
function haversine(a,b,c,d){let rad=Math.PI/180,r=6371,dy=(c-a)*rad,dx=(d-b)*rad,x=Math.sin(dy/2)**2+Math.cos(a*rad)*Math.cos(c*rad)*Math.sin(dx/2)**2;return 2*r*Math.asin(Math.sqrt(x))}
function quantile(a,q){let x=a.slice().sort((a,b)=>a-b),v=(x.length-1)*q,k=Math.floor(v);return x.length?x[k]+(x[Math.min(k+1,x.length-1)]-x[k])*(v-k):null}
function classOf(v){if(!Number.isFinite(v)||!S.edges?.length)return -1;return S.edges.reduce((a,e)=>a+(v>=e),0)}
function stateAt(i){let c=S.h===0?S.fl?.classes?.[S.vessel]?.now:S.forecast[S.h]?.classes?.[S.vessel];if(!c||!Array.isArray(c.st))return "UNKNOWN";return STATES[c.st[i]]||"UNKNOWN"}
function snap(){return S.h===0?S.fl?.classes?.[S.vessel]?.now:S.forecast[S.h]?.classes?.[S.vessel]}
function environment(){return S.h===0?S.fl?.environmental_now:S.forecast[S.h]?.environmental}
function envArray(k){let e=environment();if(e&&Array.isArray(e[k]))return e[k];if(S.h===0&&k==="pai"&&S.features.length)return S.features.map(x=>x.properties?.pai??null);
 if(S.h===0&&S.details?.comp?.[k])return S.details.comp[k];return null;}
function selected(){return S.stations[S.sel]}
function paiClassOf(value){
 const all=envArray("pai")||[];
 const vals=all.filter(v=>v!=null&&Number.isFinite(+v)).map(Number);
 const edges=environment()?.class_edges?.length===5?environment().class_edges:(vals.length>=30?[1/6,2/6,3/6,4/6,5/6].map(q=>quantile(vals,q)):[]);
 return value==null||!Number.isFinite(+value)||edges.length!==5?-1:edges.reduce((n,edge)=>n+(+value>=edge),0)
}
function drawLegend(){
 let e=$("legend");if(!e)return;
 if(S.layer==="state"){e.innerHTML=Object.entries(STATECOLOR).map(([n,c])=>`<span class="item"><i style="background:${c}"></i>${sl(n)}</span>`).join("");return}
 if(S.layer==="pai"&&S.edges.length){e.innerHTML=NAMES.map((n,i)=>`<span class="item"><i style="background:${COLORS[i]}"></i>${cn(i)} ${i===5?"≥"+num(S.edges[4],3):i===0?"<"+num(S.edges[0],3):""}</span>`).join("")+'<span class="item"><i style="background:#95a4b0"></i>No data</span>';return}
 e.innerHTML='<span class="item"><i style="background:linear-gradient(90deg,#244bb7,#09a89f,#e0c74c,#e83d48);width:100px"></i>0 — 1 (research scale)</span><span class="item"><i style="background:#95a4b0"></i>No data</span>';
}
function colorAt(i){
 if(S.layer==="state")return STATECOLOR[stateAt(i)]||"#9ca3af";
 let v=S.score[i];if(!Number.isFinite(v))return "#95a4b0";
 if(S.layer==="pai"){let cls=classOf(v);return cls>=0?COLORS[cls]:"#95a4b0"}
 if(S.layer==="sst")return COLORS[Math.max(0,Math.min(5,Math.floor((v-18)/4)))];
 if(S.layer==="sss")return COLORS[Math.max(0,Math.min(5,Math.floor((v-20)/4)))];
 return COLORS[Math.max(0,Math.min(5,Math.floor(Math.max(0,Math.min(v,1))*6)))];
}
function changeLayer(){let x=envArray(S.layer);S.score=x?x.map(v=>v==null?NaN:Number(v)):[];
 if(S.layer==="state")S.score=S.stations.map((_,i)=>STATES.indexOf(stateAt(i)));
 else if(S.layer==="pai")S.score=envArray("pai")?.map(v=>v==null?NaN:Number(v))||[];
 else if(S.layer!=="state")S.score=x?x.map(v=>v==null?NaN:Number(v)):[];
 let p=S.layer==="pai"?S.score.filter(Number.isFinite):[];
 let e=environment();
 S.edges=S.layer==="pai"&&e?.class_edges?.length===5?e.class_edges:p.length>=30?[1/6,2/6,3/6,4/6,5/6].map(q=>quantile(p,q)):[];
 S.grid.forEach((r,i)=>r.setStyle({fillColor:colorAt(i),fillOpacity:(Number.isFinite(S.score[i])||S.layer==="state")? .83 : .28}));
 drawLegend();detail();renderTopSpots();
 let stamp=(environment()?.source_valid_utc||S.details?.pai_valid_utc);
 let valid=S.h===0?S.fl?.classes?.COUNTRY?.now?.valid_utc:S.forecast[S.h]?.classes?.COUNTRY?.valid_utc;
 let label=S.h===0?"Current snapshot":"+"+S.h+" h";
 $("map-message").textContent=(S.layer==="state"?"Trip-screen status; UNKNOWN and NO_ADVISORY are not favourable permissions.":tr("six_desc"))+
 (S.layer!=="state"?" | Ocean valid: "+fmt(stamp):"")+" | Advisory valid: "+fmt(valid)+(S.onTime?"":" | "+tr("stale"));
}
function setLayer(name){S.layer=name;$("layer").value=name;changeLayer()}
function detail(){
 const p=selected();if(!p)return;set("site-label","Station "+p[0]);set("site-zone",p[4]);set("site-coords",deg(p[1])+"N · "+deg(p[2])+"E");
 const curr=envArray("pai"),v=curr?.[S.sel],ok=v!=null&&Number.isFinite(Number(v));let vi=ok?Number(v):NaN;
 set("pai-score",ok?num(vi,3):"—");set("pai-class",ok?(cn(paiClassOf(vi))||tr("unavailable")):tr("unavailable"));$("pai-meter").style.width=ok?Math.max(0,Math.min(100,vi*100))+"%":"0%";
 let sourceTime=environment()?.source_valid_utc||S.details?.pai_valid_utc;
 set("pai-source",fmt(sourceTime));
 let state=stateAt(S.sel);set("trip-state",sl(state));$("trip-state").style.color=STATECOLOR[state]||"#745";
 const snapObj=snap();let reasons=snapObj?.rs?.[S.sel],rs=Array.isArray(reasons)?reasons.map(k=>S.fl?.reason_codes?.[k]||k).slice(0,4):[];
 set("trip-reason",!S.onTime?tr("stale"):rs.length?rs.join(" · "):S.fl?.bmd?.state==="UNKNOWN"?tr("bmd_missing"):tr("no_favourable"));
 set("f1",ok?cn(paiClassOf(vi))+" · "+(environment()?.status||"UNCALIBRATED"):"NO DATA");set("f2",snapObj?.s?.[S.sel]!=null?num(snapObj.s[S.sel]/100,2)+" / 1 · "+(S.fl?.bmd?.state||"UNKNOWN"):"UNKNOWN");set("f3",snapObj?.u?.[S.sel]!=null?num(snapObj.u[S.sel]/100,2)+" / 1 · CHECK RULES":"UNKNOWN");
 for(let k of ["ppi","pfzi","ohi","vi"]){let a=envArray(k);set("comp-"+k,a?.[S.sel]==null?"—":num(a[S.sel],3))}
 set("depth",p[3]==null?"—":Math.round(p[3])+" m");
 set("fisher-potential",ok?cn(paiClassOf(vi))+" · "+num(vi,3):tr("unavailable"));set("fisher-trip",sl(state));
 set("fisher-reg",S.fl?.closures_calendar_current===true?"CALENDAR CURRENT · CHECK RULES":tr("reg_check"));
 let cl=envArray("sss");set("wx-sss",cl?.[S.sel]!=null?num(cl[S.sel],1):"—");
 nearestLandings();
}

function renderTopSpots(){
 const a=envArray("pai");if(!a){$("topspots").textContent=tr("ocean_missing");return}
 const ranked=a.map((v,i)=>({v:Number(v),i,valid:v!=null&&Number.isFinite(Number(v))}))
   .filter(x=>x.valid).sort((x,y)=>y.v-x.v).slice(0,10);
 if(!ranked.length){$("topspots").textContent=tr("ocean_missing");return}
 $("topspots").innerHTML=ranked.map(({i,v},k)=>`<button data-st="${i}"><b>#${k+1} · Station ${S.stations[i][0]}</b>
 <em>${num(v,3)}</em><small>${cn(paiClassOf(v))||"—"} · ${escapeHTML(S.stations[i][4])}</small></button>`).join("");
 $("topspots").querySelectorAll("button").forEach(x=>x.onclick=()=>{selectStation(+x.dataset.st);$("map-section").scrollIntoView({behavior:"smooth"})});
}
function setupSpecies(list){
 const box=$("species-selector");if(!box)return;
 box.innerHTML='<option value="">'+(S.lang==="bn"?"প্রজাতি বেছে নিন":"Select a species")+'</option>'+list.map((s,i)=>`<option value="${i}">${escapeHTML(s.name)} · ${escapeHTML(s.scientific_name)}</option>`).join("");
 box.onchange=()=>{
   let i=+box.value;if(box.value===""){set("species-note",tr("species_disclaimer"));return}
   let s=list[i];if(!s)return;
   set("species-note",(s.name||"")+" ("+(s.scientific_name||"")+") — "+(s.evidence_tier||"ungraded")+
     ". Descriptive project evidence only; no validated operational predictive model. General environmental PAI is NOT species-specific.");
 };
}
function selectStation(i,pan=true){
 if(i<0||i>=S.stations.length)return;S.sel=i;
 S.grid.forEach((layer,j)=>{if(i===j)layer.setStyle({color:"#002b45",weight:1.65,fillOpacity:1});else layer.setStyle({color:colorAt(j),weight:0.1,fillColor:colorAt(j)})});
 if(S.m&&pan){let p=selected();S.m.panTo([p[1],p[2]],{animate:true,duration:.4})}
 S.wx=null;S.wxLoc=null;setWeatherEmpty();detail();
}
function tileLayer(){if(!S.m||!window.L)return;if(S.base)S.m.removeLayer(S.base);S.base=null;
 if(!S.low) S.base=L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",{minZoom:5,maxZoom:13,attribution:"© OpenStreetMap contributors",crossOrigin:true}).addTo(S.m)}
function renderPolygon(layer,style,tip){if(!window.L||!S.m)return null;
 return L.geoJSON(layer,{style,interactive:!!tip,onEachFeature:(f,l)=>{if(tip)l.bindPopup(tip(f))}}).addTo(S.m)}
async function initMap(){
 if(!window.L){$("map-fallback").textContent="Map library unavailable. Check internet connection or enable data connection.";return}
 $("map-fallback")?.remove();S.m=L.map("map",{zoomControl:true,preferCanvas:true,worldCopyJump:false,minZoom:5}).setView([20.15,90.55],6);
 tileLayer();
 const opts={pane:"overlayPane",renderer:L.canvas({padding:.4})};
 S.grid=S.stations.map((p,i)=>{
   const fill=colorAt(i),dLat=.0326,dLon=.035;
   let rect=L.rectangle([[p[1]-dLat,p[2]-dLon],[p[1]+dLat,p[2]+dLon]],{...opts,weight:0,fillColor:fill,fillOpacity:.82,color:fill});
   rect.on("click",()=>selectStation(i,false));rect.bindTooltip("Station "+p[0],{sticky:true,direction:"top"});rect.addTo(S.m);return rect
 });
 let boundary=await getJSON("data/static/eez_shapefile_display_v4.geojson").catch(()=>getJSON(source("static/bd_eez_display.geojson")));
 S.bounds=L.geoJSON(boundary,{style:{color:"#025268",weight:2.4,fillOpacity:0,dashArray:"8 4"}}).addTo(S.m);
 try{S.m.fitBounds(S.bounds.getBounds(),{padding:[10,10]})}catch(e){}
 S.overlay.grounds=renderPolygon(await getJSON(source("static/bd_fishing_grounds.geojson")).catch(()=>({type:"FeatureCollection",features:[]})),{color:"#e3a11b",weight:2,fillOpacity:0,dashArray:"5 5"},f=>f.properties?.name||"Fishing ground");
 if(S.landing.length) {S.overlay.landings=L.layerGroup(S.landing.map(g=>{let q=g.geometry.coordinates;return L.circleMarker([q[1],q[0]],{radius:4,color:"#fff",weight:1,fillColor:"#005e7b",fillOpacity:1}).bindPopup("<b>"+(g.properties?.site_name||"Landing")+"</b><br>Project-supplied location") })).addTo(S.m)}
 $("toggle-grounds").onchange=e=>toggleGroup("grounds",e.target.checked);
 $("toggle-landings").onchange=e=>toggleGroup("landings",e.target.checked);
 $("toggle-mpa").onchange=async e=>{if(e.target.checked&&!S.overlay.mpa) S.overlay.mpa=renderPolygon(await getJSON(source("static/bd_mpa_candidates.geojson")),{color:"#dc536b",weight:2,fillColor:"#e14e75",fillOpacity:.06,dashArray:"6 3"},f=>(f.properties?.name||"Candidate MPA")+"<br>Boundary NOT legally verified"); else toggleGroup("mpa",e.target.checked)};
 $("toggle-ifa").onchange=async e=>{if(e.target.checked&&!S.overlay.ifa)S.overlay.ifa=renderPolygon(await getJSON(source("static/bd_ifa_display.geojson")),{color:"#762dab",weight:2,fillOpacity:0,dashArray:"4 5"},()=>"Project-supplied IFA outline · not a legal exclusion");else toggleGroup("ifa",e.target.checked)};
 selectStation(S.sel,false);
}
function toggleGroup(k,on){if(!S.m||!S.overlay[k])return;if(on){S.overlay[k].addTo(S.m)}else S.m.removeLayer(S.overlay[k])}
function nearestLandings(){
 if(!S.landing.length)return;
 let p=selected();let origin=S.gps||({lat:p[1],lon:p[2]});let rows=S.landing.map(f=>({f,km:haversine(origin.lat,origin.lon,f.geometry.coordinates[1],f.geometry.coordinates[0])})).sort((a,b)=>a.km-b.km).slice(0,5);
 $("landing-list").innerHTML=rows.map(({f,km})=>{const q=f.properties||{};return `<div class="landing"><div><b>${escapeHTML(q.site_name||"Landing")}</b><br><span>${escapeHTML(q.district||"")} · ${escapeHTML(q.seasonality||"")}</span></div><em>${num(km,1)} km</em></div>`}).join("");
 $("gps-message").textContent=(S.gps?tr("landing_from_gps"):tr("landing_from_cell"))+(S.gps?" · "+deg(S.gps.lat)+"N "+deg(S.gps.lon)+"E":"");
}
function escapeHTML(s){return String(s).replace(/[&<>"']/g,x=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[x]))}
function locate(){
 if(!navigator.geolocation){set("gps-message",tr("gps_denied"));return}
 set("gps-message",tr("gps_prompt"));
 navigator.geolocation.getCurrentPosition(p=>{
  S.gps={lat:p.coords.latitude,lon:p.coords.longitude};
  if(S.m&&window.L){if(S.gpsMarker)S.m.removeLayer(S.gpsMarker);S.gpsMarker=L.circleMarker([S.gps.lat,S.gps.lon],{radius:7,color:"#fff",weight:3,fillColor:"#078ea4",fillOpacity:1}).addTo(S.m).bindPopup("GPS position · approximate");}
  let i=0,dist=Infinity;S.stations.forEach((r,k)=>{let d=haversine(S.gps.lat,S.gps.lon,r[1],r[2]);if(d<dist){dist=d;i=k}});
  selectStation(i,false);if(S.m&&S.gps.lat>=17.5&&S.gps.lat<=24.5)S.m.setView([S.gps.lat,S.gps.lon],8);nearestLandings();
 },err=>{set("gps-message",tr("gps_denied")+" ("+err.code+")");nearestLandings()},{enableHighAccuracy:false,timeout:12000,maximumAge:60000});
}
function setWeatherEmpty(){for(let k of ["wave","swell","wind","gust","sst","period","current"])set("wx-"+k,"—");set("fisher-weather",tr("unavailable"));set("weather-source",tr("awaiting"));$("wx-hours").innerHTML="";}
function hourFromProvider(arr,target){if(!Array.isArray(arr?.time))return -1;let tt=new Date(target).getTime(),ii=-1,best=Infinity;arr.time.forEach((t,i)=>{let d=Math.abs(new Date(t+"Z").getTime()-tt);if(d<best){best=d;ii=i}});return best<=4*3600e3?ii:-1}
async function requestWeather(){
 let p=selected();if(!p)return;
 set("weather-source","Fetching…");
 const q={latitude:p[1],longitude:p[2],timezone:"GMT",forecast_days:5};
 const m=new URLSearchParams({...q,hourly:"wave_height,wave_period,swell_wave_height,swell_wave_period,sea_surface_temperature,ocean_current_velocity"});
 const w=new URLSearchParams({...q,hourly:"wind_speed_10m,wind_gusts_10m,wind_direction_10m,precipitation,visibility,weather_code",wind_speed_unit:"kn"});
 const res=await Promise.allSettled([getJSON("https://marine-api.open-meteo.com/v1/marine?"+m),getJSON("https://api.open-meteo.com/v1/forecast?"+w)]);
 const mh=res[0].status==="fulfilled"?res[0].value.hourly:null,wh=res[1].status==="fulfilled"?res[1].value.hourly:null;
 if(!mh&&!wh){set("weather-source",tr("weather_missing"));set("weather-detail","Open-Meteo services unavailable or blocked; no values invented.");return}
 S.wx={marine:mh,weather:wh};S.wxLoc=p[0];updateWeather();
}
function updateWeather(){
 if(!S.wx||S.wxLoc!==selected()?.[0])return;
 let target=S.h===0?S.fl?.classes?.COUNTRY?.now?.valid_utc:S.forecast[S.h]?.classes?.COUNTRY?.valid_utc;
 if(!target)target=new Date(Date.now()+S.h*3600000).toISOString();
 let mi=hourFromProvider(S.wx.marine,target),wi=hourFromProvider(S.wx.weather,target);
 function mv(k){return mi>=0?S.wx.marine[k]?.[mi]??null:null}
 function wv(k){return wi>=0?S.wx.weather[k]?.[wi]??null:null}
 let wave=mv("wave_height"),wind=wv("wind_speed_10m");
 set("wx-wave",num(wave,1));set("wx-swell",mv("swell_wave_height")==null?"—":num(mv("swell_wave_height"),1)+" / "+num(mv("swell_wave_period"),0));
 set("wx-wind",num(wind,1));set("wx-gust",num(wv("wind_gusts_10m"),1));set("wx-sst",num(mv("sea_surface_temperature"),1));set("wx-period",num(mv("wave_period"),1));set("wx-current",num(mv("ocean_current_velocity"),2));
 set("fisher-weather",wave!=null?num(wave,1)+"m "+(wind!=null?" · "+num(wind,0)+" kn":""):tr("unavailable"));
 set("weather-source",tr("weather_current"));
 set("weather-detail","Open-Meteo · "+(S.wx.marine&&mi>=0?"marine "+fmt(S.wx.marine.time[mi]):"marine unavailable")+" · "+(S.wx.weather&&wi>=0?"weather "+fmt(S.wx.weather.time[wi]):"weather unavailable")+" · Visibility "+(wv("visibility")==null?"—":num(wv("visibility")/1000,1)+" km")+" · Rain "+(wv("precipitation")==null?"—":num(wv("precipitation"),1)+" mm")+" · Wind direction "+(wv("wind_direction_10m")==null?"—":num(wv("wind_direction_10m"),0)+"°")+". Source model data may not match Copernicus PAI grids; this is not an official warning.");
 let h=S.wx.marine||{},offset=Math.max(0,hourFromProvider(h,new Date().toISOString())),vals=(h.wave_height||[]).slice(offset,offset+73);let good=vals.filter(v=>Number.isFinite(v)),mx=Math.max(1,...good);
 $("wx-hours").innerHTML=vals.filter((_,i)=>i%3===0).map(v=>`<div style="height:${v==null?3:Math.round(7+Math.max(0,v)/mx*35)}px" title="Wave: ${v==null?"unknown":v+"m"}"></div>`).join("");
}
function speak(){
 let p=selected(),v=envArray("pai")?.[S.sel],s=stateAt(S.sel);
 let phrase=S.lang==="bn"
 ?`জেলেবন্ধু গবেষণার তথ্য। স্টেশন ${p[0]}। পরিবেশগত সম্ভাবনা ${v==null?"পাওয়া যায়নি":num(v,2)}। যাত্রার অবস্থা ${s==="NO_ADVISORY"?"যাত্রার পরামর্শ নেই":s}। সরকারি সামুদ্রিক সতর্কতা এবং মাছ ধরার বিধি যাচাই করুন।`
 :`JeleBondhu research prototype. Station ${p[0]}. Environmental suitability ${v==null?"unavailable":num(v,2)}. Trip state ${s.replace(/_/g," ")}. Verify the official marine warnings and fisheries restrictions.`;
 if(!window.speechSynthesis)return;
 speechSynthesis.cancel();let u=new SpeechSynthesisUtterance(phrase);u.lang=S.lang==="bn"?"bn-BD":"en-GB";u.rate=.85;speechSynthesis.speak(u);
}
function exportCSV(){
 const arr=envArray("pai");if(!arr)return alert(tr("unavailable"));
 const lines=["station_id,latitude,longitude,environmental_pai,relative_class,ocean_valid_utc,calibration,advisory_state"];
 S.stations.forEach((p,i)=>{let v=arr[i],cl=v==null||!Number.isFinite(Number(v))?"UNAVAILABLE":NAMES[paiClassOf(+v)].replace(/ /g,"_");lines.push([p[0],p[1],p[2],v??"",cl,environment()?.source_valid_utc||S.details?.pai_valid_utc||"",S.fl?.calibration||"",stateAt(i)].join(","))});
 const blob=new Blob([lines.join("\n")],{type:"text/csv;charset=utf-8"}),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="JeleBondhu_research_PAI_"+S.h+"h.csv";a.click();URL.revokeObjectURL(url);
}
function translate(){
 document.documentElement.lang=S.lang;
 document.querySelectorAll("[data-t]").forEach(n=>{n.textContent=tr(n.dataset.t)});
 let l=$("layer"),v=$("vessel");const ll={en:["PAI · six suitability classes","PPI · productivity","PFZI · fronts","OHI · health","VI · vulnerability","SST · ocean forecast","SSS · ocean forecast","Trip advisory state"],bn:["PAI · ৬ শ্রেণি","PPI · উৎপাদনশীলতা","PFZI · ফ্রন্ট","OHI · সমুদ্রস্বাস্থ্য","VI · ঝুঁকি সূচক","SST · তাপমাত্রা","SSS · লবণাক্ততা","যাত্রার পরামর্শ"]};
 Array.from(l.options).forEach((o,i)=>o.textContent=ll[S.lang][i]);let vv=S.lang==="bn"?["দেশি নৌকা","ইঞ্জিনচালিত","ট্রলার"]:["Country boat","Mechanised","Trawler"];Array.from(v.options).forEach((o,i)=>o.textContent=vv[i]);
 $("btn-language").textContent=S.lang==="bn"?"English":"বাংলা";
 if(S.fl){updateView();if($("species-selector")){let x=$("species-selector");if(x.options.length>0)x.options[0].text=S.lang==="bn"?"প্রজাতি বেছে নিন":"Select a species"}}
}
function updateView(){
 if(!S.fl)return;
 const env=environment();set("valid0",fmt(S.fl?.classes?.COUNTRY?.now?.valid_utc));
 [24,48,72].forEach(h=>set("valid"+h,fmt(S.forecast[h]?.classes?.COUNTRY?.valid_utc)));
 document.querySelectorAll("[data-hour]").forEach(b=>b.classList.toggle("active",+b.dataset.hour===S.h));
 S.layer=$("layer").value;changeLayer();updateWeather();
 set("e-bmd",S.fl?.bmd?.state||"UNKNOWN");set("e-cal",S.fl?.calibration||"UNKNOWN");set("e-mode",S.manifest?.data_mode||"UNKNOWN");set("e-closure",String(S.fl?.closures_calendar_current??"UNKNOWN"));
 set("calibration",S.fl?.calibration||"UNKNOWN");
}
async function load(){
 $("pipeline-status").textContent="Loading…";
 try{
   S.manifest=await getJSON(BASE+"manifest.json?t="+Date.now());
   let settled=await Promise.allSettled([
    getJSON(source("static/stations_lite.json")),getJSON(source("static/landing_stations.geojson")),
    getJSON(source("fisher_lite/latest_advisory.json")),getJSON(source("scientific/latest_advisory.geojson")),
    getJSON(source("scientific/station_details.json")),
    ...[24,48,72].map(h=>getJSON(source("forecasts/forecast_"+h+"h.json"))),
    getJSON(source("static/species_registry_v4.json"))
   ]);
   function val(i){return settled[i]?.status==="fulfilled"?settled[i].value:null}
   const st=val(0);S.stations=st?.rows||[];
   S.landing=val(1)?.features||[];
   S.fl=val(2);S.geo=val(3);S.features=S.geo?.features||[];S.details=val(4);
   [24,48,72].forEach((h,i)=>S.forecast[h]=val(i+5));
   setupSpecies(val(8)?.species||[]);
   if(!S.fl||S.stations.length!==2125)throw Error("Missing advisory or invalid station lattice");
   S.sel=Number(localStorage.getItem("jb.v4.favorite")||1)-1;if(S.sel<0||S.sel>=S.stations.length)S.sel=0;
   let expiry=S.manifest.expires_utc?.advisory,now=Date.now(),exp=Date.parse(expiry||0);
   S.onTime=S.manifest.data_mode==="NRT"&&Number.isFinite(exp)&&exp>now&&S.fl.data_mode==="NRT";
   let recent=S.onTime?"NRT FRESH":"STALE / DEMO";
   set("pipeline-status",recent);$("pipeline-status").className="pill "+(S.onTime?"good":"bad");
   set("n-stations",S.stations.length.toLocaleString(S.lang==="bn"?"bn-BD":"en-US"));
   let ar=S.fl.environmental_now?.pai||S.features.map(f=>f.properties?.pai);
   set("n-valid",ar.filter(v=>v!=null&&Number.isFinite(Number(v))).length);
   set("issued-at",fmt(S.manifest.advisory_run_utc));
   set("expires-at","Expires "+fmt(expiry));
   $("alert-msg").textContent=(S.onTime?"":tr("stale")+". ")+(S.fl.bmd?.state==="UNKNOWN"?tr("bmd_missing")+" ":"")+tr("safety_detail");
   if(!S.m) await initMap();
   updateView();
   try{let perm=await navigator.permissions?.query({name:"geolocation"});if(perm?.state==="granted")locate()}catch(e){}
 }catch(err){$("pipeline-status").textContent="DATA UNAVAILABLE";$("pipeline-status").className="pill bad";$("alert-msg").textContent=tr("missing_source")+": "+err.message;}
}
function setup(){
 $("btn-language").onclick=()=>{S.lang=S.lang==="bn"?"en":"bn";localStorage.setItem("jb.v4.lang",S.lang);translate()};
 $("btn-gps").onclick=locate;$("btn-gps2").onclick=locate;
 $("btn-refresh").onclick=()=>location.reload();
 $("btn-local-weather").onclick=requestWeather;$("btn-speak").onclick=speak;$("btn-export").onclick=exportCSV;
 $("btn-search").onclick=()=>{let n=Number($("station-search").value);if(Number.isInteger(n)&&n>=1&&n<=S.stations.length)selectStation(n-1)};
 $("btn-favorite").onclick=()=>{let p=selected();if(!p)return;localStorage.setItem("jb.v4.favorite",p[0]);$("btn-favorite").textContent="★ Saved · station "+p[0]};
 $("layer").onchange=e=>{S.layer=e.target.value;changeLayer()};
 $("vessel").onchange=e=>{S.vessel=e.target.value;updateView()};
 $("toggle-lite").checked=!!S.low; $("toggle-lite").onchange=e=>{S.low=e.target.checked;localStorage.setItem("jb.v4.lite",S.low?"1":"0");tileLayer()};
 document.querySelectorAll("[data-hour]").forEach(b=>b.onclick=()=>{S.h=Number(b.dataset.hour);updateView()});
 document.querySelectorAll("[data-scroll]").forEach(b=>b.onclick=()=>{$(b.dataset.scroll).scrollIntoView({behavior:"smooth"})});
 translate();load();
 if("serviceWorker" in navigator&&location.protocol.startsWith("http")) {
   navigator.serviceWorker.register("service-worker.js",{updateViaCache:"none"}).catch(()=>{});
 }
} document.readyState==="loading"?document.addEventListener("DOMContentLoaded",setup):setup();
})();