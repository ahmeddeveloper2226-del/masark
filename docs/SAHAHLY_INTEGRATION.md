# Masark × Sahahly: sending corrected papers to Masark

Version 1, December 2026. This is a **proposal from Masark's side**. It is built and tested at Masark; anything here can change after we talk.

## In short

1. A student agrees inside the Masark app. You receive a **link**: a random string that stands for that student.
2. When a paper is corrected **and reviewed by a person**, your server sends it to Masark with that link.
3. Masark puts every question on the right topic. The student sees the paper, gets explanations of the mistakes and trains on them. Later tests show whether the weakness is gone.

Masark and Sahahly stay two separate products with separate accounts and data.

## What each side promises

| | |
|---|---|
| **Consent** | Nothing can be sent before the student said yes in Masark. They can stop at any time, and can delete what arrived. |
| **What Masark sends you** | Links, the state of each student you listed, and an answer to each request. Never a name, e-mail, phone number, mark or activity of a student. |
| **What you send** | Corrected papers, and (only when a teacher connects a class) the names in that class. |
| **Names** | Only the class's teacher sees them, to say who is who. A name is erased when its student is connected, and after 30 days if it never was. |
| **Reviewed marks only** | `reviewed_by` must be `teacher` or `team`. Papers marked by AI alone must not be sent. |
| **Source** | Every result is shown as coming from Sahahly, everywhere. |

## Connecting

### One student
1. In Masark: **Exams and homework → Connect Sahahly → Make a code**. The code has 10 characters, works once and lasts 48 hours.
2. The student gives it to you, or to their teacher.
3. `POST /partner/v1/links` turns it into a link. Keep the link with your student.

### A whole class
1. The teacher opens the class on the Masark dashboard (**Schedule & settings**) and makes a code.
2. `POST /partner/v1/classes` turns it into a class number.
3. `PUT /partner/v1/classes/{class}/roster` sends your list: your own reference and the name of each student.
4. The teacher confirms who is who, then every student is asked in the app.
5. `GET /partner/v1/classes/{class}/roster` shows how far each one is. Students with `"state": "active"` have a `link`. Once every few hours is enough.

`student_ref` is **your own internal id**. E-mail addresses and phone numbers are refused.

## Signing requests

Base address: `https://masark.weghtk.dpdns.org` (it may change before launch). Only HTTPS. Masark gives you one secret, privately.

| Header | Value |
|---|---|
| `X-Partner` | `sahahly` |
| `X-Timestamp` | Unix time in seconds, at most 5 minutes off |
| `X-Signature` | `v1=` + hex HMAC-SHA256 of the message below, with the secret as the key |
| `Content-Type` | `application/json` |

The message is four parts joined by a line feed (`\n`): the timestamp, the method in capitals, the path with its query string, and the exact bytes of the body (empty for GET and DELETE).

```python
import hashlib, hmac, json, time

def headers(secret: str, method: str, path: str, body: bytes) -> dict:
    stamp = str(int(time.time()))
    message = b"\n".join([stamp.encode(), method.encode(), path.encode(), body])
    return {"X-Partner": "sahahly", "X-Timestamp": stamp, "Content-Type": "application/json",
            "X-Signature": "v1=" + hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()}
```

**Check your code with this:** secret `0123456789abcdef0123456789abcdef`, timestamp `1765972800`, method `GET`, path `/partner/v1/ping`, empty body gives

```
v1=e6d1cf5a6d9325e9bba2949222888fa24e1bb583223a560ba4f976213e78f7cf
```

(That timestamp is too old for a real request; it only checks the calculation.)

When the secret is changed, the old one keeps working until Masark removes it, so there is no interruption.

## Sending a paper

`PUT /partner/v1/results/{id}`. The `id` is yours: letters, digits, `.`, `_` or `-`, at most 120, unique for one student's paper. **Sending the same id again replaces the paper**, so a repeated request never counts twice.

