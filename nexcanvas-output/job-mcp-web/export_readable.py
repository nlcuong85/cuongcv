"""Export the website's large-print editions from the native NexCanvas figures.

The canonical topology and existing artifacts stay untouched. Each web PNG is
rendered directly from the styled editable Draw.io shipped beside it.
"""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
TARGET = HERE.parents[1] / "experimental/application-package-mcp/resources/diagrams/nexcanvas"
FIGURES = ("start", "package", "ats", "interview", "privacy", "technical-review", "technical-bootstrap")


def set_style(cell, **changes):
    styles = [item for item in cell.get("style", "").split(";")
              if item and item.partition("=")[0] not in changes]
    cell.set("style", ";".join(styles + [f"{key}={value}" for key, value in changes.items()]) + ";")


def export(key, drawio):
    tech = key.startswith("technical-")
    project = HERE.parent / "job-mcp-technical" / key.removeprefix("technical-") if tech else HERE / key
    tree = ET.parse(project / "artifacts/diagram.drawio")
    for cell in tree.iter("mxCell"):
        ident = cell.get("id", "")
        if cell.get("edge") == "1":
            set_style(cell, strokeWidth=3.6 if tech else 3.2, endSize=9)
        elif ident.startswith("node-"):
            set_style(cell, fontSize=21 if tech else 20)
            if tech and "image=" in cell.get("style", ""):
                # Put the icon beside the copy instead of giving it a fixed
                # band above text that can grow to four lines.
                set_style(cell, imageWidth=34, imageHeight=34, imageAlign="left",
                          imageVerticalAlign="middle", spacingTop=2, spacingLeft=47,
                          align="left", verticalAlign="middle")
            label = cell.get("value", "")
            if not tech:
                # The kind labels (ACTOR/TASK) repeat the icon but take a text line.
                label = re.sub(r"<br><font color='#64748B' size='2'>[^<]+</font>", "", label)
            label = re.sub(r"<font(?: color='[^']+')? size='2'>(.*?)</font>",
                           r'<span style="font-size:17px;color:#27364c">\1</span>', label)
            cell.set("value", label.replace(" This completes the step.", ""))
        elif ident.startswith("boundary-") or ident.startswith("label-"):
            set_style(cell, fontSize=18)
        elif ident.startswith("step-"):
            set_style(cell, fontSize=15)
    with tempfile.TemporaryDirectory(prefix="jobmcp-readable-") as tmp:
        source = Path(tmp) / f"{key}.drawio"
        image = Path(tmp) / f"{key}.png"
        tree.write(source, encoding="utf-8", xml_declaration=True)
        subprocess.run([drawio, "--export", "--format", "png", "--scale", "2",
                        "--output", str(image), str(source)], check=True)
        for item in (source, image):
            (TARGET / item.name).write_bytes(item.read_bytes())


if __name__ == "__main__":
    binary = os.environ.get("DRAWIO_BIN", "/Applications/draw.io.app/Contents/MacOS/draw.io")
    for figure in FIGURES:
        export(figure, binary)
