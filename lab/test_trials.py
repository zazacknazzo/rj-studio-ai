import json

import pytest
import server
from pack import collect, main
from test_experiment import Double, setup
from trials import branch, flags, read_cases


def test_cases_and_adaptation():
    cases = read_cases()
    assert len(cases) == 100 and sum(len(c["turns"]) for c in cases) == 308
    t = next(t for c in cases for t in c["turns"] if "adapt" in t)
    assert branch(t, "sexta") == t["adapt"]["user"]
    assert branch(t, "sem detalhes") == t["user"]
    assert type(flags(cases[0], "sem detalhes")) is bool


def test_package_limits(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ROOT", tmp_path)
    setup(tmp_path)
    monkeypatch.setattr(server, "PRICE_CHECKED_AT", 0)
    monkeypatch.setattr(server, "PRICE_VALID_UNTIL", 10**15)
    mock = Double()
    cls = server.Meter
    monkeypatch.setattr(server, "Meter", lambda *a, **kw: cls(*a, **kw, client_factory=mock.client))
    main(False)
    with pytest.raises(SystemExit):
        main(True)
    with server.connect() as db:
        cases = read_cases()
        with pytest.raises(server.HTTPException):
            collect(db, cases[0], "V5", "fake")
        assert not mock.calls
        (tmp_path / "ceiling").write_text("9999999")
        assert collect(db, cases[1], "V5", "fake")
        with pytest.raises(RuntimeError):
            collect(db, cases[1], "V5", "fake")
        monkeypatch.setattr(server, "PACKAGE_CAP", 1)
        with pytest.raises(server.HTTPException):
            collect(db, cases[2], "V5", "fake")
        assert len(mock.calls) == 1
        row = db.execute("select trace from turns where calls=1").fetchone()
        assert "review" in json.loads(row[0])
