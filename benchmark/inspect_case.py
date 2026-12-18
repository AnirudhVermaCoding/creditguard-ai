"""Display the exact source fixtures and independently declared label for one case."""
import argparse
import json
from pathlib import Path
from .scenarios import suites
from .sources import commitment, report_text, source_bytes


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("id")
    parser.add_argument("--write",type=Path)
    args=parser.parse_args()
    case=next((c for group in suites().values() for c in group if c["id"]==args.id),None)
    if not case:
        parser.error("Unknown fixture ID.")
    print(json.dumps({k:case[k] for k in ("id","family","source","layout","note","rule","gold")},indent=2))
    if args.write:
        args.write.mkdir(parents=True,exist_ok=True)
    for role in ("origin","letter","prior","report"):
        if role!="letter" and not case["context"][role]:
            continue
        data,name=source_bytes(case,role)
        print("\n"+name)
        if role=="report" and case["family"]=="corrupt_input":
            print("[Intentionally unreadable test fixture]")
        else:
            print(commitment(case)[0] if role=="letter" else report_text(case,role))
        if args.write:
            (args.write/name).write_bytes(data)


if __name__=="__main__":
    main()
