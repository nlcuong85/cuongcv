"""Generate the detailed companion to the reference-style overview."""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parent
base = root / "reference-style"
out = root / "detailed"


def read(name):
    return json.loads((base / name).read_text())


def write(name, data):
    target = out / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


source = read("source_model.json")
revision = git("rev-parse", "HEAD")
source["sources"].append(dict(id="kit-repo", type="repository", location=git("rev-parse", "--show-toplevel"),
                              snapshot=revision, repository=dict(remote=git("remote", "get-url", "origin"),
                                                                  revision=revision, dirty=True,
                                                                  capturedAt=git("show", "-s", "--format=%cI", revision))))
kit = "experimental/application-package-mcp/resources/workspace-template/AGENTS.md"
for key, claim, lo, hi in [
    ("intake", "Bootstrap, approved folder, strict boot and CV or confirmed profile notes.", 9, 15),
    ("voice", "Optional voice samples, stored locally; enough or declined suppresses unsolicited reminders.", 46, 60),
    ("enclosures", "CV required; only confirmed evidence may be listed; warn and continue if CV is the only enclosure.", 148, 158),
    ("layout", "Match an existing visual reference or use the kit's English/German HTML template.", 182, 192),
    ("ats-refresh", "ATS suggestions need confirmation and edited CVs need a new matching check.", 193, 199),
    ("interview", "Opt-in interview prep, real incidents only, two writing reviews.", 203, 222),
]:
    source["facts"].append(dict(id=key, claim=claim, confidence="confirmed",
                                evidence=[dict(sourceId="kit-repo", path=kit, startLine=lo, endLine=hi)]))
write("source_model.json", source)

model = read("diagram_model.json")
model["metadata"].update(title="Job MCP | Complete application journey",
                         subtitle="One-time setup, decisions for each job, and the paths back when something is missing")
s, p = model["semantics"], model["presentation"]
notes = [n for n in s["entities"] if n["id"] in {"privacy","recovery"}]
note_layouts = [n for n in p["entities"] if n["semanticId"] in {"privacy","recovery"}]
p["canvas"].update(width=2400, height=2060)
s["groups"][1]["label"] = "02 · Job intake, draft and checks"
s["groups"][2]["label"] = "03 · Release and later jobs"
s["entities"], p["entities"], s["relationships"], p["relationships"] = [], [], [], []
positions = {}


def facts(*ids):
    return [dict(factId=i, confidence="confirmed") for i in ids]


def node(key, group, row, label, caption, glyph, fact, side=False, decision=False):
    # Separate main rails, exception cards and phase handoff gutters.
    x = {"device": 100, "public": 880, "ops": 1660}[group] + (350 if side else 0)
    y = 185 + row * 185
    w, h = (246, 94) if decision else (246, 134 if glyph else 120)
    positions[key] = (x, y, w, h)
    s["entities"].append(dict(id=key, label=label, caption=caption, description=caption, provenance=facts(fact),
                              kind="decision" if decision else "person" if key=="open" else "task"))
    item = dict(semanticId=key, boundary=group, importance="secondary" if side else "primary",
                presentation="shape" if decision else "service-icon" if glyph else "semantic-card",
                layout=dict(x=x, y=y, width=w, height=h))
    if glyph:
        item["assetRef"] = "jobmcp-" + glyph
    p["entities"].append(item)


