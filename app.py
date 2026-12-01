
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime
from pathlib import Path
import pandas as pd
from tide_engine import tide_at
import math

ROOT=Path(__file__).resolve().parent
DATA=ROOT/"data"
if not (DATA/"national_master.csv").exists(): DATA=ROOT
EVENTS=pd.read_csv(DATA/"national_master.csv", dtype={"source_time":str})
REG=pd.read_csv(DATA/"station_registry.csv")

EVENTS["source_time"]=EVENTS["source_time"].astype(str).str.replace(r"\.0$","",regex=True).str.zfill(4)
EVENTS["source_dt"]=pd.to_datetime(EVENTS["source_date"]+" "+EVENTS["source_time"].str[:2]+":"+EVENTS["source_time"].str[2:])
# Source corrections: PUB3015 2026, original table times.
for sid,day,hhmm,kind,kn,direction,page in [
    ("CUR007","2026-01-31","1429","SLACK",0,None,47),
    ("CUR007","2026-01-31","1606","MAX_EBB",4.1,32,47),
    ("CUR007","2026-01-31","1810","SLACK",0,None,47),
    ("CUR007","2026-01-31","2241","MAX_FLOOD",2.8,192,47),
    ("CUR007","2026-03-31","1440","SLACK",0,None,48),
    ("CUR007","2026-03-31","1613","MAX_EBB",4.1,32,48),
    ("CUR007","2026-03-31","1902","SLACK",0,None,48),
    ("CUR007","2026-03-31","2303","MAX_FLOOD",2.6,192,48),
    ("CUR007","2026-08-31","2123","SLACK",0,None,50),
    ("CUR007","2026-08-31","2206","MAX_FLOOD",1.0,192,50),
    ("CUR007","2026-08-31","2303","MAX_FLOOD",0.4,192,50),
    ("CUR007","2026-10-31","1926","SLACK",0,None,51),
    ("CUR007","2026-10-31","2141","MAX_EBB",3.1,32,51),
    ("CUR010","2026-01-31","2107","SLACK",0,None,67),
    ("CUR010","2026-03-31","2154","SLACK",0,None,68),
    ("CUR021","2026-01-31","2304","SLACK",0,None,142),
    ("CUR021","2026-03-31","2310","SLACK",0,None,143),
    ("CUR009","2026-08-31","2101","SLACK",0,None,63),
]:
    stamp=pd.Timestamp(day+" "+hhmm[:2]+":"+hhmm[2:])
    existing=EVENTS[(EVENTS.station_id==sid) & (EVENTS.source_dt==stamp)]
    if existing.empty:
        row=dict(station_id=sid,source_date=day,source_time=hhmm,source_dt=stamp,event_type=kind,intensity_kn=kn,direction_true=direction,source_page=page)
        EVENTS=pd.concat([EVENTS,pd.DataFrame([row])],ignore_index=True)
    elif len(existing)!=1 or existing.iloc[0].event_type!=kind or existing.iloc[0].intensity_kn!=kn:
        raise ValueError("Conflicting source correction: "+str(stamp))
ADD1=set(REG.loc[REG["timezone_rule_2026"]=="PUB3015_PAGES_35_153_ADD_1H_2026","station_id"])
EVENTS["local_dt"]=EVENTS["source_dt"]+pd.to_timedelta(EVENTS["station_id"].isin(ADD1).astype(int),unit="h")
EVENTS=EVENTS.sort_values(["station_id","local_dt"]).reset_index(drop=True)

