"""
Making a school. Only Masark does this, after it knows the school is real, because its administrators see the results of
many students. Run inside the api container:

  docker compose exec api python -m app.school_cli create "Name of the school"     -> the first administrator's code (7 days)
  docker compose exec api python -m app.school_cli code SCHOOL_ID                  -> another administrator's code
  docker compose exec api python -m app.school_cli list
"""
import sys

from app.core.firebase import init_firebase
from app.services import schools
from app.services.docstore import store


def main(argv: list[str]) -> int:
    what, rest = (argv[0] if argv else ""), argv[1:]
    init_firebase()
    if what == "create" and rest:
        school, code = schools.create(" ".join(rest))
        print(f"School: {school['name']}  ({school['id']})\nCode of the first administrator: {code}\n"
              "They sign in on the dashboard with their own account, choose 'I have a school code', and type it. It works once, for 7 days.")
    elif what == "code" and rest:
        if not store.get(f"schools/{rest[0]}"):
            print("No such school.")
            return 1
        print("Administrator's code:", schools.new_code(rest[0], "admin", [], by="masark")["code"])
    elif what == "list":
        for s in store.list("schools"):
            print(f"{s['id']}  {s['name']}  staff: {len(schools.staff(s['id']))}  classes: {len(schools.classes(s['id']))}")
    else:
        print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
