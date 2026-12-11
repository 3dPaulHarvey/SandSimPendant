"""Run the firmware Bullet Hell engine and renderer in a local browser preview."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import math
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FRAME_BYTES = 240 * 240 * 4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8768)
    parser.add_argument("--compiler", default=r"C:\msys64\ucrt64\bin\g++.exe")
    args = parser.parse_args()
    output = ROOT / "build" / "bullethell-preview"
    output.mkdir(parents=True, exist_ok=True)
    binary = output / ("native.exe" if os.name == "nt" else "native")
    env = dict(os.environ)
    env["PATH"] = str(Path(args.compiler).resolve().parent) + os.pathsep + env.get("PATH", "")
    subprocess.run([args.compiler, "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-I", str(ROOT / "tests" / "mocks"), str(HERE / "native.cpp"),
                    "-o", str(binary)], check=True, env=env)
    with subprocess.Popen([str(binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as engine:
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def reply(self, status, content, content_type):
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(content)

            def do_GET(self):
                if self.path in ("/", "/index.html"):
                    self.reply(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
                else:
                    self.reply(404, b"Not found", "text/plain")

            def do_POST(self):
                if self.path != "/frame":
                    self.reply(404, b"Not found", "text/plain")
                    return
                try:
                    # Only the local preview may drive this single game instance.
                    expected_origin = f"http://127.0.0.1:{args.port}"
                    if self.headers.get("Origin", expected_origin) != expected_origin:
                        raise ValueError("Open the preview at " + expected_origin)
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= 1024:
                        raise ValueError("Invalid input length")
                    data = json.loads(self.rfile.read(length))
                    values = [float(data.get(key, 0)) for key in ("x", "y", "dt")]
                    if not all(math.isfinite(value) for value in values):
                        raise ValueError("Tilt and time must be finite")
                    x, y, dt = values
                    command = (f"{max(-1, min(1, x))} {max(-1, min(1, y))} "
                               f"{max(0, min(.1, dt))} "
                               f"{int(bool(data.get('fire')))} {int(bool(data.get('shield')))} "
                               f"{int(bool(data.get('restart')))} "
                               f"{max(0, min(5, int(data.get('boss', 0))))} "
                               f"{max(0, min(5, int(data.get('form', 0))))} "
                               f"{int(bool(data.get('bomb')))}\n")
                except (ValueError, TypeError, AttributeError, OverflowError) as error:
                    self.reply(400, str(error).encode(), "text/plain")
                    return
                try:
                    engine.stdin.write(command.encode("ascii"))
                    engine.stdin.flush()
                    header = engine.stdout.readline()
                    pixels = engine.stdout.read(FRAME_BYTES)
                    if not header or len(pixels) != FRAME_BYTES:
                        raise RuntimeError("Native renderer stopped; restart serve.py")
                    self.reply(200, header + pixels, "application/octet-stream")
                except (BrokenPipeError, RuntimeError) as error:
                    self.reply(503, str(error).encode(), "text/plain")

        try:
            with HTTPServer(("127.0.0.1", args.port), Handler) as server:
                print(f"Bullet Hell preview: http://127.0.0.1:{args.port}", flush=True)
                print("Actual firmware engine and 240px raster; Ctrl+C stops the preview.", flush=True)
                server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            engine.stdin.close()
            engine.terminate()


if __name__ == "__main__":
    main()
