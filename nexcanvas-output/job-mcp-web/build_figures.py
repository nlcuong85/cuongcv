"""Rebuild editable public workflow figures from the repo's original role glyphs.

Run here, then run nexcanvas generate on each figure and visually review renders.
Approved-design facts describe the implementation target, not a deployment claim.
"""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
REF = OUT.parent / 'job-mcp-user-journey/reference-style'
FIGURES = {
    'start': ('Your first workspace', 'Start with one folder you control.', 'Open a folder', 'Choose an empty, writable job folder.', 'Folder approved?', 'Choose another folder', 'The agent cannot grant itself access.', 'Install the complete kit', 'Check the archive, then audit the installation.', 'agent', 'kit', 84),
    'package': ('One application package', 'The job description starts the conversation.', 'Bring the job description', 'Confirm the employment type for this job.', 'Facts confirmed?', 'Ask for the missing fact', 'Keep the draft local; never fill a gap by guessing.', 'Draft the package', 'Review the CV once and the letter three times.', 'candidate', 'files', 80),
    'ats': ('Compare a CV with a job', 'A match score is advice, not a hiring decision.', 'Select two texts', 'Preview the current CV text and job description.', 'Send permitted?', 'Keep the draft', 'No remote score is recorded.', 'Compare requirements', 'Return matches and gaps. Confirm new skills locally.', 'files', 'mcp', 72),
    'interview': ('Prepare interview answers', 'Start with a real incident, not a script.', 'Offer interview prep', 'The candidate may skip without blocking the package.', 'Prepare answers?', 'Skip preparation', 'Continue with the CV and cover letter.', 'Build a story bank', 'Ask for missing facts. Review selected answers twice.', 'candidate', 'agent', 80),
    'privacy': ('What leaves your folder?', 'The original files stay with the candidate.', 'Preview the excerpt', 'Read the exact selection, purpose and destination.', 'Send permitted?', 'Continue locally', 'No content-bearing tool call is sent.', 'Review selected text', 'Feedback returns to the agent; files remain local.', 'files', 'mcp', 33),
    'bootstrap': ('Bootstrap and ownership', 'The user controls the folder; the service supplies the kit.', 'Connect and get the kit', 'POST /mcp: discover tools and get the kit. Verify the checksum locally.', 'Audit current?', 'Repair managed files', 'Preserve local files. Re-audit only with permission.', 'Begin local intake', 'Ask for the role and evidence in the approved folder.', 'kit', 'agent', 84),
    'review': ('Review and approval', 'The content call is separate from local drafting.', 'Preview the request', 'Preview first; later checks may use a valid workspace grant.', 'Send permitted?', 'Keep text local', 'No send unless separately approved or a workspace grant applies.', 'Call the checker', 'Return feedback; count a completed check, not its text.', 'agent', 'mcp', 76),
}

def load(p):
    return json.loads(p.read_text())