app=FastAPI(title="ESTOA API",version="0.2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])
MAX_TYPES={"MAX_FLOOD","MAX_EBB"}

def station_row(station_id):
    x=REG[REG.station_id==station_id]
    if x.empty: raise HTTPException(404,"Unknown station_id")
    return x.iloc[0]

def station_local_datetime(station_id, dt):
    """Naive inputs are station-local; aware inputs represent an absolute instant."""
    from zoneinfo import ZoneInfo
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(ZoneInfo(str(station_row(station_id).timezone_id))).replace(tzinfo=None)

def phase_of(event_type):
    return {"MAX_FLOOD":"FLOOD","MAX_EBB":"EBB","SLACK":"SLACK","WEAK_VARIABLE":"VARIABLE"}.get(event_type,"UNKNOWN")

def instant(station_id, dt):
    station_row(station_id)
    g=EVENTS[EVENTS.station_id==station_id].sort_values("local_dt").reset_index(drop=True)
    t=pd.Timestamp(station_local_datetime(station_id,dt))
    exact=g[g.local_dt==t]
    if len(exact):
        e=exact.iloc[0]
        if e.event_type in MAX_TYPES and (pd.isna(e.intensity_kn) or not math.isfinite(float(e.intensity_kn)) or float(e.intensity_kn)<0):
            return {"status":"INVALID_SOURCE_VALUE","intensity_kn":None,"phase":"UNKNOWN","direction_true":None,"trend":"UNKNOWN","event_type":e.event_type,"reason":"INVALID_MAXIMUM_INTENSITY"}
        return {"status":"PUBLISHED_EVENT","intensity_kn":float(e.intensity_kn) if pd.notna(e.intensity_kn) else None,
                "phase":phase_of(e.event_type),"direction_true":float(e.direction_true) if pd.notna(e.direction_true) else None,
                "trend":"EVENT","event_type":e.event_type}
    prev=g[g.local_dt<t]
    nxt=g[g.local_dt>t]
    if prev.empty or nxt.empty: return {"status":"OUT_OF_DATASET","intensity_kn":None,"phase":"UNKNOWN","direction_true":None,"trend":"UNKNOWN"}
    a,b=prev.iloc[-1],nxt.iloc[0]
    if "WEAK_VARIABLE" in (a.event_type,b.event_type):
        # A weak/variable event is not a measured zero-current instant.
        return {"status":"WEAK_VARIABLE","intensity_kn":None,"phase":"VARIABLE",
                "direction_true":None,"trend":"UNKNOWN",
                "reason":"PUB3015_WEAK_VARIABLE_NO_INSTANTANEOUS_SPEED",
                "message":"Corriente debil o variable segun SHOA; no hay velocidad instantanea fiable para este intervalo."}
    standard=(a.event_type=="SLACK" and b.event_type in MAX_TYPES) or (a.event_type in MAX_TYPES and b.event_type=="SLACK")
    if not standard:
        return {"status":"NONSTANDARD_NO_VALUE","intensity_kn":None,"phase":"UNKNOWN",
                "direction_true":None,"trend":"UNKNOWN",
                "reason":"NONSTANDARD_EVENT_SEQUENCE",
                "message":"Secuencia no estandar: consulte los eventos SHOA publicados."}
    ref=b if a.event_type=="SLACK" else a
    if pd.isna(ref.intensity_kn) or not math.isfinite(float(ref.intensity_kn)) or float(ref.intensity_kn)<0:
        return {"status":"INVALID_SOURCE_VALUE","intensity_kn":None,"phase":"UNKNOWN","direction_true":None,"trend":"UNKNOWN","reason":"INVALID_MAXIMUM_INTENSITY","message":"Velocidad maxima publicada ausente o invalida; no se interpola."}
    dur=(b.local_dt-a.local_dt).total_seconds()
    if dur > 12*3600:
        return {"status":"SOURCE_GAP_REVIEW_REQUIRED","intensity_kn":None,"phase":"UNKNOWN","direction_true":None,"trend":"UNKNOWN","reason":"UNVERIFIED_LONG_EVENT_INTERVAL","message":"Intervalo superior a 12 horas pendiente de cotejo con SHOA; no se interpola."}
    f=(t-a.local_dt).total_seconds()/dur
    if a.event_type=="SLACK":
        val=float(b.intensity_kn)*math.sin(math.pi*f/2); ref=b
        trend="INCREASING"
    else:
        val=float(a.intensity_kn)*math.cos(math.pi*f/2); ref=a
        trend="DECREASING"
    return {"status":"CALCULATED_CONTINUOUS","intensity_kn":round(val,3),
            "phase":phase_of(ref.event_type),"direction_true":float(ref.direction_true) if pd.notna(ref.direction_true) else None,
            "trend":trend,"segment":{"from":a.event_type,"to":b.event_type}}

@app.get("/tide-curve")
def tide_curve(station_id: str, start: datetime, hours: int = 12):
    """Half-hourly height samples from the existing PUB3009 tide engine."""
    station_row(station_id)
    if hours<1 or hours>24:
        raise HTTPException(422,"hours must be between 1 and 24")
    t=pd.Timestamp(station_local_datetime(station_id,start))
    samples=[]
    for n in range(hours*2+1):
        dt=t+pd.Timedelta(minutes=30*n)
        result=tide_at(station_id,dt)
        h=result.get("height_m")
        samples.append({"time_local":dt.isoformat(),"height_m":h,
                        "method":result.get("method")})
    return {"station_id":station_id,"start":t.isoformat(),"hours":hours,"samples":samples}

@app.get("/current-curve")
def current_curve(station_id: str, start: datetime, hours: int = 24, interval_minutes: int = 30):
    """Chart-ready current samples. Gaps remain null; no values are invented."""
    station_row(station_id)
    if not 1 <= hours <= 168:
        raise HTTPException(422, "hours must be between 1 and 168")
    if interval_minutes not in (5, 10, 15, 30, 60):
        raise HTTPException(422, "interval_minutes must be 5, 10, 15, 30 or 60")
    s = pd.Timestamp(station_local_datetime(station_id,start))
    count = hours * 60 // interval_minutes
    samples = []
    for i in range(count + 1):
        dt = s + pd.Timedelta(minutes=i * interval_minutes)
        current = instant(station_id, dt.to_pydatetime())
        samples.append({
            "time_local": dt.isoformat(),
            "intensity_kn": current.get("intensity_kn"),
            "phase": current.get("phase"),
            "trend": current.get("trend"),
            "direction_true": current.get("direction_true"),
            "method": current.get("status"),
        })
    return {
        "station_id": station_id, "start": s.isoformat(), "hours": hours,
        "interval_minutes": interval_minutes, "samples": samples,
        "operational_notice": "Planning estimate; verify official SHOA tables and observed conditions.",
        "null_policy": "Missing or nonstandard intervals are null, not interpolated.",
    }


@app.get("/sun-events")
def sun_events(station_id: str, local_date: str):
    """Solar sunrise and sunset at the station, in its civil timezone."""
    from datetime import date
    from zoneinfo import ZoneInfo
    from astral import Observer
    from astral.sun import sun
    r=station_row(station_id)
    try:
        day=date.fromisoformat(local_date)
    except ValueError:
        raise HTTPException(422,"Invalid local_date")
    if pd.isna(r.latitude) or pd.isna(r.longitude):
        return {"station_id":station_id,"date":local_date,"sunrise":None,"sunset":None,"status":"NO_COORDINATES"}
    tz=ZoneInfo(str(r.timezone_id))
    try:
        result=sun(Observer(latitude=float(r.latitude),longitude=float(r.longitude)),date=day,tzinfo=tz)
        return {"station_id":station_id,"date":local_date,"sunrise":result["sunrise"].isoformat(),"sunset":result["sunset"].isoformat(),"status":"CALCULATED_ASTRONOMICAL"}
    except ValueError:
        return {"station_id":station_id,"date":local_date,"sunrise":None,"sunset":None,"status":"NO_SUNRISE_OR_SUNSET"}

@app.get("/stations")
def stations():
    cols=["station_id","station_name","app_mode","tide_automatic_capability","weak_current_table","timezone_rule_2026","timezone_id","latitude","longitude","flow_direction_true","ebb_direction_true"]
    df=REG[cols].copy().astype(object)
    df=df.where(pd.notna(df),None)
    return df.to_dict("records")

@app.get("/current/diagnostic")
def current_diagnostic(station_id: str, local_datetime: datetime):
    """Explain unavailable instantaneous currents with surrounding source events."""
    station_row(station_id)
    t = pd.Timestamp(station_local_datetime(station_id,local_datetime))
    g = EVENTS[EVENTS.station_id == station_id].sort_values("local_dt")
    before = g[g.local_dt <= t].tail(1)
    after = g[g.local_dt > t].head(1)
    def serialize(frame):
        if frame.empty: return None
        e = frame.iloc[0]
        return {"local_datetime":e.local_dt.isoformat(),
                "event_type":e.event_type,
                "intensity_kn":None if pd.isna(e.intensity_kn) else float(e.intensity_kn),
                "direction_true":None if pd.isna(e.direction_true) else float(e.direction_true)}
    return {"station_id":station_id, "local_datetime":t.isoformat(),
            "current":instant(station_id,local_datetime),
            "previous_event":serialize(before), "next_event":serialize(after),
            "source":"PUB3015_2026",
            "notice":"Los intervalos no estandar no se interpolan automaticamente."}

@app.get("/conditions/at")
def conditions_at(station_id:str, local_datetime:datetime):
    r=station_row(station_id)
    local_datetime=station_local_datetime(station_id,local_datetime)
    return {"station":{"station_id":station_id,"name":r.station_name},
            "query":{"local_datetime":local_datetime.isoformat()},
            "current":instant(station_id,local_datetime),
            "tide":dict({"capability":r.tide_automatic_capability}, **tide_at(station_id,local_datetime)),
            "astronomy":{"role":"CONTEXT_ONLY"}}

@app.get("/conditions/map")
def conditions_map(at_utc: datetime | None = None):
    """Current condition for every mapped station at one UTC instant.
    Converts that instant to each station civil timezone before evaluating the 2026 engine.
    """
    from zoneinfo import ZoneInfo
    utc = at_utc or datetime.utcnow()
    if utc.tzinfo is None:
        utc = utc.replace(tzinfo=ZoneInfo("UTC"))
    else:
        utc = utc.astimezone(ZoneInfo("UTC"))
    out=[]
    for _,r in REG.iterrows():
        try:
            local=utc.astimezone(ZoneInfo(str(r.timezone_id))).replace(tzinfo=None)
            current=instant(r.station_id,local)
            out.append({"station_id":r.station_id,"local_datetime":local.isoformat(),"current":current})
        except Exception:
            out.append({"station_id":r.station_id,"local_datetime":None,"current":None})
    return {"at_utc":utc.isoformat(),"stations":out}

@app.get("/conditions/now")
def conditions_now(station_id:str):
    # Server clock is intentionally explicit; mobile client should normally call /conditions/at
    # with the station-local time it wants displayed.
    from datetime import timezone
    return conditions_at(station_id,datetime.now(timezone.utc))

@app.get("/forecast")
def forecast(station_id:str, start:datetime, hours:int=24):
    if not 1 <= hours <= 168:
        raise HTTPException(422,"hours must be between 1 and 168")
    station_row(station_id)
    s=pd.Timestamp(station_local_datetime(station_id,start)); e=s+pd.Timedelta(hours=hours)
    g=EVENTS[(EVENTS.station_id==station_id)&(EVENTS.local_dt>=s)&(EVENTS.local_dt<=e)].copy()
    out=[]
    for _,x in g.iterrows():
        out.append({"local_datetime":x.local_dt.isoformat(),"event_type":x.event_type,
                    "intensity_kn":float(x.intensity_kn) if pd.notna(x.intensity_kn) else None,
                    "direction_true":float(x.direction_true) if pd.notna(x.direction_true) else None})
    return {"station_id":station_id,"start":s.isoformat(),"hours":hours,"events":out}


@app.get("/weak-windows")
def weak_windows_endpoint(station_id:str, start:datetime, hours:int=24, threshold_kn:float=1.0):
    from integrated_services import weak_windows
    import math
    station_row(station_id)
    if not math.isfinite(threshold_kn) or not 0 <= threshold_kn <= 10:
        raise HTTPException(status_code=422,detail="threshold_kn must be between 0 and 10 knots")
    if not 1 <= hours <= 168:
        raise HTTPException(status_code=422,detail="hours must be between 1 and 168")
    return {"station_id":station_id,"threshold_kn":threshold_kn,"windows":weak_windows(station_id,station_local_datetime(station_id,start),hours,threshold_kn)}

@app.get("/capabilities")
def capabilities(station_id:str):
    from integrated_services import tide_capability, astronomy_policy
    station_row(station_id)
    return {"station_id":station_id,"tide":tide_capability(station_id),"astronomy":astronomy_policy(station_id)}

@app.get("/qa/tide")
def tide_qa():
    import json
    return json.load(open(ROOT/"QA_NATIONAL_TIDE_v14.json", encoding="utf-8"))

@app.get("/tide-events")
def tide_events(station_id: str, start_local: str, hours: int = 24):
    import pandas as pd
    from tide_engine import TIDES
    station_row(station_id)
    if not 1 <= hours <= 168:
        raise HTTPException(422,"hours must be between 1 and 168")
    try:
        start=pd.Timestamp(station_local_datetime(station_id,datetime.fromisoformat(start_local)))
    except (ValueError, OverflowError):
        raise HTTPException(422,"Invalid start_local datetime")
    end=start+pd.Timedelta(hours=hours)
    g=TIDES[(TIDES.station_id==station_id)&(TIDES.local_dt>=start)&(TIDES.local_dt<=end)].sort_values("local_dt")
    events=[]
    for _,x in g.iterrows():
        h=None if pd.isna(x.height_m) else round(float(x.height_m),3)
        events.append({"time_local":x.local_dt.isoformat(),"type":x.type,"height_m":h})
    return {"station_id":station_id,"start_local":start.isoformat(),"hours":hours,"events":events}

@app.get("/qa/kirke-reference")
def kirke_reference_qa():
    """Regression check against the validated Kirke reference case."""
    dt=datetime(2026,10,4,18,30)
    got=instant("CUR011",dt)
    tide=tide_at("CUR011",dt)
    expected={"intensity_kn":4.899,"phase":"EBB","direction_true":290.0,"trend":"DECREASING","tide_height_m":0.248}
    checks={
        "intensity": got.get("intensity_kn") is not None and abs(got["intensity_kn"]-expected["intensity_kn"])<=0.002,
        "phase": got.get("phase")==expected["phase"],
        "direction": got.get("direction_true")==expected["direction_true"],
        "trend": got.get("trend")==expected["trend"],
        "tide_height": tide.get("height_m") is not None and abs(float(tide["height_m"])-expected["tide_height_m"])<=0.005,
    }
    return {"case":"CUR011_KIRKE_2026-10-04T18:30_LOCAL","pass":all(checks.values()),"checks":checks,"expected":expected,"actual":{"current":got,"tide":tide}}

@app.get("/qa/current-engine")
def current_engine_qa():
    """Structural regression QA over every published 2026 current event."""
    checks=[]
    for _,e in EVENTS.iterrows():
        got=instant(e.station_id,e.local_dt.to_pydatetime())
        ok_type=got.get("event_type")==e.event_type
        exp=None if pd.isna(e.intensity_kn) else float(e.intensity_kn)
        act=got.get("intensity_kn")
        ok_intensity=(exp is None and act is None) or (exp is not None and act is not None and abs(act-exp)<0.001)
        checks.append(ok_type and ok_intensity)
    return {"scope":"ALL_2026_PUBLISHED_CURRENT_EVENTS","stations":int(EVENTS.station_id.nunique()),"events":len(checks),"passed":sum(checks),"failed":len(checks)-sum(checks),"pass":all(checks)}

@app.get("/qa/interpolation")
def interpolation_qa():
    """Validate continuous sine/cosine interpolation at midpoints of standard segments."""
    tested=passed=0; failures=[]
    for sid,g in EVENTS.groupby("station_id"):
        g=g.sort_values("local_dt").reset_index(drop=True)
        for i in range(len(g)-1):
            a,b=g.iloc[i],g.iloc[i+1]
            standard=(a.event_type=="SLACK" and b.event_type in MAX_TYPES) or (a.event_type in MAX_TYPES and b.event_type=="SLACK")
            if not standard: continue
            if (b.local_dt-a.local_dt).total_seconds()>12*3600: continue
            mid=a.local_dt+(b.local_dt-a.local_dt)/2
            got=instant(sid,mid.to_pydatetime()); im=float(b.intensity_kn if a.event_type=="SLACK" else a.intensity_kn)
            expected=round(im*math.sqrt(0.5),3); tested+=1
            ok=got.get("intensity_kn") is not None and abs(got["intensity_kn"]-expected)<=0.001
            if ok: passed+=1
            elif len(failures)<10: failures.append({"station_id":sid,"midpoint":mid.isoformat(),"expected_kn":expected,"actual_kn":got.get("intensity_kn")})
    return {"scope":"MIDPOINTS_STANDARD_CURRENT_SEGMENTS","tested":tested,"passed":passed,"failed":tested-passed,"pass":tested==passed,"failures":failures}

@app.get("/qa/all")
def all_qa():
    """Single regression-suite endpoint for operational verification."""
    k=kirke_reference_qa(); cur=current_engine_qa(); interp=interpolation_qa(); tide=tide_qa(); tz=timezone_qa()
    # Fail closed: tide QA is valid only when the artifact explicitly reports PASS.
    tide_pass=False
    tide_status="MISSING_EXPLICIT_PASS"
    if isinstance(tide,dict):
        if "pass" in tide:
            tide_pass=tide["pass"] is True
            tide_status="PASS" if tide_pass else "FAIL"
        elif "PASS" in tide:
            tide_pass=tide["PASS"] is True
            tide_status="PASS" if tide_pass else "FAIL"
        elif "result" in tide:
            tide_pass=tide["result"] == "PASS"
            tide_status="PASS" if tide_pass else "FAIL"
    return {"pass":bool(k["pass"] and cur["pass"] and interp["pass"] and tide_pass and tz["pass"]),
            "kirke":k,"current_events":cur,"interpolation":interp,
            "tide":{"pass":tide_pass,"status":tide_status,"report":tide},"timezones":tz}

@app.get("/qa/shoa-weak-window-examples")
def qa_shoa_weak_window_examples():
    """Independently published PUB3015 2026 pp.166-168 examples, 1-5.
    Verifies both half-window lookups and local clock arithmetic.
    """
    from integrated_services import _nearest_minutes
    cases=[
        ("G","i","2026-02-02T16:13:00",2.3,1.5,58,67,"2026-02-02T15:15:00","2026-02-02T17:20:00"),
        ("D","i","2026-09-03T19:19:00",3.9,1.2,27,75,"2026-09-03T18:52:00","2026-09-03T20:34:00"),
        ("G","ii","2026-01-13T14:42:00",2.5,2.6,150,150,"2026-01-13T12:12:00","2026-01-13T17:12:00"),
        ("C","ii","2026-03-08T07:30:00",3.0,2.1,132,140,"2026-03-08T05:18:00","2026-03-08T09:50:00"),
        ("G","iii","2026-06-03T08:09:00",2.5,2.4,109,110,"2026-06-03T06:20:00","2026-06-03T09:59:00"),
    ]
    checks=[]
    for table,case,center,prev,nxt,expected_before,expected_after,expected_start,expected_end in cases:
        before=_nearest_minutes(table,prev,1.0,case)
        after=_nearest_minutes(table,nxt,1.0,case)
        center_dt=pd.Timestamp(center)
        start=(center_dt-pd.Timedelta(minutes=before)).isoformat() if before is not None else None
        end=(center_dt+pd.Timedelta(minutes=after)).isoformat() if after is not None else None
        passed=before==expected_before and after==expected_after and start==expected_start and end==expected_end
        checks.append({"table":table,"case":case,"center":center,
                       "before_minutes":before,"after_minutes":after,
                       "expected_before_minutes":expected_before,"expected_after_minutes":expected_after,
                       "start":start,"end":end,"pass":bool(passed)})
    return {"source":"PUB3015_2026_P166_168_EXAMPLES_1_5",
            "pass":all(x["pass"] for x in checks),"examples":checks,
            "scope":"EMPIRICAL_TABLE_LOOKUP_AND_WINDOW_ARITHMETIC_NOT_ALL_STATION_EVENT_SELECTION"}

@app.get("/qa/kirke-table-d-integrity")
def qa_kirke_table_d_integrity():
    """Structural checks of all digitized Table D cells; not source-by-source verification."""
    from integrated_services import WEAK
    d=WEAK[WEAK.table=="D"].copy()
    expected_thresholds={0.1,0.3,0.5,0.8,1.0}
    keys=["max_intensity_kn","threshold_kn","case"]
    duplicates=int(d.duplicated(subset=keys).sum())
    bad_thresholds=int((~d.threshold_kn.isin(expected_thresholds)).sum())
    bad_minutes=int((d.minutes.isna()|(d.minutes<=0)).sum())
    bad_cases=int((d.case!="i").sum())
    bad_maxima=int((d.max_intensity_kn<0.4).sum()+(d.max_intensity_kn>7.5).sum())
    violations=[]
    for maximum,group in d.groupby("max_intensity_kn"):
        group=group.sort_values("threshold_kn")
        vals=group.minutes.tolist()
        if any(vals[i]>vals[i+1] for i in range(len(vals)-1)):
            violations.append(float(maximum))
    return {"source":"DIGITIZED_PUB3015_2026_TABLE_D",
            "station_id":"CUR011","cells":int(len(d)),
            "expected_cells":169,"duplicate_keys":duplicates,
            "invalid_thresholds":bad_thresholds,"invalid_minutes":bad_minutes,
            "invalid_cases":bad_cases,"out_of_range_maxima":bad_maxima,
            "nonmonotonic_rows":violations,
            "pass":len(d)==169 and duplicates==0 and bad_thresholds==0
                   and bad_minutes==0 and bad_cases==0 and bad_maxima==0
                   and not violations,
            "independent_shoa_cell_by_cell_verified":False}

@app.get("/qa/kirke-table-d")
def qa_kirke_table_d():
    """Spot-check independently transcribed PUB3015 2026 p.162 Table D.
    Source cells are published minutes, not model-derived estimates.
    """
    from integrated_services import WEAK
    reference=[
        (0.4,0.1,10),(0.4,0.3,36),
        (0.5,0.1,10),(0.5,0.3,35),(0.5,0.5,81),
        (0.8,0.1,7),(0.8,0.3,23),(0.8,0.5,41),(0.8,0.8,96),
        (1.0,0.1,6),(1.0,0.3,19),(1.0,0.5,34),(1.0,0.8,64),(1.0,1.0,107),
        (2.0,0.1,4),(2.0,0.3,12),(2.0,0.5,21),(2.0,0.8,35),(2.0,1.0,45),
        (3.0,0.1,3),(3.0,0.3,9),(3.0,0.5,15),(3.0,0.8,25),(3.0,1.0,32),
        (5.0,0.1,2),(5.0,0.3,7),(5.0,0.5,12),(5.0,0.8,19),(5.0,1.0,24),
        (7.5,0.1,1),(7.5,0.3,5),(7.5,0.5,9),(7.5,0.8,15),(7.5,1.0,18),
    ]
    checks=[]
    for maximum,threshold,expected in reference:
        rows=WEAK[(WEAK.table=="D")&(WEAK.case=="i")&
                  ((WEAK.max_intensity_kn-maximum).abs()<1e-6)&
                  ((WEAK.threshold_kn-threshold).abs()<1e-6)]
        actual=int(rows.iloc[0].minutes) if len(rows)==1 else None
        checks.append({"maximum_kn":maximum,"threshold_kn":threshold,
                       "expected_minutes":expected,"actual_minutes":actual,
                       "pass":actual==expected})
    return {"source":"PUB3015_2026_P162_TABLE_D","station_id":"CUR011",
            "reference_cells":len(checks),"pass":all(x["pass"] for x in checks),
            "independent_source_spot_check":True,"checks":checks}

@app.get("/qa/kirke-thresholds")
def qa_kirke_thresholds():
    """Check modeled weak-current windows against independent instant() samples.
    This is internal model consistency, NOT independent SHOA validation.
    """
    from integrated_services import weak_windows
    sid="CUR011"
    start=datetime(2026,10,7,0,0)
    hours=24
    thresholds=[0.0,0.1,0.5,1.0,2.0,2.5,3.0,5.0,10.0]
    cases=[]
    for limit in thresholds:
        windows=weak_windows(sid,start,hours,limit)
        intervals=[]
        valid=True
        for w in windows:
            lo=pd.Timestamp(w["start"]); hi=pd.Timestamp(w["end"])
            if hi<=lo or lo<pd.Timestamp(start) or hi>pd.Timestamp(start)+pd.Timedelta(hours=hours):
                valid=False
            intervals.append((lo,hi))
        ordered=all(intervals[i][0]<=intervals[i+1][0] for i in range(len(intervals)-1))
        # Table-derived windows may overlap; the API returns them as separate source cases.
        # Model windows must be disjoint after merging.
        model_disjoint=all(intervals[i][1]<=intervals[i+1][0] for i in range(len(intervals)-1))
        # Empirical table windows are checked for shape, not against interpolated speeds.
        empirical=any("table" in w for w in windows)
        mismatches=[]
        if not empirical and limit>0:
            for step in range(hours*12+1):
                dt=pd.Timestamp(start)+pd.Timedelta(minutes=5*step)
                actual=instant(sid,dt.to_pydatetime())
                speed=actual.get("intensity_kn")
                if speed is None or actual.get("status") not in ("PUBLISHED_EVENT","CALCULATED_CONTINUOUS"):
                    continue
                inside=any(lo<=dt<=hi for lo,hi in intervals)
                expected=abs(speed)<=limit
                if inside!=expected and abs(abs(speed)-limit)>0.02:
                    if len(mismatches)<5:
                        mismatches.append({"time":dt.isoformat(),"kn":speed,"in_window":inside})
        case_pass=valid and ordered and (empirical or model_disjoint) and not mismatches
        cases.append({"threshold_kn":limit,"window_count":len(windows),"empirical":empirical,
                      "pass":bool(case_pass),"mismatches":mismatches,
                      "zero_kn_note":"Zero-current instants have no duration; empty windows are expected." if limit==0 else None})
    return {"scope":"KIRKE_2026_10_07_MODEL_INTERNAL_CONSISTENCY",
            "independent_shoa_validation":False,"pass":all(x["pass"] for x in cases),"cases":cases}

@app.get("/qa/kirke-october-source")
def qa_kirke_october_source():
    """Independent transcription of selected PUB3015 p.78 October 7 events.
    Source clock UTC-4; CUR011 publication rule adds 60 min for local civil time.
    """
    checks=[]
    reference=[
        ("2026-10-07T00:13:00","MAX_FLOOD",3.0),
        ("2026-10-07T02:13:00","SLACK",None),
        ("2026-10-07T04:40:00","MAX_EBB",3.7),
        ("2026-10-07T07:45:00","SLACK",None),
        ("2026-10-07T11:27:00","MAX_FLOOD",5.9),
        ("2026-10-07T14:36:00","SLACK",None),
        ("2026-10-07T18:44:00","MAX_EBB",5.6),
        ("2026-10-07T21:40:00","SLACK",None),
    ]
    for source_time,event_type,speed in reference:
        source=pd.Timestamp(source_time)
        local=source+pd.Timedelta(hours=1)
        rows=EVENTS[(EVENTS.station_id=="CUR011")&(EVENTS.local_dt==local)&(EVENTS.event_type==event_type)]
        actual=None
        if len(rows)==1:
            value=rows.iloc[0].intensity_kn
            actual=None if pd.isna(value) else float(value)
        ok=len(rows)==1 and (speed is None or (actual is not None and abs(actual-speed)<0.051))
        checks.append({"source_time_utc_minus_4":source.isoformat(),"local_time":local.isoformat(),
                       "event_type":event_type,"expected_kn":speed,"actual_kn":actual,"pass":bool(ok)})
    return {"source":"PUB3015_2026_P78_KIRKE_07_OCT","source_time_rule":"UTC-4 + 1 hour",
            "pass":all(x["pass"] for x in checks),"checks":checks}

@app.get("/qa/moment-kirke-2026-10-07")
def qa_moment_kirke_20261007():
    """Regression case for the web Momento flow: Kirke, 7 Oct 2026 18:30 local."""
    dt=datetime(2026,10,7,18,30)
    current=instant("CUR011",dt)
    tide=tide_at("CUR011",dt)
    return {"station_id":"CUR011","station":"Angostura Kirke","local_datetime":"2026-10-07T18:30:00","current":current,"tide":tide}

@app.get("/qa/timezones")
def timezone_qa():
    """Verify civil timezone identifiers and representative 2026 offsets used by ESTOA."""
    from zoneinfo import ZoneInfo
    cases=[]
    expected={"CUR001":"America/Santiago","CUR005":"America/Coyhaique","CUR008":"America/Coyhaique","CUR009":"America/Punta_Arenas","CUR011":"America/Punta_Arenas"}
    for sid,tzid in expected.items():
        row=REG[REG.station_id==sid].iloc[0]
        item={"station_id":sid,"timezone_id":row.timezone_id,"expected_timezone":tzid,"timezone_ok":row.timezone_id==tzid,"dates":[]}
        for dt in [datetime(2026,1,15,12),datetime(2026,7,15,12),datetime(2026,10,15,12)]:
            try:
                off=dt.replace(tzinfo=ZoneInfo(str(row.timezone_id))).utcoffset().total_seconds()/3600
            except Exception:
                off=None
            exp=-3 if tzid in ("America/Coyhaique","America/Punta_Arenas") else (-4 if dt.month==7 else -3)
            item["dates"].append({"local":dt.isoformat(),"utc_offset_hours":off,"expected":exp,"pass":off==exp})
        item["pass"]=item["timezone_ok"] and all(x["pass"] for x in item["dates"])
        cases.append(item)
    return {"scope":"ESTOA_2026_CIVIL_TIMEZONE_BOUNDARIES","pass":all(x["pass"] for x in cases),"cases":cases}

@app.get("/health")
def health():
    return {"status":"ok","service":"ESTOA","edition":2026}

@app.get("/version")
def version():
    return {
        "app":"ESTOA",
        "api_version":"19",
        "edition":2026,
        "current_source":"PUB3015-2026",
        "tide_source":"PUB3009-2026"
    }

# Payment notifications are authenticated but do not activate access until verified.
from mercadopago_webhook import router as mercadopago_router
app.include_router(mercadopago_router)
