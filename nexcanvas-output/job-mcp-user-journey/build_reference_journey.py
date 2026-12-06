"""Rebuild the V3 journey using the infrastructure diagram's visual system."""
import copy
import hashlib
import json
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent
ref = root.parent / "job-mcp-reference"
out = root / "reference-style"


def read(name):
    return json.loads((ref / name).read_text())


def write(name, data):
    p = out / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def facts(*ids):
    return [{"factId": i, "confidence": "confirmed"} for i in ids]


source = read("source_model.json")
source["facts"] = [f for f in source["facts"] if f["id"] in
                   {"client", "payload", "checks", "bootstrap", "tools", "http", "sop"}]
source["exclusions"] = ["Hosting and telemetry topology; see the infrastructure diagram."]
write("source_model.json", source)

model = read("diagram_model.json")
route = {"family": "product-ui", "profile": "user-flow"}
model["metadata"].update(title="Job MCP | Application journey",
                         subtitle="From an empty folder to the first application, then job 2, job 3 and beyond",
                         viewIntent="workflow", route=route, audience="Candidates and maintainers",
                         assumptions=[])
s, p = model["semantics"], model["presentation"]
s["groups"] = [
    dict(id=key, label=label, kind=kind, provenance=facts(*ids))
    for key, label, kind, ids in [
        ("device", "01 · Set up once", "boundary", ("client", "bootstrap")),
        ("public", "02 · Prepare and check each job", "boundary", ("bootstrap", "checks")),
        ("ops", "03 · Review, save and repeat", "boundary", ("sop", "checks")),
        ("guardrails", "Privacy and release rules", "foundation", ("payload", "sop")),
    ]
]
s["entities"], p["entities"], s["relationships"], p["relationships"] = [], [], [], []


def node(key, group, y, title, caption, glyph, kind, *ids):
    s["entities"].append(dict(id=key, label=title, caption=caption, kind=kind, provenance=facts(*ids)))
    x = {"device": 175, "public": 745, "ops": 1315}.get(group)
    layout = dict(x=x, y=y, width=310, height=126) if x is not None else dict(width=416, order=y)
    n = dict(semanticId=key, boundary=group, presentation="service-icon" if glyph else "note",
             importance="primary" if glyph else "support", layout=layout)
    if glyph:
        n["assetRef"] = "jobmcp-" + glyph
    p["entities"].append(n)


node("folder", "device", 200, "Candidate · open an empty folder",
     "Choose a dedicated workspace. Ask the local AI to connect to Job MCP.", "candidate", "person", "client")
node("connect", "device", 395, "Local AI · fetch complete bootstrap",
     "POST /mcp · get_complete_bootstrap\nFetch installer details and archive checksum.", "agent", "container", "bootstrap", "http")
node("install", "device", 590, "Local kit · verify and install",
     "Verify SHA-256 and install the full kit. Run audit_workspace_manifest and require workspace_current.", "kit", "container", "bootstrap")
node("profile", "device", 785, "Candidate · build a private profile",
     "Provide a CV and real examples. Discuss voice samples, photo, signature and enclosures. Keep originals local.", "files", "datastore", "payload", "client")
node("job", "public", 200, "Candidate · confirm this job’s type",
     "Paste the job description (JD). The agent reads it, but must ask: full-time, part-time, working student or internship?", "candidate", "decision", "bootstrap")
node("draft", "public", 395, "Local AI · draft against real evidence",
     "Record the answer for this JD. Tailor the CV and cover letter locally. Offer interview prep and ask for real stories if needed.", "agent", "container", "bootstrap", "checks")
node("ats", "public", 590, "Job MCP · ATS fit check",
     "POST /mcp · current manifest + CV text + JD. Return advisory fit and keyword findings. Recheck after CV edits.", "mcp", "service", "checks", "payload", "http")
node("writing", "public", 785, "Job MCP · selected-text review",
     "POST /mcp · current manifest + selected text. CV ×1; cover letter ×3; optional interview prep ×2; other writing ×1–3.", "mcp", "service", "checks", "payload", "http")
node("revise", "ops", 200, "Candidate + AI · review and revise",
     "Only add skills, keywords or stories the candidate can confirm. Run the required checks again on revised text.", "gates", "control", "checks", "sop")
node("render", "ops", 395, "Local kit · render and inspect",
     "Open the CV and cover letter renders. Check layout, page count, typography and attachments before release.", "snapshot", "document", "sop")
node("save", "ops", 590, "Local SOP · save package and receipt",
     "Keep final files and the review evidence tied to the exact artifact. An ATS score is advice, not a pass mark.", "receipt", "document", "sop", "checks")
node("repeat", "ops", 785, "Candidate · start job 2, job 3 and beyond",
     "Reuse the private profile, keep previous packages and start a fresh job record. Confirm the new job type again.", "files", "datastore", "bootstrap", "payload")
node("privacy", "guardrails", 1, "Only approved text and metadata leave the device",
     "Safe manifest for audit; CV text + JD for ATS; selected text for writing feedback. Source files and job history stay local.", None, "control", "payload", "checks")
node("recovery", "guardrails", 2, "Stale kit or missing evidence? Pause and fix it",
     "Back up and update managed kit files only, then re-audit. Never invent a claim or delete a candidate file.", None, "control", "bootstrap", "sop")


def edge(a, b, step, fact, line="control", ports=None, **layout):
    key = f"{a}-to-{b}"
    s["relationships"].append(dict(id=key, source=a, target=b, kind=line, provenance=facts(fact)))
    sp, tp = ports or ([.5, 1], [.5, 0])
    e = dict(semanticId=key, lineClass=line, labelMode="none",
             importance="primary" if step else "secondary", layout=dict(sourcePort=sp, targetPort=tp, **layout))
    if step:
        e["step"] = step
    p["relationships"].append(e)


edge("folder", "connect", 1, "client")
edge("connect", "install", 2, "bootstrap", "data")
edge("install", "profile", 3, "bootstrap")
edge("profile", "job", 4, "bootstrap", ports=([1, .53], [0, .35]), midX=617)
edge("job", "draft", 5, "bootstrap")
edge("draft", "ats", 6, "checks", "data")
edge("ats", "writing", 7, "checks")
edge("writing", "revise", 8, "checks", "data", ports=([1, .53], [0, .35]), midX=1185)
edge("revise", "render", 9, "sop")
edge("render", "save", 10, "sop")
edge("save", "repeat", 11, "bootstrap")
edge("repeat", "job", None, "bootstrap", "dependency", ports=([1, .46], [.5, 0]),
     waypoints=[[1708, 843], [1708, 165], [900, 165]])

write("diagram_model.json", model)
lock = read("diagram_lock.json")
lock.update(viewIntent="workflow", route=route, sourceHash=hashlib.sha256(
    json.dumps(source, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest())
lock["decisions"].update(viewIntent="workflow", audience=model["metadata"]["audience"],
                         notation="user-flow", layout="layered",
                         layoutRationale="Three reference-style phase panels keep the reading order. "
                         "The hybrid grid reserves two handoff gutters and one separate repeat rail; "
                         "a single row needs too much width and obscures the repeat path.")
write("diagram_lock.json", lock)

manifest = read("assets/asset_manifest.json")
used = {n["assetRef"] for n in p["entities"] if "assetRef" in n}
manifest["assets"] = [copy.deepcopy(a) for a in manifest["assets"] if a["key"] in used]
for a in manifest["assets"]:
    a["state"] = "Synced"
    local = Path(a["localPath"])
    (out / local).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ref / local, out / local)
write("assets/asset_manifest.json", manifest)
