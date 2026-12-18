import pytest
from app.catalog import ROOT
from scripts.import_log import import_log
# The little training fixture is not hydraulic test rig data.
TAGS = ROOT/"data/workshop-tags.json"
SOURCE = ROOT/"data/fixture.csv"

# Check the same workshop input through both available storage paths.
@pytest.mark.parametrize("mode", ["sync","async"])
def test_fixture(tmp_path, mode):
    report = import_log(TAGS, SOURCE, tmp_path/"job", mode, batch=2)
    assert report["supplied_values_match"] and report["duplicates"] == 1
    assert report["received"] == 6 and report["final"] == 5
    assert report["disposition"] == "Review"
    assert sum(r["count"] for r in report["gaps"]) == 115
    with pytest.raises(FileExistsError):
        import_log(TAGS, SOURCE, tmp_path/"job")

# A few intentional bad values to make the validator earn its salary.
@pytest.mark.parametrize("old,new", [("30.6","nan"),("°C","bar"),("TT-101","TT-999"),
                                    ("2000","1500"),("30.5","31.0")])
def test_bad_log(tmp_path, old, new):
    source = tmp_path/"bad.csv"
    source.write_text(SOURCE.read_text(encoding="utf-8").replace(old,new,1), encoding="utf-8")
    with pytest.raises(ValueError):
        import_log(TAGS, source, tmp_path/"job")
    assert not (tmp_path/"job").exists()

# A full declared cycle should be Matched, not merely 'all supplied rows read'.
def test_complete_log(tmp_path):
    source = tmp_path/"full.csv"
    rows = ["cycle,tag,sample,offset_ms,unit,value"]
    for i in range(60):
        rows.extend([f"1,TT-101,{i},{i*1000},°C,30", f"1,RH-101,{i},{i*1000},%RH,40"])
    source.write_text("\n".join(rows), encoding="utf-8")
    report = import_log(TAGS, source, tmp_path/"job")
    assert report["final"] == 120 and report["disposition"] == "Matched"
