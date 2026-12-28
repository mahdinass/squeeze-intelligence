import json

from scripts import build_site

PRICE, COUNT = 1234.5, 987654


def test_the_public_version_leaves_out_prices_and_share_counts(tmp_path, monkeypatch):
    source, site = tmp_path / "dashboard", tmp_path / "site"
    source.mkdir()
    site.mkdir()
    (site / "old.js").write_text("left from an earlier build")
    move = {"symbol": "ABC", "class": "squeeze", "move": 30.0, "positions": -20.0}
    move |= {"price": [PRICE], "counted": [0], "open": [COUNT], "added_later": PRICE}
    company = {"n": "Abc", "p": f"{PRICE}", "c": "120", "d": "61", "h": "-20", "v": "44"}
    stocks = {key: [] for key in build_site.TOP} | {
        "market": {"price": [PRICE], "regime": [0]},
        "moves": [move],
        "companies": {"ABC": company},
        "added_later": COUNT,
    }
    event = ["ABC", 0, "s", 1, 1, 2, 2.5, 30.0, f"{PRICE},{PRICE}"]
    quiet = {"days": [], "names": {}, "indexes": {}, "events": [event]}
    (source / "index.html").write_text("page")
    (source / "data.js").write_text("crypto")
    (source / "stocks.js").write_text(f"window.STOCKS={json.dumps(stocks)};\n")
    (source / "quiet.js").write_text(f"window.QUIET={json.dumps(quiet)};\n")
    monkeypatch.setattr(build_site, "SOURCE", source)
    monkeypatch.setattr(build_site, "SITE", site)
    build_site.main()

    assert {p.name for p in site.iterdir()} == {"index.html", "data.js", "stocks.js", "quiet.js"}
    for name in ("stocks.js", "quiet.js"):
        text = (site / name).read_text()
        assert str(PRICE) not in text and str(COUNT) not in text
    assert '"move":30.0' in (site / "stocks.js").read_text()
    assert '["ABC",0,"s",1,1,2,2.5,30.0,""]' in (site / "quiet.js").read_text()
