"""Reproduce the two editable, local release technical traces."""
import hashlib,json,shutil
from pathlib import Path
OUT=Path(__file__).resolve().parents[1]
BASE=OUT.parent/'job-mcp-web'
def read(p):return json.loads(p.read_text())
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
DATA={'review':'''ask|candidate|Request a check|Choose the job package or writing task.
draft|files|Draft on this device|Read CV, job and verified evidence. Show the draft and flag missing facts.
proof|gates|Audit managed files|Build the allowlisted version and structure proof.
select|agent|Select the packet|Writing: excerpt and mode. ATS: CV text and current JD. Attach the safe manifest.
trim|files|Minimize the text|Apply size and sensitive-section checks. Review remaining names and details.
grant|gates|Check workspace grant|Check workspace, allowed tool, same endpoint and the 30-day expiry.
preview|candidate|Resolve permission|A valid grant covers managed sends. Otherwise preview fields, destination and operation.
send|agent|Authorize transmission|SEND once or ALLOW WORKSPACE enables a new grantless send; Enter keeps it local.
call|mcp|POST /mcp · tools/call|Route ATS fit, writing feedback or revision. Never send photos or private archives.
check|gates|Verify manifest and review|Reject stale proof. Process selected text transiently with the private checker.
result|receipt|Return feedback|ATS: score, matches and gaps. Writing: issues, risk and revision guidance.
revise|agent|Revise locally|Ask before adding an unconfirmed skill or story. Keep local sources on the device.
record|receipt|Record the current review|Bind the local evidence to the edited text; a changed document needs current review.
loops|gates|Meet the document rule|CV: 1 review. Letter: 3 distinct rounds. Interview: 2. General text: 1–3 as chosen.
ready|candidate|Report what is ready|Check output, visual evidence and local receipts. ATS is advisory, never a hiring verdict.''',
'bootstrap':'''open|candidate|Open a private folder|Choose a dedicated project and give the setup request to the local agent.
guide|agent|Read the setup guide|GET /agent-setup.md. Configure only this MCP; keep existing client settings.
allow|candidate|Confirm client access|Use native permission controls. Reload only if required by the client.
discover|mcp|Discover callable tools|Use supported discovery or initialize + tools/list. Check service identity via /health.
scope|files|Verify writable scope|Check the selected root before local writes. MCP cannot grant filesystem permission.
kit|agent|Request complete bootstrap|Call get_complete_bootstrap. Partial Markdown templates are not a complete kit.
contract|mcp|Receive the install contract|Public service returns installer, archive URL, SHA-256 and expected kit version.
verify|gates|Verify the checksum|Fetch the complete public archive and compare its digest before installing.
install|kit|Scaffold on the device|Install only in the approved root. Preserve user files and locally modified content.
strict|gates|Run local SOP preflight|Inspect managed scripts, templates and fonts. Record local state and managed hashes.
manifest|files|Build the safe manifest|Whitelist structure, kit version and managed hashes only. Exclude document contents.
approve|candidate|Authorize managed audit|Use applicable workspace permission or preview the audit and ask before sending.
audit|mcp|POST /mcp · tools/call|audit_workspace_manifest compares the safe manifest with public kit expectations.
current|receipt|Check returned status|Only workspace_current proves readiness. Installation alone is not enough.
intake|candidate|Begin candidate intake|Ask for CV or confirmed facts. Each new JD gets an employment-type question.'''}
BR={'trim':'Size or sensitivity limit|Stop before sending; narrow the selection.','preview':'Decline or revoke|Continue locally. No remote review or score.','check':'Missing or stale proof|No score. Repair locally and repeat audit.','record':'No valid receipt|An error is not evidence. Retry or keep draft.','ready':'Evidence missing|Explain which release check remains open.',
'discover':'Tools unavailable|Fix endpoint or client config and retry.','scope':'No writable folder|Stop and select an authorized root.','verify':'Digest mismatch|Do not install. Obtain a fresh public archive.','approve':'Audit declined|No remote confirmation; do not claim readiness.','current':'Managed drift|Preserve originals, repair, then repeat audit.'}
def build(key):
    p=OUT/key;base=BASE/key
    if not (p/'assets').exists():shutil.copytree(base/'assets',p/'assets')
    mf=read(base/'assets/asset_manifest.json')
    for a in mf['assets']:a['state']='Embedded'
    write(p/'assets/asset_manifest.json',mf)
    m=read(base/'diagram_model.json');s,v=m['semantics'],m['presentation']
    title=('Selected-text review · from local draft to release' if key=='review' else 'Complete bootstrap · from empty folder to verified kit')
    route={'family':'behavior','profile':'sequence'}
    m['metadata'].update(title=title,subtitle='Follow 1–14 down, up, then down. Dashed branches show a stop or a recovery.',viewIntent='sequence',route=route)
    groups=(['Prepare on the device','Permission and remote review','Revise and verify locally'] if key=='review' else ['Connect the client','Retrieve and install the kit','Audit before intake'])
    s.update(groups=[],entities=[],relationships=[]);v.update(theme='microsoft-reference',visualArchetype='provider-neutral-reference',layoutStrategy='hybrid-grid',groups=[],entities=[],relationships=[],canvas={'width':2280,'height':1410,'background':'#FFFFFF'})
    src=read(base/'source_model.json');src['facts'][0]['claim']=title
    ref=[dict(factId='flow',confidence='confirmed')]
    for i,g in enumerate(groups):
        bid='column-'+str(i);s['groups'].append(dict(id=bid,label=f'0{i+1} · '+g,kind='boundary',provenance=ref))
        v['groups'].append(dict(semanticId=bid,presentation='phase-column',order=i,weight=1))
    last=None
    for i,line in enumerate(DATA[key].splitlines()):
        ident,icon,label,cap=line.split('|'); col=i//5;row=4-i%5 if col==1 else i%5
        x=91+col*731;y=211+row*224
        localref=[dict(factId=ident,confidence='confirmed')]
        evidence=src['facts'][0]['evidence']
        src['facts'].append(dict(id=ident,claim=cap,confidence='confirmed',evidence=evidence))
        def node(name,lab,desc,glyph,x,y,w,h):
            s['entities'].append(dict(id=name,label=lab,caption=desc,kind='person' if glyph=='candidate' else 'service',provenance=localref))
            v['entities'].append(dict(semanticId=name,boundary='column-'+str(col),presentation='service-icon',assetRef='jobmcp-'+glyph,importance='primary',layout=dict(x=x,y=y,width=w,height=h)))
        def edge(id,a,b,sp,tp,order,step=None):
            s['relationships'].append(dict(id=id,source=a,target=b,kind='control',provenance=localref))
            e=dict(semanticId=id,lineClass='control' if step else 'optional',labelMode='none',importance='primary' if step else 'secondary',layout=dict(order=order,sourcePort=sp,targetPort=tp))
            if step:e['step']=step
            v['relationships'].append(e)
        node(ident,label,cap,icon,x,y,288,120)
        if last:
            ports=([1,.5],[0,.5]) if i%5==0 else (([.5,0],[.5,1]) if col==1 else ([.5,1],[.5,0]))
            edge('step-'+str(i),last,ident,*ports,i,i)
        if ident in BR:
            lab,desc=BR[ident].split('|');side=ident+'-stop';offset=102 if i in (4,9) else 0
            node(side,lab,desc,'receipt',x+393,y+offset,215,119)
            edge('branch-'+ident,ident,side,[1,1 if offset else 59.5/120],[0,.5],i+1)
        last=ident
    v['canvas']['height']=1620
    s['groups'].append(dict(id='foundation',label='Safety boundaries that apply throughout',kind='foundation',provenance=ref))
    v['groups'].append(dict(semanticId='foundation',presentation='foundation-band',order=9))
    foot=[('Originals stay local','CV files, photos, signatures, drafts and private notes stay in the candidate folder.'),('Separate authority','The client controls file access. Job MCP cannot read the device or grant permission.'),('Aggregate counts only','Public usage reports count completed checks, not people. Page views and setup are excluded.')]
    for i,(l,c) in enumerate(foot):
        id='rule-'+str(i);s['entities'].append(dict(id=id,label=l,caption=c,kind='control',provenance=ref));v['entities'].append(dict(semanticId=id,boundary='foundation',presentation='note',importance='support',layout=dict(width=550,order=i+1)))
    write(p/'source_model.json',src);write(p/'diagram_model.json',m)
    lock=read(base/'diagram_lock.json');lock.update(canvas=v['canvas'],viewIntent='sequence',route=route,sourceHash=hashlib.sha256(json.dumps(src,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest());lock['decisions'].update(viewIntent='sequence',notation='sequence',layoutRationale='Three vertical stages snake across the canvas, preserving chronological order without long return rails. Each optional stop has a separate side pocket.')
    lock.update(theme=v['theme'],visualArchetype=v['visualArchetype']);lock['decisions'].update(visualArchetype=v['visualArchetype'],layoutStrategy=v['layoutStrategy'])
    write(p/'diagram_lock.json',lock)
if __name__=='__main__':
    for key in DATA: build(key)
