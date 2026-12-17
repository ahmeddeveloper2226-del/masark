"""
The connection with Sahahly, from this PC. Needs only Python (nothing to install).

  python scripts/sahahly.py key            make the shared secret and switch the connection on (then restart the api)
  python scripts/sahahly.py off            switch it off (then restart the api)
  python scripts/sahahly.py demo CODE      play Sahahly: use a STUDENT's code from the app and send one corrected paper
  python scripts/sahahly.py class CODE "Name one" "Name two"     play Sahahly: use a TEACHER's code and send a class list
  python scripts/sahahly.py undo           take the demo paper back

  python scripts/sahahly.py services materials assistants    what teachers can order (either, both, or nothing = none)
  python scripts/sahahly.py orders                           play Sahahly: see the open orders
  python scripts/sahahly.py deliver ORDER [file.pdf]         play Sahahly: deliver a small homework (and a file)
  python scripts/sahahly.py team ORDER                       play Sahahly: start a team of assistants

`sign` and `call` below are also the example for Sahahly's developers (docs/SAHAHLY_INTEGRATION.md).
The secret opens the door for sending results: give it to Sahahly privately, never in a chat group or by e-mail.
"""
import hashlib
import hmac
import json
import pathlib
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone

sys.stdout.reconfigure(encoding="utf-8")
ENV = pathlib.Path(__file__).resolve().parents[1] / "backend" / ".env"
URL = "http://localhost:8001"
NAME = "PARTNER_SAHAHLY_SECRET"
SERVICES = "PARTNER_SAHAHLY_SERVICES"
STATE = pathlib.Path.home() / ".masark-sahahly-demo.json"
RESTART = "Now restart Masark:\n  docker compose -f E:\\masark\\docker-compose.yml restart api"


def read_env() -> dict[str, str]:
    return dict(line.split("=", 1) for line in ENV.read_text(encoding="utf-8").splitlines() if "=" in line and not line.lstrip().startswith("#"))


def write_env(changes: dict[str, str]) -> None:
    """Only these lines change; everything else in the file stays as it is."""
    lines = [x for x in ENV.read_text(encoding="utf-8").splitlines() if x.split("=", 1)[0].strip() not in changes]
    ENV.write_text("\n".join(lines + [f"{k}={v}" for k, v in changes.items() if v]) + "\n", encoding="utf-8")


def sign(secret: str, stamp: str, method: str, path: str, body: bytes) -> str:
    message = b"\n".join([stamp.encode(), method.encode(), path.encode(), body])
    return "v1=" + hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def call(method: str, path: str, data: dict | bytes | None = None):
    secret = read_env().get(NAME, "").strip()
    if not secret:
        sys.exit("The connection is off. Run: python scripts/sahahly.py key")
    path, body, stamp = "/partner/v1" + path, data if isinstance(data, bytes) else json.dumps(data).encode() if data is not None else b"", str(int(time.time()))
    request = urllib.request.Request(URL + path, data=body or None, method=method, headers={
        "Content-Type": "application/json", "X-Partner": "sahahly", "X-Timestamp": stamp, "X-Signature": sign(secret, stamp, method, path, body)})
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        sys.exit(f"Masark answered {error.code}: {error.read().decode()}")
    except urllib.error.URLError as error:
        sys.exit(f"Masark is not reachable on {URL}: {error.reason}")


def demo_paper(link: str) -> dict:
    return {
        "link": link, "kind": "mock", "title": "Mock 3 (demo)", "subject": "0625", "date": date.today().isoformat(), "reviewed_by": "team",
        "updated_at": datetime.now(timezone.utc).isoformat(), "total": 11,
        "questions": [
            {"id": "1a", "number": "1(a)", "question": "State Ohm's law.", "answer": "Voltage is proportional to current at constant temperature.",
             "marks": 2, "max_marks": 2, "topics": ["0625:4.2"]},
            {"id": "1b", "number": "1(b)", "question": "A 12 V battery drives 0.5 A through a resistor. Calculate its resistance.", "answer": "R = 12 x 0.5 = 6",
             "marks": 1, "max_marks": 3, "topics": ["0625:4.2"], "mistake": "concept", "feedback": "The formula was turned round, and the unit is missing."},
            {"id": "2", "number": "2", "question": "A 4 kg trolley is pulled with 20 N. Friction is 4 N. Calculate the acceleration.", "answer": "a = 20/4 = 5 m/s^2",
             "marks": 2, "max_marks": 4, "topics": ["Forces and Newton's laws"], "mistake": "incomplete", "feedback": "Friction was left out of the net force."},
            {"id": "3", "number": "3", "question": "Describe the motion shown by a horizontal line on a velocity-time graph.", "answer": "constant velocity",
             "marks": 2, "max_marks": 2, "topics": ["0625:1.2"]},
            {"id": "4", "number": "4", "question": "Write the angles in the table in ascending order.", "answer": "", "marks": 4, "max_marks": 4, "topics": ["Data presentation"]},
        ],
    }


