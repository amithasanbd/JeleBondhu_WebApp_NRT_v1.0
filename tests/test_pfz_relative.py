"""Research PFZ classifications must not invent a favourable cell count."""
import numpy as np
from backend.export_pfz import relative_quintile, N_STATIONS

def test_quintile_preserves_missing_values():
    a=np.linspace(.2,.8,N_STATIONS)
    a[0]=np.nan
    cuts,classes=relative_quintile(a)
    assert len(cuts)==4 and classes.shape==(N_STATIONS,)
    assert classes[0]==-1 and classes[-1]==4

def test_quintile_does_not_force_very_high_on_constant_scores():
    a=np.full(N_STATIONS,.3)
    cuts,classes=relative_quintile(a)
    assert len(cuts)==4
    assert not (classes==4).any()

def test_invalid_coverage_refuses_ranking():
    a=np.full(N_STATIONS,np.nan)
    a[:8]=np.arange(8)
    cuts,classes=relative_quintile(a)
    assert not any(x is not None for x in cuts)
    assert not (classes>=0).any()

def test_exporter_creates_four_independent_forecast_products(tmp_path, monkeypatch):
    import datetime as dt
    from backend import export_pfz as ep
    from backend.harmonize import jdump, jload
    cache=tmp_path/"cache"
    staging=cache/"staging"
    cache.mkdir()
    t0=dt.datetime(2026,12,6,0,tzinfo=dt.timezone.utc)
    times=[(t0+dt.timedelta(days=i)).strftime("%Y-%m-%dT%H:%M:%SZ") for i in range(5)]
    matrix=np.tile(np.linspace(.1,.9,N_STATIONS),(5,1))
    arrays={k:matrix*(i+1)/6 for i,k in enumerate(ep.COMPONENTS)}
    np.savez_compressed(cache/"filter1.npz",**arrays)
    jdump(cache/"filter1_meta.json",{"status":"OK","mode":"NRT","times_utc":times,
           "calibration":"UNCALIBRATED","temporal_compatibility":"NOT_ESTABLISHED"})
    monkeypatch.setattr(ep,"CACHE",cache)
    monkeypatch.setattr(ep,"STAGING",staging)
    monkeypatch.setattr(ep,"utcnow",lambda:t0)
    assert ep.main()==0
    for lead,suffix in ep.LEADS.items():
        j=jload(staging/f"pfz/forecast_{suffix}.json")
        assert j["requested_horizon_hours"]==lead
        assert j["ocean_valid_utc"]==times[lead//24]
        assert j["station_count"]==2125
        assert j["scientific_status"]=="EXPERIMENTAL_UNCALIBRATED"
        assert j["safety_decision_not_inferred"]
        assert len(j["components"]["pai"])==N_STATIONS
