import argparse
import json
import time
from typing import Any

from celery.result import AsyncResult

from celery_app import app
from tasks import sleeper


def _print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2, default=str))


def cmd_submit(args: argparse.Namespace) -> int:
    task_ids: list[str] = []
    for _ in range(args.count):
        result = sleeper.apply_async(args=(args.seconds,), kwargs={"tick": args.tick})
        task_ids.append(result.id)

    if args.json:
        _print_json({"task_ids": task_ids})
    else:
        for task_id in task_ids:
            print(task_id)
    return 0


def cmd_revoke(args: argparse.Namespace) -> int:
    for task_id in args.id:
        app.control.revoke(task_id, terminate=args.terminate, signal=args.signal)

    _print_json(
        {
            "revoked": args.id,
            "terminate": args.terminate,
            "signal": args.signal,
        }
    )
    return 0


def _status_payload(task_id: str) -> dict[str, Any]:
    result = AsyncResult(task_id, app=app)
    return {
        "id": result.id,
        "state": result.state,
        "ready": result.ready(),
        "successful": result.successful() if result.ready() else None,
        "result": result.result if result.ready() else None,
        "info": result.info,
    }


def cmd_status(args: argparse.Namespace) -> int:
    deadline = None if args.timeout <= 0 else time.time() + args.timeout

    while True:
        payload = _status_payload(args.id)
        _print_json(payload)

        if not args.watch:
            return 0

        if payload["ready"]:
            return 0

        if deadline is not None and time.time() >= deadline:
            return 2

        time.sleep(args.interval)


def cmd_inspect(args: argparse.Namespace) -> int:
    if not any([args.ping, args.active, args.reserved, args.scheduled, args.revoked, args.stats]):
        args.ping = True
        args.active = True
        args.reserved = True
        args.revoked = True

    insp = app.control.inspect(timeout=args.timeout)

    def call(name: str) -> Any:
        method = getattr(insp, name, None)
        if method is None:
            return {"error": f"inspect has no method: {name}()"}
        try:
            return method()
        except Exception as exc:  # noqa: BLE001
            return {"error": f"{type(exc).__name__}: {exc}"}

    payload = {
        "ping": call("ping") if args.ping else None,
        "active": call("active") if args.active else None,
        "reserved": call("reserved") if args.reserved else None,
        "scheduled": call("scheduled") if args.scheduled else None,
        "revoked": call("revoked") if args.revoked else None,
        "stats": call("stats") if args.stats else None,
    }
    _print_json(payload)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Celery revoke demo (Redis broker/backend)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_submit = sub.add_parser("submit", help="submit sleeper task(s)")
    p_submit.add_argument("--seconds", type=float, default=30.0, help="sleep seconds per task")
    p_submit.add_argument("--tick", type=float, default=1.0, help="progress tick seconds")
    p_submit.add_argument("--count", type=int, default=1, help="how many tasks to submit")
    p_submit.add_argument("--json", action="store_true", help="print JSON output")
    p_submit.set_defaults(func=cmd_submit)

    p_revoke = sub.add_parser("revoke", help="revoke task id(s)")
    p_revoke.add_argument("--id", nargs="+", required=True, help="celery task id(s)")
    p_revoke.add_argument("--terminate", action="store_true", help="terminate if task is running")
    p_revoke.add_argument("--signal", default="SIGTERM", help="signal used when --terminate")
    p_revoke.set_defaults(func=cmd_revoke)

    p_status = sub.add_parser("status", help="query task state/result")
    p_status.add_argument("--id", required=True, help="celery task id")
    p_status.add_argument("--watch", action="store_true", help="poll until ready/timeout")
    p_status.add_argument("--interval", type=float, default=1.0, help="poll interval seconds")
    p_status.add_argument("--timeout", type=float, default=0.0, help="watch timeout seconds (<=0 means no)")
    p_status.set_defaults(func=cmd_status)

    p_inspect = sub.add_parser("inspect", help="inspect workers (active/reserved/revoked/...)")
    p_inspect.add_argument("--timeout", type=float, default=5.0, help="inspect timeout seconds")
    p_inspect.add_argument("--ping", action="store_true", help="include ping()")
    p_inspect.add_argument("--active", action="store_true", help="include active()")
    p_inspect.add_argument("--reserved", action="store_true", help="include reserved()")
    p_inspect.add_argument("--scheduled", action="store_true", help="include scheduled()")
    p_inspect.add_argument("--revoked", action="store_true", help="include revoked()")
    p_inspect.add_argument("--stats", action="store_true", help="include stats()")
    p_inspect.set_defaults(func=cmd_inspect)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
