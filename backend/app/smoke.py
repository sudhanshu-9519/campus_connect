"""End-to-end smoke test of the demo flows against a *running* app.

    python -m app.smoke                                # via the Vite dev server (default)
    python -m app.smoke --base-url http://127.0.0.1:8000

Uses the demo accounts, so run ``python -m app.seed --demo-docs`` first.
Everything it creates is labelled "[Smoke]" and deleted again at the end,
so the demo data stays clean. Exits non-zero if any step fails.
"""

import argparse
import sys
from contextlib import contextmanager

import httpx

from app.demo_documents import make_pdf

HEADERS = {"X-Requested-With": "campus-connection"}
ACCOUNTS = {
    "admin": ("admin@campus.local", "Admin@1234"),
    "faculty": ("faculty.cse@campus.local", "Faculty@1234"),
    "student": ("student.cse@campus.local", "Student@1234"),
    "ece": ("student.ece@campus.local", "Student@1234"),
}


class Smoke:
    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.failures = 0
        self.clients: dict[str, httpx.Client] = {}

    @contextmanager
    def step(self, name: str):
        try:
            yield
            print(f"  PASS  {name}")
        except Exception as e:  # report and continue with the next step
            self.failures += 1
            print(f"  FAIL  {name}: {e}")

    def client(self, role: str) -> httpx.Client:
        if role not in self.clients:
            c = httpx.Client(base_url=f"{self.base}/api", headers=HEADERS, timeout=20)
            email, password = ACCOUNTS[role]
            r = c.post("/auth/login", json={"email": email, "password": password})
            expect(r.status_code == 200, f"login as {email} -> {r.status_code} {r.text[:120]}")
            self.clients[role] = c
        return self.clients[role]


def expect(cond: bool, message: str):
    if not cond:
        raise AssertionError(message)


