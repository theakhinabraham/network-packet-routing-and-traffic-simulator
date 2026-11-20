"""Launch the Network Packet Routing and Traffic Simulator.

    python run.py              -> http://127.0.0.1:5000
    python run.py --port 8080
"""

from __future__ import annotations

import argparse
import webbrowser
from threading import Timer

from netsim.web.app import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Network Packet Routing and Traffic Simulator")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser tab")
    args = parser.parse_args()

    app = create_app()
    url = f"http://{args.host}:{args.port}"
    print(f"\n  Network Packet Routing & Traffic Simulator\n  -> {url}\n  (Ctrl+C to stop)\n")
    if not args.no_browser:
        Timer(1.0, lambda: webbrowser.open(url)).start()
    app.run(host=args.host, port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