def main() -> None:
    what, rest = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if what == "key":
        old = read_env().get(NAME, "").strip()
        new = secrets.token_urlsafe(48)
        write_env({NAME: new, f"{NAME}_OLD": old})
        print("The secret (give it to Sahahly privately):\n\n  " + new + "\n")
        print(("The previous one keeps working until you run this again.\n" if old else "") + RESTART)
    elif what == "off":
        write_env({NAME: "", f"{NAME}_OLD": ""})
        print("Switched off. Connections are kept, but nothing can arrive.\n" + RESTART)
    elif what == "services" and set(rest) <= {"materials", "assistants"}:
        write_env({SERVICES: ",".join(rest)})
        print(("Teachers can order: " + " and ".join(rest) if rest else "Teachers can order nothing.") + "\n" + RESTART)
        if rest and not read_env().get(NAME, "").strip():
            print("\nThe connection itself is still off. It also needs: python scripts/sahahly.py key")
    elif what == "orders":
        print(json.dumps(call("GET", "/orders"), indent=2, ensure_ascii=False))
    elif what == "deliver" and rest:
        if len(rest) > 1:
            file = pathlib.Path(rest[1])
            call("POST", f"/orders/{rest[0]}/files?name={urllib.parse.quote(file.name)}", file.read_bytes())
        print(json.dumps(call("PUT", f"/orders/{rest[0]}/delivery", {"title": "Ohm's law, classified (demo)", "questions": [
            {"type": "choice", "question": "The unit of resistance is", "choices": ["ohm", "volt", "ampere"], "answer": "ohm", "topic": "0625:4.2", "difficulty": "easy"},
            {"type": "long", "question": "A 12 V battery drives 0.5 A through a resistor. Calculate its resistance.", "answer": "R = V / I = 12 / 0.5 = 24 ohm",
             "points": "1 formula, 1 value, 1 unit", "marks": 3, "topic": "0625:4.2"}]}), indent=2, ensure_ascii=False))
    elif what == "team" and rest:
        print(call("PUT", f"/orders/{rest[0]}/team", {"assistants": [{"name": "Nour (demo)", "role": "Physics"}], "contact": "https://wa.me/201000000000",
                                                      "office_hours": [{"day": 5, "from": "18:00", "to": "20:00"}, {"day": 0, "from": "19:00", "to": "21:00"}]}))
    elif what == "demo" and rest:
        link = call("POST", "/links", {"code": rest[0], "student_ref": "demo-student"})["link"]
        result = "demo-" + secrets.token_hex(4)
        STATE.write_text(json.dumps({"result": result}))
        print("Connected. Masark's answer to the paper:\n" + json.dumps(call("PUT", f"/results/{result}", demo_paper(link)), indent=2, ensure_ascii=False))
    elif what == "class" and len(rest) > 1:
        kid = call("POST", "/classes", {"code": rest[0]})["class"]
        roster = call("PUT", f"/classes/{kid}/roster", {"students": [{"student_ref": f"demo-{n}", "name": x} for n, x in enumerate(rest[1:], 1)]})
        print(json.dumps(roster, indent=2, ensure_ascii=False) + "\nThe teacher now says who is who on the dashboard, and each student agrees in the app.")
    elif what == "undo" and STATE.exists():
        print(call("DELETE", f"/results/{json.loads(STATE.read_text())['result']}"))
        STATE.unlink()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
