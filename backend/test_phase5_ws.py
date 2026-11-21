import asyncio
import json
import urllib.request
import urllib.error

import websockets

BASE_HTTP = "http://127.0.0.1:8000/api/v1"
BASE_WS = "ws://127.0.0.1:8000/api/v1"


def http_json(method: str, path: str, payload: dict | None = None, token: str | None = None) -> dict | list:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(f"{BASE_HTTP}{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


def register_or_login(email: str, password: str, full_name: str, role: str) -> str:
    try:
        http_json("POST", "/auth/register", {
            "email": email, "password": password, "full_name": full_name, "role": role
        })
    except urllib.error.HTTPError as e:
        if e.code != 409:
            raise
    res = http_json("POST", "/auth/login", {"email": email, "password": password})
    return res["access_token"]


async def main() -> None:
    teacher_token = register_or_login("ws_teacher@test.edu", "StrongPass123!", "WS Teacher", "teacher")
    student_token = register_or_login("ws_student@test.edu", "StrongPass123!", "WS Student", "student")

    domains = http_json("GET", "/domains", token=teacher_token)
    tech_domain = next(d for d in domains if d["slug"] == "technology")

    room = http_json("POST", "/classrooms", {
        "title": "Live ML Lecture",
        "domain_id": tech_domain["id"],
        "source_language": "en",
    }, token=teacher_token)
    room_id = room["id"]
    room_code = room["room_code"]

    http_json("POST", f"/classrooms/{room_id}/start", token=teacher_token)
    http_json("POST", "/classrooms/join", {"room_code": room_code, "target_language": "hi"}, token=student_token)

    teacher_url = f"{BASE_WS}/ws/classrooms/{room_id}?token={teacher_token}"
    student_url = f"{BASE_WS}/ws/classrooms/{room_id}?token={student_token}"

    async with websockets.connect(student_url) as student_ws, websockets.connect(teacher_url) as teacher_ws:
        print(f"Connected Teacher & Student to room {room_code}. Sending sentence...")
        await teacher_ws.send(json.dumps({
            "type": "text_input",
            "text": "We train this model with gradient descent and backpropagation."
        }))

        teacher_echo = json.loads(await asyncio.wait_for(teacher_ws.recv(), timeout=30))
        student_msg = json.loads(await asyncio.wait_for(student_ws.recv(), timeout=60))

        print("\n--- PHASE 5 WEBSOCKET RESULT ---")
        print("Teacher Echo :", teacher_echo)
        print("Student Sub  :", student_msg)
        assert student_msg["type"] == "subtitle"
        assert len(student_msg["matched_terms"]) == 2
        print("PHASE 5 PASSED")


if __name__ == "__main__":
    asyncio.run(main())