node("open", "device", 0, "Candidate approves workspace", "Create a dedicated empty folder. The agent introduces Job MCP and explains what stays local.", "candidate", "intake")
node("bootstrap", "device", 1, "Fetch, install and audit the kit", "POST /mcp · get_complete_bootstrap. Verify SHA-256, install the full kit and submit the safe manifest.", "kit", "bootstrap")
node("current", "device", 2, "Workspace current?", "", None, "bootstrap", decision=True)
node("repair", "device", 2, "Repair managed kit only", "Explain the issue, back up changes, install managed files, then re-audit. Keep all candidate files.", None, "intake", side=True)
node("strict", "device", 3, "Start the local SOP", "After audit_workspace_manifest returns workspace_current, run the local SOP in strict mode.", "agent", "intake")
node("profile", "device", 4, "Build the private profile", "Ask for the CV or confirmed history; clarify education, roles and CV language.", "files", "intake")
node("voice", "device", 5, "Enough voice evidence?", "", None, "voice", decision=True)
node("samples", "device", 5, "Offer optional writing samples", "Ask for user-written emails, stories or IELTS writing. If declined, stop reminders; use an agreed fallback.", None, "voice", side=True)
node("format", "device", 6, "Agree document preferences", "Match a supplied CV layout in editable HTML, or use the English/German starter template.", "snapshot", "layout")
node("ready", "device", 7, "Reuse profile for future jobs", "Keep evidence and voice files on-device. Ask about photo/signature and allow the candidate to skip.", "files", "intake")

node("jd", "public", 0, "Open a fresh job record", "Read the JD and identify signals for role, language and employment type.", "agent", "bootstrap")
node("type", "public", 1, "Job type confirmed?", "", None, "bootstrap", decision=True)
node("ask", "public", 1, "Ask and wait for an answer", "Full-time, part-time, working student or internship? Ask even if the posting seems clear.", None, "bootstrap", side=True)
node("enclosures", "public", 2, "Confirm enclosures", "CV is required. Ask for diploma and reference; list only supplied documents. If CV-only, warn and continue.", "snapshot", "enclosures")
node("draft", "public", 3, "Draft CV and cover letter locally", "Choose role-relevant evidence, keep claims factual and use the confirmed job type.", "agent", "layout")
node("audit", "public", 4, "Manifest current for checks?", "", None, "bootstrap", decision=True)
node("update", "public", 4, "Pause remote checks", "Refresh managed kit files and audit again. No score from a stale or missing manifest.", None, "bootstrap", side=True)
node("ats", "public", 5, "ATS: extracted CV + JD", "Return advisory fit, matched terms and suggestions. Add only confirmed skills; rerun ATS if CV changes.", "mcp", "ats-refresh")
node("writing", "public", 6, "Writing checks: selected text", "CV ×1, cover letter ×3. Revise locally; record each required review for the relevant artifact.", "mcp", "checks")
node("prep", "public", 7, "Interview prep requested?", "", None, "interview", decision=True)
node("stories", "public", 8, "Optional interview prep", "Ask for real STAR incidents and role context. Missing evidence → questions only. Review selected prep text ×2.", "agent", "interview")

node("render", "ops", 0, "Render candidate documents", "Open the PDF/HTML. Inspect font, layout, page count, signature, photo and enclosures as applicable.", "snapshot", "layout")
node("visual", "ops", 1, "Visual review passed?", "", None, "layout", decision=True)
node("fix", "ops", 1, "Fix the render locally", "Missing fonts, clipping or bad layout? Correct the source and render again.", None, "layout", side=True)
node("match", "ops", 2, "Current receipts match?", "", None, "sop", decision=True)
node("refresh", "ops", 2, "Refresh affected checks", "Match the final artifact hash. A changed CV needs fresh ATS; rerun stale required writing reviews.", None, "ats-refresh", side=True)
node("save", "ops", 3, "Save the package and receipt", "Keep final CV, cover letter, ATS report and any interview prep in the job’s folder.", "receipt", "sop")
node("again", "ops", 4, "Another application?", "", None, "bootstrap", decision=True)
node("stop", "ops", 4, "Keep this package", "Finish here; the files and private profile remain on-device.", None, "payload", side=True)
node("reuse", "ops", 5, "Job 2, Job 3 and beyond", "Reuse the profile, not the last job’s decisions or receipts. Keep prior packages unchanged.", "files", "bootstrap")
s["entities"].extend(notes)
p["entities"].extend(note_layouts)