```json
{
  "link": "lnk_…",
  "kind": "mock",
  "title": "Mock 3",
  "subject": "0625",
  "date": "2026-12-14",
  "reviewed_by": "team",
  "updated_at": "2026-12-15T18:20:00Z",
  "total": 3,
  "questions": [
    {
      "id": "1b",
      "number": "1(b)",
      "question": "A 12 V battery drives 0.5 A through a resistor. Calculate its resistance.",
      "answer": "R = 12 x 0.5 = 6",
      "marks": 1,
      "max_marks": 3,
      "feedback": "The formula was turned round, and the unit is missing.",
      "topics": ["0625:4.2"],
      "mistake": "concept"
    },
    { "id": "2", "marks": 2, "max_marks": 2, "topics": ["Data presentation"] }
  ]
}
```

| Field | Needed | Notes |
|---|---|---|
| `link` | yes | from connecting |
| `kind` | yes | `exam`, `mock`, `quiz`, `homework` or `assignment` |
| `title` | yes | what the student sees |
| `subject` | yes | Masark's name, the usual name (`Maths`) or an exam code (`0625`, `4PH1`) |
| `date` | yes | the day the paper was done, at most two years ago |
| `reviewed_by` | yes | `teacher` or `team` |
| `updated_at` | yes | when the marks last changed. An older version than the one Masark has is ignored |
| `total` | no | only compared with the questions, whose sum counts |
| `questions` | yes | 1 to 60 |
| `questions[].id` | yes | stays the same for this question when the paper is sent again |
| `questions[].marks`, `max_marks` | yes | |
| `questions[].question`, `answer` | no | **very useful**: without the question's text Masark cannot explain the mistake well |
| `questions[].feedback` | no | shown to the student as the marker's note |
| `questions[].topics` | no | see below |
| `questions[].mistake` | no | `concept`, `calculation`, `incomplete`, `unit`, `reading`, `blank` or `other` |

The answer:

```json
{ "result": "mock-3-88213", "state": "recorded", "replaces_photo": false, "unknown_topics": ["Data presentation"], "warnings": [] }
```

- `state`: `recorded`, `updated`, or `ignored_older`.
- `replaces_photo`: the student had already photographed this paper. It now counts once, with your marks.
- `?dry_run=true` checks everything and saves nothing (`"state": "valid"`).

`DELETE /partner/v1/results/{id}` takes a paper back completely.

## Topics

Best first:
1. **An exam syllabus reference**: `"0625:4.2"` (syllabus, colon, section).
2. **Masark's own topic id** from `GET /partner/v1/subjects`.
3. **Your own topic or category name**, such as `"Data presentation"`. Names Masark does not know come back in `unknown_topics`. They are matched once, then every paper that used them is corrected by itself. Nothing has to be sent again.

A question with no usable topic still counts in the paper; it only cannot be trained by topic.

## All requests

| Request | Body | Answer |
|---|---|---|
| `GET /partner/v1/ping` | | checks your signature |
| `GET /partner/v1/subjects` | | subjects, topics and syllabus references |
| `POST /partner/v1/links` | `{"code", "student_ref"}` | `{"link", "status", "student_ref"}` |
| `GET /partner/v1/links/{link}` | | `active` or `ended` |
| `DELETE /partner/v1/links/{link}` | | ends it |
| `POST /partner/v1/classes` | `{"code"}` | `{"class", "subject"}` |
| `PUT /partner/v1/classes/{class}/roster` | `{"students": [{"student_ref", "name"}]}` | the state of each student |
| `GET /partner/v1/classes/{class}/roster` | | `waiting_for_teacher`, `waiting_for_student`, `active`, `declined` |
| `PUT /partner/v1/results/{id}` | a paper | what happened to it |
| `DELETE /partner/v1/results/{id}` | | `{"state": "deleted"}` |

## Orders from teachers

Two more services, each switched on by itself when both sides agree. Until then these requests answer 404.

* **materials**: a teacher orders a homework, a mock exam or classified past-paper questions for a class.
  You deliver questions, files, or both. It arrives as a **draft**: the teacher checks it, changes it and sends it.
* **assistants**: a teacher asks for a team for a class. You answer with the team, its office hours and where to reach it;
  the teacher and the students of that class see it.

