"""Write site/, the public version of the dashboard.

Crypto is shown in full, because Binance allows non-commercial sharing with credit. Yahoo's terms
don't allow republishing its prices, so for US stocks only our own results are copied: classes, chances
and changes in percent. Prices and share counts stay out (docs/data-sources.md).
"""

import json
import shutil
from pathlib import Path

SOURCE, SITE = Path("dashboard"), Path("site")
# Lists of what may be published, so that anything added to the private files later stays private.
TOP = ("weeks", "typical", "days", "reliability", "trading", "indexes")
MOVE = ("symbol", "kind", "class", "t", "first", "at", "peak", "known", "move", "positions",
        "after", "traded", "quiet", "fund", "size")  # fmt: skip
COMPANY = ("n", "c", "d", "h")  # name, chance, days to buy back, change in shares short
QUIET_EVENT = 8  # the fields before the price list: see `packed` in squeeze/volatility.py


def read(name: str, variable: str) -> dict:
    text = (SOURCE / name).read_text()
    return json.loads(text.removeprefix(f"window.{variable}=").rstrip().removesuffix(";"))


def write(name: str, variable: str, payload: dict) -> None:
    text = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    (SITE / name).write_text(f"window.{variable}={text};\n")


def public_stocks(private: dict) -> dict:
    moves = [{k: m[k] for k in MOVE if k in m} for m in private["moves"]]
    companies = {
        symbol: {k: c[k] for k in COMPANY} | {"p": "", "v": ""}
        for symbol, c in private["companies"].items()
    }
    return {k: private[k] for k in TOP} | {
        "noPrices": True,
        "market": {"regime": private["market"]["regime"]},
        "moves": [m | {"price": [], "counted": [], "open": []} for m in moves],
        "companies": companies,
    }


def public_quiet(private: dict) -> dict:
    events = [[*e[:QUIET_EVENT], ""] for e in private["events"]]
    return {k: private[k] for k in ("days", "names", "indexes")} | {"events": events}


def main() -> None:
    shutil.rmtree(SITE, ignore_errors=True)
    SITE.mkdir()
    for name in ("index.html", "data.js"):
        shutil.copy(SOURCE / name, SITE)
    write("stocks.js", "STOCKS", public_stocks(read("stocks.js", "STOCKS")))
    write("quiet.js", "QUIET", public_quiet(read("quiet.js", "QUIET")))
    for path in sorted(SITE.iterdir()):
        print(f"{path}: {path.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
