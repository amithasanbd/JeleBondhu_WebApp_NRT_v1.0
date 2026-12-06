"""V4 research map export tests: six classes never weaken the trip safety engine."""
import numpy as np
from backend.decision_engine import environmental_snapshot

def _fixture():
    n=2125
    pai=np.linspace(0.05, 0.95, n)[None, :]
    f1={"pai":pai,"ppi":pai*0.6,"pfzi":pai*0.4,"ohi":pai*0.7,"vi":pai*0.5}
    m1={"status":"OK","times_utc":["2026-12-06T00:00:00Z"],"calibration":"UNCALIBRATED"}
    return f1,m1

def test_six_relative_classes_all_present():
    f1,m1=_fixture()
    r=environmental_snapshot(0,["2026-12-06T00:00:00Z"],m1,f1)
    assert r["status"]=="EXPERIMENTAL_UNCALIBRATED"
    assert len(r["pai"])==2125
    assert len(r["class_edges"])==5
    assert sorted(set(r["six_class"]))==[0,1,2,3,4,5]
    assert r["source_valid_utc"]=="2026-12-06T00:00:00Z"

def test_missing_ocean_time_cannot_be_replaced():
    f1,m1=_fixture()
    r=environmental_snapshot(0,["2026-12-08T00:00:00Z"],m1,f1)
    assert r["status"]=="UNAVAILABLE"
    assert "pai" not in r

def test_missing_pai_has_missing_class():
    f1,m1=_fixture()
    f1["pai"][0,0]=np.nan
    r=environmental_snapshot(0,["2026-12-06T00:00:00Z"],m1,f1)
    assert r["pai"][0] is None
    assert r["six_class"][0]==-1
