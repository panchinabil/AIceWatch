import io
import json
import socket
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image, ImageDraw


def _bits(value, width):
    return f"{value:0{width}b}"[-width:]


def _ais_sentence():
    payload = "".join(
        [
            _bits(1, 6),
            _bits(0, 2),
            _bits(123456789, 30),
            _bits(0, 4),
            _bits(0, 8),
            _bits(74, 10),
            _bits(1, 1),
            _bits(9_390_000, 28),
            _bits(46_920_000, 27),
            _bits(1820, 12),
            _bits(182, 9),
            _bits(0, 6),
            _bits(0, 2),
            _bits(0, 3),
            _bits(0, 19),
        ]
    )
    payload += "0" * ((6 - len(payload) % 6) % 6)
    chars = []
    for offset in range(0, len(payload), 6):
        value = int(payload[offset : offset + 6], 2)
        chars.append(chr(value + 48 if value < 40 else value + 56))
    return f"!AIVDM,1,1,,A,{''.join(chars)},0*00\r\n"


class MockSourceServer:
    """Deterministic HTTP camera/telemetry and AIS source backend."""

    def __init__(self, root: Path, http_port=8001, ais_port=10110):
        self.root = Path(root)
        self.http_port = http_port
        self.ais_port = ais_port
        self.camera_fail = False
        self.telemetry_fail = False
        self.ais_disconnect = False
        self.image_folder = self.root / "images"
        self.telemetry_csv = self.root / "telemetry.csv"
        self.image_folder.mkdir(parents=True, exist_ok=True)
        if not self.telemetry_csv.exists():
            self.telemetry_csv.write_text(
                "timestamp,lat,lon,heading,speed,system\n"
                "2026-01-01T10:00:00Z,78.2232,15.6469,182,7.4,Mock CSV\n"
            )
        self._http = None
        self._ais = None
        self._ais_stop = threading.Event()

    @property
    def camera_url(self):
        return f"http://127.0.0.1:{self.http_port}/camera.jpg"

    @property
    def telemetry_url(self):
        return f"http://127.0.0.1:{self.http_port}/telemetry"

    @property
    def ais_address(self):
        return f"tcp://127.0.0.1:{self.ais_port}"

    def add_image(self, stem=None):
        stem = stem or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%S")
        path = self.image_folder / f"{stem}.jpg"
        path.write_bytes(self._jpeg())
        return path

    def append_telemetry(self):
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.telemetry_csv.open("a") as file:
            file.write(f"{timestamp},78.2232,15.6469,182,7.4,Mock CSV\n")
        return timestamp

    def _jpeg(self):
        out = io.BytesIO()
        image = Image.new("RGB", (1280, 720), (24, 94, 128))
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 470, 1280, 720), fill=(205, 229, 235))
        draw.text((40, 40), f"Mock camera {datetime.now():%H:%M:%S}", fill="white")
        image.save(out, format="JPEG", quality=90)
        return out.getvalue()

    def _reading(self):
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "lat": 78.2232,
            "lon": 15.6469,
            "heading": 182,
            "speed": 7.4,
            "system": "Mock GPS",
        }

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *_):
        self.stop()

    def start(self):
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/camera.jpg":
                    if owner.camera_fail:
                        self.send_error(503)
                        return
                    body, content_type = owner._jpeg(), "image/jpeg"
                elif self.path == "/telemetry":
                    if owner.telemetry_fail:
                        self.send_error(503)
                        return
                    body, content_type = json.dumps(owner._reading()).encode(), "application/json"
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                if self.path == "/controls/camera/failure":
                    owner.camera_fail = not owner.camera_fail
                elif self.path == "/controls/telemetry/failure":
                    owner.telemetry_fail = not owner.telemetry_fail
                elif self.path == "/controls/ais/disconnect":
                    owner.ais_disconnect = not owner.ais_disconnect
                elif self.path == "/controls/files/add-image":
                    owner.add_image()
                elif self.path == "/controls/csv/append-row":
                    owner.append_telemetry()
                else:
                    self.send_error(404)
                    return
                self.send_response(204)
                self.end_headers()

            def log_message(self, *_):
                return

        self._http = ThreadingHTTPServer(("127.0.0.1", self.http_port), Handler)
        self.http_port = self._http.server_port
        threading.Thread(target=self._http.serve_forever, daemon=True).start()
        threading.Thread(target=self._serve_ais, daemon=True).start()

    def stop(self):
        if self._http:
            self._http.shutdown()
            self._http.server_close()
        self._ais_stop.set()
        if self._ais:
            self._ais.close()

    def _serve_ais(self):
        with socket.socket() as server:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind(("127.0.0.1", self.ais_port))
            self.ais_port = server.getsockname()[1]
            server.listen()
            self._ais = server
            server.settimeout(0.5)
            while not self._ais_stop.is_set():
                try:
                    client, _ = server.accept()
                except TimeoutError:
                    continue
                except OSError:
                    break

                def send():
                    try:
                        while not self.ais_disconnect:
                            client.sendall(_ais_sentence().encode())
                            time.sleep(2)
                    except OSError:
                        pass
                    finally:
                        client.close()

                threading.Thread(target=send, daemon=True).start()


if __name__ == "__main__":
    root = Path(__file__).parent / "fixtures"
    root.mkdir(parents=True, exist_ok=True)
    with MockSourceServer(root) as sources:
        print(f"camera={sources.camera_url}")
        print(f"telemetry={sources.telemetry_url}")
        print(f"ais={sources.ais_address}")
        while True:
            time.sleep(1)
