from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parent
with ZipFile(root / "render_monitor-0.9.2.zip", "w", ZIP_DEFLATED) as bundle:
    for source in sorted((root / "render_monitor").glob("*.py")):
        bundle.write(source, source.relative_to(root))
    bundle.write(root / "render_monitor/chime.wav", "render_monitor/chime.wav")
