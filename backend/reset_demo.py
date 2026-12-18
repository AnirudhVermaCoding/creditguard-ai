"""Discard seeded demonstration cases. Private case rows are preserved."""
import json
from .storage import database, purge_checkpoints


def main():
    with database() as db:
        ids=[(case_id,) for case_id,state in db.execute("SELECT id,state FROM cases")
             if json.loads(state).get("demo") is True]
        db.executemany("DELETE FROM cases WHERE id=?",ids)
        purge_checkpoints(db)
    print(f"Reset {len(ids)} demonstration case(s). Explore demo case creates fresh evidence.")


if __name__=="__main__":
    main()

