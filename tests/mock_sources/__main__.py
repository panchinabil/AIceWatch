import argparse
import time
from pathlib import Path

from .server import MockSourceServer

parser = argparse.ArgumentParser(description="Run the deterministic AIceWatch mock devices.")
parser.add_argument("--root", type=Path, default=Path(__file__).parent / "fixtures",
                    help="Folder holding images/ and telemetry.csv for filesystem sources")
parser.add_argument("--http-port", type=int, default=8001)
parser.add_argument("--ais-port", type=int, default=10110)
args = parser.parse_args()

args.root.mkdir(parents=True, exist_ok=True)
with MockSourceServer(args.root, http_port=args.http_port, ais_port=args.ais_port) as sources:
    print(f"camera={sources.camera_url}", flush=True)
    print(f"telemetry={sources.telemetry_url}", flush=True)
    print(f"ais={sources.ais_address}", flush=True)
    print(f"images={sources.image_folder}", flush=True)
    print(f"csv={sources.telemetry_csv}", flush=True)
    while True:
        time.sleep(1)