def run(base: str) -> int:
    s = Smoke(base)
    ids: dict[str, int] = {}
    print(f"Smoke test against {s.base}")

    with s.step("API health"):
        r = httpx.get(f"{s.base}/api/health", timeout=10)
        expect(r.status_code == 200 and r.json()["status"] == "ok", f"{r.status_code} {r.text[:120]}")

    if "5173" in s.base:
        with s.step("Frontend is served"):
            r = httpx.get(s.base, timeout=10)
            expect(r.status_code == 200 and "Campus Connection" in r.text, f"{r.status_code}")

    with s.step("All three roles sign in and get the right role"):
        for role, expected in (("admin", "admin"), ("faculty", "faculty"), ("student", "student")):
            me = s.client(role).get("/auth/me").json()
            expect(me["role"] == expected, f"{role} -> {me['role']}")

    with s.step("Signed-out requests are refused"):
        r = httpx.get(f"{s.base}/api/documents", timeout=10)
        expect(r.status_code == 401, f"-> {r.status_code}")

    with s.step("Student sees only their scope in the library"):
        docs = s.client("student").get("/documents", params={"limit": 100}).json()["items"]
        expect(len(docs) > 0, "no documents – did you run the demo seed?")
        for d in docs:
            expect(d["program"]["code"] == "BTECH", f"{d['title']} is {d['program']['code']}")
            expect(d["branch"] is None or d["branch"]["code"] == "CSE", f"{d['title']} is for {d['branch']}")
            expect(d["semester"] is None or d["semester"]["number"] == 3, f"{d['title']} is for sem {d['semester']}")
        ids["visible_doc"] = docs[0]["id"]

    with s.step("Student downloads a document"):
        r = s.client("student").get(f"/documents/{ids['visible_doc']}/download")
        expect(r.status_code == 200 and len(r.content) > 0, f"-> {r.status_code}")
        expect(r.headers["content-disposition"].startswith("attachment"), "not sent as an attachment")

    with s.step("Student cannot reach ECE material by guessing IDs"):
        hidden = s.client("admin").get("/documents", params={"q": "signals"}).json()["items"]
        expect(bool(hidden), "ECE demo document missing")
        r = s.client("student").get(f"/documents/{hidden[0]['id']}/download")
        expect(r.status_code == 404, f"-> {r.status_code}")

    with s.step("Student cannot upload or open admin pages"):
        expect(s.client("student").get("/admin/users").status_code == 403, "admin users not refused")
        r = s.client("student").post("/documents", data={"title": "x"}, files={"file": ("x.pdf", b"%PDF-", "application/pdf")})
        expect(r.status_code == 403, f"upload -> {r.status_code}")

    with s.step("Faculty uploads within scope; student sees it"):
        opts = s.client("faculty").get("/documents/options").json()["programs"][0]
        cse = next(b["id"] for b in opts["branches"] if b["code"] == "CSE")
        sem3 = next(x["id"] for x in opts["semesters"] if x["number"] == 3)
        ids.update(program=opts["id"], cse=cse, sem3=sem3)
        r = s.client("faculty").post(
            "/documents",
            data={"title": "[Smoke] Upload check", "category": "notes", "academic_year": "2025-26",
                  "program_id": str(opts["id"]), "branch_id": str(cse), "semester_id": str(sem3)},
            files={"file": ("smoke.pdf", make_pdf(["smoke test"]), "application/pdf")},
        )
        expect(r.status_code == 201, f"-> {r.status_code} {r.text[:150]}")
        ids["doc"] = r.json()["id"]
        listed = [d["id"] for d in s.client("student").get("/documents", params={"q": "[Smoke]", "limit": 100}).json()["items"]]
        expect(ids["doc"] in listed, "student can't see the new upload")

    with s.step("Faculty cannot upload outside scope"):
        r = s.client("faculty").post(
            "/documents",
            data={"title": "[Smoke] Out of scope", "category": "notes", "academic_year": "2025-26", "program_id": str(ids["program"])},
            files={"file": ("smoke.pdf", make_pdf(["x"]), "application/pdf")},
        )
        expect(r.status_code == 403, f"-> {r.status_code}")

    with s.step("Unsafe files are rejected"):
        for name, content in (("evil.exe", b"MZ"), ("fake.pdf", b"\x89PNG\r\n\x1a\n...")):
            r = s.client("admin").post(
                "/documents",
                data={"title": "[Smoke] Bad file", "category": "notes", "academic_year": "2025-26", "program_id": str(ids["program"])},
                files={"file": (name, content, "application/octet-stream")},
            )
            expect(r.status_code == 422, f"{name} -> {r.status_code}")

    with s.step("Faculty edits and archives; student loses access"):
        r = s.client("faculty").patch(f"/documents/{ids['doc']}", json={"title": "[Smoke] Upload check (edited)"})
        expect(r.status_code == 200, f"edit -> {r.status_code}")
        expect(s.client("faculty").post(f"/documents/{ids['doc']}/archive").status_code == 200, "archive failed")
        expect(s.client("student").get(f"/documents/{ids['doc']}").status_code == 404, "student still sees archived doc")

    with s.step("Announcements reach only their audience"):
        r = s.client("faculty").post(
            "/announcements",
            json={"title": "[Smoke] CSE notice", "body": "Smoke test.", "program_id": ids["program"], "branch_id": ids["cse"], "semester_id": ids["sem3"]},
        )
        expect(r.status_code == 201, f"create -> {r.status_code} {r.text[:150]}")
        ids["ann"] = r.json()["id"]
        cse_feed = [a["id"] for a in s.client("student").get("/announcements", params={"limit": 100}).json()["items"]]
        ece_feed = [a["id"] for a in s.client("ece").get("/announcements", params={"limit": 100}).json()["items"]]
        expect(ids["ann"] in cse_feed, "CSE student doesn't see it")
        expect(ids["ann"] not in ece_feed, "ECE student sees it")

    with s.step("Faculty directory lists faculty and keeps private phones private"):
        r = s.client("student").get("/directory/faculty", params={"limit": 100})
        expect(r.status_code == 200, f"-> {r.status_code}")
        people = {p["email"]: p for p in r.json()["items"]}
        expect("faculty.cse@campus.local" in people and "faculty.mba@campus.local" in people, "demo faculty missing")
        expect(people["faculty.cse@campus.local"]["phone"] is not None, "shared phone not shown")
        expect(people["faculty.mba@campus.local"]["phone"] is None and "91234" not in r.text, "private phone leaked")

    with s.step("Clean up smoke data"):
        if "ann" in ids:
            s.client("faculty").patch(f"/announcements/{ids['ann']}", json={"status": "archived"})
            r = s.client("admin").delete(f"/announcements/{ids['ann']}")
            expect(r.status_code == 204, f"announcement delete -> {r.status_code}")
        if "doc" in ids:
            r = s.client("admin").delete(f"/documents/{ids['doc']}")
            expect(r.status_code == 204, f"document delete -> {r.status_code}")
        leftovers = s.client("admin").get("/documents", params={"q": "[Smoke]", "status": "archived"}).json()["total"]
        leftovers += s.client("admin").get("/documents", params={"q": "[Smoke]"}).json()["total"]
        expect(leftovers == 0, f"{leftovers} smoke document(s) left behind")

    with s.step("Sign out ends the session"):
        c = s.client("student")
        expect(c.post("/auth/logout").status_code == 204, "logout failed")
        expect(c.get("/auth/me").status_code == 401, "session still valid after logout")

    for c in s.clients.values():
        c.close()
    print(f"\n{'All smoke checks passed.' if not s.failures else f'{s.failures} smoke check(s) FAILED.'}")
    return 1 if s.failures else 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base-url", default="http://localhost:5173")
    sys.exit(run(p.parse_args().base_url))
