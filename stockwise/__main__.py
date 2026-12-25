import argparse
from datetime import date

from .bi import export
from .pipeline import compare, run
from .review import release
from .source import RAW, fetch, verify


def main():
    cli = argparse.ArgumentParser(description="StockWise • train split only")
    cli.add_argument(
        "command", choices=["fetch", "verify", "run", "all", "compare", "bi", "review-v2"]
    )
    cli.add_argument("--as-of", type=date.fromisoformat, metavar="YYYY-MM-DD")
    args = cli.parse_args()
    cmd = args.command
    if cmd == "review-v2":
        if args.as_of is None:
            cli.error("review-v2 requires --as-of YYYY-MM-DD")
        try:
            release(args.as_of)
        except ValueError as exc:
            cli.error(str(exc))
    elif args.as_of is not None:
        cli.error("--as-of only applies to review-v2")
    if cmd in ("all", "fetch"):
        fetch()
    if cmd in ("fetch", "verify"):
        verify(RAW)
        print("Verified pinned train input.")
    if cmd in ("all", "run"):
        run()
    if cmd == "bi":
        export()
    if cmd == "compare":
        compare()


if __name__ == "__main__":
    main()