| Request | Body | Answer |
|---|---|---|
| `GET /partner/v1/orders` | | open orders, oldest first (`?state=delivered` and so on for others) |
| `GET /partner/v1/orders/{order}` | | one order |
| `PATCH /partner/v1/orders/{order}` | `{"state", "message"}` | `accepted`, `working`, `declined`, or `ended` for a running team. The teacher sees the message |
| `POST /partner/v1/orders/{order}/files?name=Sheet.pdf` | the file itself | a PDF up to 20 MB or a JPEG/PNG/WebP up to 8 MB, at most 5 |
| `PUT /partner/v1/orders/{order}/delivery` | below | the files sent before it and these questions become the draft |
| `PUT /partner/v1/orders/{order}/team` | below | starts the assistants service; send it again to change it |

An order for materials:

```json
{"order": "ord_...", "service": "materials", "kind": "classified", "state": "sent", "subject": "physics", "school_year": "sec_2",
 "language": "en", "students": 24, "topics": ["..."], "topic_names": ["..."], "questions": 10, "difficulty": "mixed",
 "needed_by": "2027-01-10", "notes": "From the 2022 exams on"}
```

The delivery. `type` is `choice`, `truefalse` (answer `true` or `false`), `short` or `long`. Without `questions`, the files are
the homework: students solve on paper and the teacher marks it out of `total`. `minutes` counts for exams.

```json
{"title": "Ohm's law, classified", "note": "", "minutes": null, "total": null, "questions": [
  {"type": "choice", "question": "The unit of resistance is", "choices": ["ohm", "volt"], "answer": "ohm", "marks": 1,
   "topic": "0625:4.2", "difficulty": "easy"},
  {"type": "long", "question": "Find R.", "answer": "R = V / I = 24 ohm", "points": "1 formula, 1 value, 1 unit", "marks": 3}]}
```

An order for assistants has `tasks` (`follow_up`, `questions`, `marking`, `parents`, `operations`), `hours`, `from`, `notes`,
`students` (a number), and the teacher's name and phone number, typed for this purpose. The phone number is deleted from Masark
when the order ends. The team (`day`: 0 is Monday; times are Egyptian; `contact` is a phone number in digits or an `https://` address):

```json
{"assistants": [{"name": "Nour", "role": "Physics"}], "office_hours": [{"day": 5, "from": "18:00", "to": "20:00"}],
 "contact": "https://wa.me/201001234567"}
```

For a file, sign the bytes of the file as the body, and the path **with** its `?name=` part exactly as it is sent
(letters other than English ones percent-encoded). A cancelled order answers 410. No order ever contains anything about a student, and the
assistants get no login to Masark: whether they should is open (question 9).

## When something goes wrong

| Code | Meaning | What to do |
|---|---|---|
| 401 | the signature or the time is wrong | check the signing and the server's clock |
| 404 | this link, class or result does not exist | do not repeat |
| 409 | the result id belongs to another student | use another id |
| **410** | **the student or teacher ended the connection** | **stop sending for this link** |
| 413 | larger than 512 KB | |
| 422 | something in the paper is not right; `detail` says what | correct it, then send again |
| 429 | too many requests (600 papers a minute) | wait a minute |
| 5xx or no answer | Masark is not available | send again later with the same id |

Please send each paper once when it is released, and again only when its marks change.

## What we would like to ask you

1. Can your system send a paper to another server when it is released (a webhook or an export)?
2. Which topic or skill names do you use, per subject? A list lets us match them all before the first paper.
3. Do you keep the question's text and the student's answer, or only marks and feedback?
4. How do you record whether a teacher or your team reviewed a paper?
5. Who at Sahahly may hold the secret, and how do we exchange it privately?
6. What do your agreements with schools and parents say about passing results on, especially for students under 18?
7. Which class do we try it with first?
8. Which subjects and kinds of material can you prepare on order, how long does it take, and who pays for it and how?
9. What do your assistants need from Masark to follow students up? Anything about a student would need that student's consent first.
10. Past-paper questions belong to the exam boards: what are you allowed to pass on?
