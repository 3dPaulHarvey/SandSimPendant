"""Assemble frames from mixed_fluid_browser_test.js --gif for VS Code review."""
from pathlib import Path
from PIL import Image

folder = Path(__file__).resolve().parents[1] / "build/screensaver-preview"
paths = sorted((folder / "fluid-frames").glob("*.png"))
assert len(paths) == 100, "Capture 100 browser frames with --gif first."
# Sample every overlay, including pressure colors, for one stable GIF palette.
sample = Image.new("RGB", (640, 136))
for n, k in enumerate([0, 20, 45, 70, 95]):
    sample.paste(Image.open(paths[k]).convert("RGB").resize((128, 136)), (n * 128, 0))
palette = sample.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
frames = [Image.open(p).convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE) for p in paths]
target = folder / "mixed-fluid-gallery.gif"
frames[0].save(target, save_all=True, append_images=frames[1:], duration=100, loop=0, optimize=False, disposal=2)
with Image.open(target) as result:
    assert result.n_frames == 100 and result.size == (640, 680)
    result.seek(80)
    result.load()
    print(f"{target}: {result.n_frames} frames, {result.size}, {target.stat().st_size:,} bytes")
