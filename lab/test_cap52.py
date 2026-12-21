from contextlib import closing

import pytest
import server
from test_experiment import call, lab  # noqa: F401


def test_cumulative_across_databases(lab, tmp_path, monkeypatch):  # noqa: F811
    with closing(server.connect()) as shared:
        shared.execute(
            "insert into turns(id,version,cost) values('first','lab36',?)",
            (server.MISSION_CAP - 1000,),
        )
    (tmp_path / "ceiling").write_text("9000000")
    for name in ("batch", "app"):
        root = tmp_path / name
        root.mkdir()
        (root / "shared").symlink_to(tmp_path)
        monkeypatch.setattr(server, "ROOT", root)
        s = call("new")
        assert s["available"] == 1000
        with pytest.raises(server.HTTPException):
            call("send", cid=s["cid"], body="Olá")
        assert not lab.calls
