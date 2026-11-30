"""Trusted clearinghouse CLI, outside buyer MCP sessions. JSON inputs via stdin."""
import argparse
import json
import re
import sys

from market import Market


def ecl_packet(market, lot, inventory):
    """Bind the awarded acquisition to the supplier's own ECL objects."""
    with market.transaction() as db:
        row = market.lot(db, lot)
        if row["state"] != "awarded":
            raise ValueError("An active award is required")
        if inventory["method"] != row["method"] or inventory["instrument"] != row["instrument"]:
            raise ValueError("Supplier method or instrument differs from the offer")
        ids = [inventory["samples"][name] for name in (row["selected_sample"], row["blank"])]
        instrument = inventory["spectrophotometer_id"]
        if not all(isinstance(s, str) and re.fullmatch(r"id:[a-zA-Z0-9]+", s)
                   for s in [instrument, *ids]) or ids[0] == ids[1]:
            raise ValueError("Expected distinct sample and blank IDs and a provider instrument ID")
        args = (f'Object[Sample, "{ids[0]}"], Wavelength -> {row["wavelength_nm"]} Nanometer, '
                f'BlankAbsorbance -> True, Blanks -> Object[Sample, "{ids[1]}"], '
                f'Instrument -> Object[Instrument, Spectrophotometer, "{instrument}"], '
                'NumberOfReplicates -> 3')
        return {"lot": lot, "sample": row["selected_sample"], "method": row["method"],
                "validation": f"ValidExperimentAbsorbanceIntensityQ[{args}]",
                "held_protocol": f"HoldComplete[ExperimentAbsorbanceIntensity[{args}]]",
                "source": "https://www.emeraldcloudlab.com/helpfiles/experimentabsorbanceintensity"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("offer")
    grant = commands.add_parser("grant")
    grant.add_argument("buyer")
    grant.add_argument("cents", type=int)
    for command in ("clear", "expire", "ecl-packet", "report"):
        commands.add_parser(command).add_argument("lot")
    args = parser.parse_args()
    market = Market(args.db)
    if args.command == "offer":
        result = market.offer(**json.load(sys.stdin))
    elif args.command == "grant":
        result = market.grant(args.buyer, args.cents)
    elif args.command == "expire":
        result = market.expire(args.lot)
    elif args.command == "clear":
        result = market.clear(args.lot)
    elif args.command == "ecl-packet":
        result = ecl_packet(market, args.lot, json.load(sys.stdin))
    else:
        result = market.report(args.lot, **json.load(sys.stdin))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
