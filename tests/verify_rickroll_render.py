"""Compare the native firmware render with the independent source-GIF oracle."""
import hashlib
import json
from pathlib import Path
import sys

expected = json.loads(Path(sys.argv[1]).read_text())
actual = Path(sys.argv[2]).read_bytes()
frame_bytes = expected["frame_bytes"]
assert len(actual) == len(expected["frames"]) * frame_bytes, "Wrong rendered size"
for frame in expected["frames"]:
    index = frame["frame_index"]
    pixels = actual[index * frame_bytes:(index + 1) * frame_bytes]
    assert hashlib.sha256(pixels).hexdigest() == frame["sha256"], f"Frame {index} differs"
assert Path(sys.argv[3]).read_bytes() == Path(sys.argv[4]).read_bytes(), "Asset regeneration differs"
print(f"All {len(expected['frames'])} rendered frames match the GIF conversion pixel for pixel; asset regeneration is exact.")