def put(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')

# Shared palette and symbols; independent topology for each reading task.
# Coordinates denote the reviewed public export, not the semantic model.
COMPOSITIONS = {
    'start': (480, 'compact-pipeline', [
        ('choose', '1 · Open a folder', 'Pick an empty folder you control.', 'candidate', 48, 172),
        ('allow', '2 · Approve setup', 'The agent cannot grant itself access.', 'gates', 380, 172),
        ('install', '3 · Install the kit', 'Download and verify the archive.', 'kit', 712, 172),
        ('audit', '4 · Verify the setup', 'Setup is complete after the kit passes audit.', 'receipt', 1044, 172),
    ], [('choose','allow'), ('allow','install'), ('install','audit')]),
    'package': (610, 'hybrid-grid', [
        ('brief','Read the job post','Confirm the employment type.', 'candidate', 97, 245),
        ('evidence','Choose real evidence','Ask about missing facts.', 'files', 443, 245),
        ('cv','CV','One writing review; ATS is advisory.', 'receipt', 1060, 125),
        ('cover','Cover letter','Three writing reviews.', 'receipt', 1060, 385),
    ], [('brief','evidence'),('evidence','cv','Tailor', 'R1','L'),('evidence','cover','Write','R2','L')]),
    'ats': (610, 'hybrid-grid', [
        ('cv','Selected CV text','Use the current version.', 'files', 64, 125),
        ('jd','Job description','Select the role requirements.', 'files', 64, 385),
        ('compare','Compare requirements','Send both excerpts only if permitted.', 'mcp', 563, 255),
        ('result','Matches and gaps','Confirm missing skills before adding them.', 'candidate', 1064, 255),
    ], [('cv','compare','','R','L1'),('jd','compare','','R','L2'),('compare','result','Advisory score')]),
    'interview': (650, 'hybrid-grid', [
        ('offer','Offer interview prep','The candidate can skip it.', 'candidate', 75, 155),
        ('skip','Skip for now','The application still goes ahead.', 'files', 75, 415),
        ('stories','Collect real incidents','Ask for a story if evidence is missing.', 'files', 570, 155),
        ('practice','Review selected answers','Two reviews; keep unsupported answers open.', 'agent', 1065, 155),
        ('rehearse','Practise the answer','Include “Who are you outside work?”', 'candidate', 1065, 415)
    ], [('offer','skip','Optional','B','T'),('offer','stories','Opt in'),('stories','practice'),('practice','rehearse','','B','T')]),
    'privacy': (580, 'hybrid-grid', [
        ('originals','Original files','CV, photo, notes and drafts stay on the device.', 'files', 70, 145),
        ('excerpt','Selected excerpts','Remove contact and sensitive details.', 'agent', 411, 340),
        ('allow','Sending permitted?', '', None, 747, 340),
        ('review','Remote review','Feedback comes back; originals do not travel.', 'mcp', 1090, 340),
    ], [('originals','excerpt','','B','L'),('excerpt','allow'),('allow','review')]),
    'bootstrap': (600, 'hybrid-grid', [
        ('client','Local agent','Start from a folder the user approved.', 'agent', 63, 147),
        ('server','Job MCP','Discover and request the complete kit.', 'mcp', 1090, 147),
        ('install','Local installer','Verify checksum and unpack managed files.', 'kit', 610, 375),
        ('audit','Workspace audit','Preserve user files; fix managed drift.', 'receipt', 63, 375),
    ], [('client','server','POST /mcp'),('server','install','','B','R'),('install','audit','Audit after install','L','R')]),
    'review': (640, 'hybrid-grid', [
        ('first','First request','Preview the excerpt, tool and destination.', 'candidate', 70, 165),
        ('allow','Permission valid?', '', None, 480, 165),
        ('check','Send selected text','Call the requested checker.', 'mcp', 1060, 165),
        ('stop','Keep it local','Declined, expired or out of scope.', 'files', 480, 425),
        ('next','Later jobs and rounds','Reuse the workspace grant only while valid.', 'agent', 1060, 425),
    ], [('first','allow','','R','L1'),('allow','check','Allowed','R1','L'),('allow','stop','No','B','T'),('check','next','Feedback','B','T'),('next','allow','','L','R2',[(915,481),(915,228.4)])]),
}

def build(key, parts):
    title, sub, start, s1, decision, stop, s2, proceed, s3, icon1, icon2, line = parts
    proj = OUT / key
    proj.mkdir(exist_ok=True)
    if not (proj/'assets').exists():
        shutil.copytree(REF/'assets', proj/'assets')
    manifest = load(REF/'assets/asset_manifest.json')
    for asset in manifest['assets']:
        asset['state'] = 'Embedded'
    put(proj/'assets/asset_manifest.json', manifest)
    rev = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    fact = {'factId':'flow','confidence':'confirmed'}
    source = {'schemaVersion':'2.0','status':'confirmed','sources':[
        {'id':'repo','type':'repository','location':'.','snapshot':rev,'repository':{'remote':'https://github.com/nlcuong85/cuongcv.git','revision':rev,'dirty':True,'capturedAt':'2026-12-06T00:00:00Z'}},
        {'id':'brief','type':'conversation','location':'Approved Job MCP privacy and web overhaul design, sections 4–6','snapshot':'2026-12-06'}],
        'facts':[{'id':'flow','claim':sub,'confidence':'confirmed','evidence':[{'sourceId':'repo','path':'experimental/application-package-mcp/README.md','startLine':line,'endLine':line},{'sourceId':'brief','label':'Approved selection-preview and decision behavior'}]}],
        'assumptions':[],'exclusions':['Hosting and operator internals.']}
    source['facts'][0]['evidence'][1]['path']='Approved Job MCP privacy and web overhaul design, sections 4–6'
    put(proj/'source_model.json',source)
    m = load(REF/'diagram_model.json')
    m['metadata'].update(title=title, subtitle=sub if key!='start' else 'Start with one folder you control. The local agent verifies the kit before asking for your CV.')
    s,p=m['semantics'],m['presentation']
    height, strategy, nodes, edges = COMPOSITIONS[key]
    s['groups'], p['groups'] = [], []
    s['entities']=[]; p['entities']=[]
    for index,(ident,label,cap,icon,x,y) in enumerate(nodes):
        kind = 'actor' if index == 0 or icon == 'candidate' else 'task' if icon else 'decision'
        note = cap + (' This completes the step.' if index == len(nodes)-1 and 'complete' not in cap else '')
        s['entities'].append({'id':ident,'label':label,'caption':cap,'kind':kind,'description':note,'provenance':[fact]})
        n={'semanticId':ident,'importance':'primary','presentation':'service-icon' if icon else 'shape','layout':{'x':x,'y':y,'width':260,'height':125}}
        if icon: n['assetRef']='jobmcp-'+icon
        p['entities'].append(n)
    s['relationships']=[];p['relationships']=[]
    ports = {'R':[1,.5],'R1':[1,.25],'R2':[1,.75],'L':[0,.5],'L1':[0,.25],'L2':[0,.75],'T':[.5,0],'B':[.5,1]}
    for idx,(a,b,*options) in enumerate(edges,1):
        opts = [*options, *['','R','L',[]][len(options):]]
        verb, src, dst, bends = opts
        i=a+'-'+b
        kind = 'deny' if b in ('stop','skip') else 'response' if b in ('next','install') and a in ('check','server') else 'control'
        s['relationships'].append({'id':i,'source':a,'target':b,'kind':kind,'label':verb or 'Continue','provenance':[fact]})
        edge = {'semanticId':i,'lineClass':kind,'labelMode':'offset' if verb else 'none','importance':'primary','layout':{'sourcePort':ports[src],'targetPort':ports[dst]}}
        if verb: edge['labelPlacement']={'side':'right' if src in ('T','B') else 'above','offset':25}
        if bends: edge['layout']['waypoints']=bends
        p['relationships'].append(edge)
    p.update(canvas={'width':1440,'height':height,'background':'#FFFFFF'},layoutStrategy=strategy,legend=[],theme='technical-editorial',visualArchetype='technical-editorial')
    put(proj/'diagram_model.json',m)
    lock=load(REF/'diagram_lock.json')
    lock.update(canvas=p['canvas'],theme=p['theme'],visualArchetype=p['visualArchetype'],sourceHash=hashlib.sha256(json.dumps(source,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest())
    lock['decisions']['visualArchetype']=p['visualArchetype']
    lock['decisions']['layoutStrategy']=strategy
    lock['decisions']['layoutRationale']={
        'start':'A compact numbered pipeline is easier to scan than approval branches for first-time setup.',
        'package':'A split is useful because CV and letter have different review requirements.',
        'ats':'Two distinct inputs converge before one advisory result.',
        'interview':'Keep the optional exit away from the story and rehearsal stages.',
        'privacy':'Place originals above and away from the outgoing excerpt path.',
        'bootstrap':'The far-end service replies on a different row from the request.',
        'review':'The return path from later work goes to the same permission gate, not to the first prompt.',
    }[key]
    put(proj/'diagram_lock.json',lock)

if __name__ == '__main__':
    for name, spec in FIGURES.items():
        build(name, spec)
