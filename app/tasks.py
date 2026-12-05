import time


def send_email(payload: dict) -> dict:
    time.sleep(2)  # pretend this is slow work
    return {"sent_to": payload.get("to")}


def always_fails(payload: dict) -> dict:
    raise RuntimeError("this task always fails")


TASKS = {
    "send_email": send_email,
    "always_fails": always_fails,
}