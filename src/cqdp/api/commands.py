"""``cqdp studio``: verify restored artifacts and serve the Research Studio locally."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_UNAVAILABLE = 2
STUDIO_GROUPS = ("studio",)


def add_studio_commands(commands: Any) -> None:
    studio = commands.add_parser(
        "studio", help="Phase 4.5 CQDP Research Studio: verify artifacts, serve the app"
    )
    actions = studio.add_subparsers(dest="studio_command", metavar="ACTION", required=True)
    verify = actions.add_parser(
        "verify",
        help="verify the restored artifacts (data, runs, cache, evaluations) and record the "
        "pilot progress snapshot; no inference",
    )
    verify.add_argument("--json", action="store_true", help="print the snapshot as JSON")
    serve = actions.add_parser("serve", help="serve the API (and the built frontend) locally")
    serve.add_argument("--host", default="127.0.0.1", help="bind address (default: 127.0.0.1)")
    serve.add_argument("--port", type=int, default=8000, help="port (default: 8000)")
    serve.add_argument(
        "--no-live", action="store_true", help="disable live inference (recorded mode only)"
    )


def _verify(args: argparse.Namespace) -> int:
    from cqdp.api.services.verify import run_verification

    snapshot = run_verification(Path.cwd())
    if args.json:
        print(json.dumps(snapshot, indent=2, sort_keys=True))
    else:
        for group in snapshot["groups"]:
            mark = "PASS" if group["passed"] == group["total"] else "FAIL"
            print(f"{mark} {group['name']}: {group['passed']}/{group['total']} {group['detail']}")
            for failure in group["failed"]:
                print(f"     - {failure['name']}: {failure['detail']}")
        pilot = snapshot.get("pilot")
        if pilot:
            print(
                f"pilot {pilot['run_id']}: {pilot['completed']}/{pilot['planned']} generations, "
                f"{pilot['missing']} missing (paused; not resumed)"
            )
        print(f"{snapshot['passed']}/{snapshot['total']} checks passed")
    return EXIT_OK if snapshot["passed"] == snapshot["total"] else EXIT_FAILED


def _serve(args: argparse.Namespace) -> int:
    import os

    try:
        import uvicorn
    except ImportError:
        print("the studio extra is not installed: uv sync --locked --extra studio", file=sys.stderr)
        return EXIT_UNAVAILABLE
    from cqdp.api.main import create_app
    from cqdp.api.settings import StudioSettings

    if args.no_live:
        os.environ["CQDP_STUDIO_LIVE"] = "0"
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print(
            "warning: binding beyond localhost exposes private research data; the Studio has "
            "no authentication",
            file=sys.stderr,
        )
    settings = StudioSettings.from_env(Path.cwd())
    app = create_app(settings)
    where = "with the built frontend" if settings.frontend_dist else "API only (no frontend/dist)"
    print(f"CQDP Research Studio on http://{args.host}:{args.port} ({where})")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return EXIT_OK


def run_studio_command(args: argparse.Namespace) -> int:
    handlers = {"verify": _verify, "serve": _serve}
    return handlers[args.studio_command](args)
