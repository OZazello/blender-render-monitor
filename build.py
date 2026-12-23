"""Build the installable Free add-on from this checkout."""
import ast
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parent
package = root / "render_monitor"
tree = ast.parse((package / "__init__.py").read_text(encoding="utf8"))
version = ".".join(map(str, ast.literal_eval(tree.body[0].value)["version"]))
target = root / f"RenderMonitor-Free-{version}.zip"
with ZipFile(target, "w", ZIP_DEFLATED) as bundle:
    for source in sorted([*package.glob("*.py"), package / "chime.wav"]):
        bundle.write(source, source.relative_to(root))
print(target.name)