def edge(a, b, fact, step=None, label=None, sp=(.5, 1), tp=(.5, 0), **extras):
    key = f"{a}-to-{b}"
    kind = "dependency" if extras.get("waypoints") else "control"
    rel = dict(id=key, source=a, target=b, kind=kind, provenance=facts(fact))
    if label:
        rel["label"] = label
    s["relationships"].append(rel)
    item = dict(semanticId=key, lineClass=kind, labelMode="offset" if label else "none",
                importance="primary" if step else "secondary",
                layout=dict(sourcePort=sp, targetPort=tp, **extras))
    if step:
        item["step"] = step
    if label:
        item["labelPlacement"] = dict(side="right" if sp == (.5, 1) else "above",
                                      offset=15, dx=14 if sp == (1,.5) else 0)
    p["relationships"].append(item)


def fork(a, b, fact, label, back=True):
    edge(a, b, fact, label=label, sp=(1, .5), tp=(0, 47 / 120))
    if back:
        x,y,w,h = positions[a]
        bx,by,bw,bh = positions[b]
        # Return through reserved whitespace immediately below both endpoints.
        edge(b, a, fact, sp=(.5, 1), tp=(1,.76),
             waypoints=[[bx+bw/2,y+144],[x+w+32,y+144],[x+w+32,y+h*.76]])


edge("open","bootstrap","intake",1)
edge("bootstrap","current","bootstrap",2)
fork("current","repair","bootstrap","No · update")
edge("current","strict","intake",label="Yes")
edge("strict","profile","intake",3)
edge("profile","voice","voice",4)
fork("voice","samples","voice","Not yet")
edge("voice","format","voice",label="Enough / declined")
edge("format","ready","layout",5)
edge("ready","jd","bootstrap",6,sp=(1,.4),tp=(0,.35),midX=811)
edge("jd","type","bootstrap",7)
fork("type","ask","bootstrap","No · wait")
edge("type","enclosures","bootstrap",label="Yes · record")
edge("enclosures","draft","enclosures",8)
edge("draft","audit","bootstrap",9)
fork("audit","update","bootstrap","No · repair")
edge("audit","ats","checks",label="Yes")
edge("ats","writing","checks",10)
edge("writing","prep","interview",11)
edge("prep","stories","interview",label="Yes")
edge("prep","render","interview",label="Skip",sp=(1,.5),tp=(0,.32),midX=1584)
edge("stories","render","interview",12,sp=(1,.5),tp=(0,.58),midX=1615)
edge("render","visual","layout",13)
fork("visual","fix","layout","No · fix")
edge("visual","match","sop",label="Yes")
fork("match","refresh","sop","No · recheck")
edge("match","save","sop",label="Yes")
edge("save","again","bootstrap",14)
fork("again","stop","payload","No",back=False)
edge("again","reuse","bootstrap",label="Yes")
edge("reuse","jd","bootstrap",sp=(1,.4),tp=(.5,0),
     waypoints=[[2310,1163.6],[2310,158],[1003,158]])

for n in base.joinpath("assets").rglob("*"):
    if n.is_file():
        target = out / n.relative_to(base)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(n,target)
manifest = read("assets/asset_manifest.json")
used = {n["assetRef"] for n in p["entities"] if "assetRef" in n}
manifest["assets"] = [dict(a,state="Synced") for a in manifest["assets"] if a["key"] in used]
write("assets/asset_manifest.json",manifest)
write("diagram_model.json",model)
lock = read("diagram_lock.json")
lock["canvas"] = p["canvas"]
lock["sourceHash"] = hashlib.sha256(json.dumps(source, sort_keys=True, ensure_ascii=False,
                                               separators=(",",":")).encode()).hexdigest()
lock["decisions"]["layoutRationale"] = "Three phased panels preserve the infrastructure look; side pockets isolate decision branches."
write("diagram_lock.json",lock)
