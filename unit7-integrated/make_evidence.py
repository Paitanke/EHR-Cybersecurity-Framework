from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import json, textwrap, re
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path(__file__).parent; ev=root/'evidence'
font_path='/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'
bold_path='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def render(name,title,lines,size=24):
    lines=lines.splitlines() if isinstance(lines,str) else lines
    f=ImageFont.truetype(font_path,size); b=ImageFont.truetype(bold_path,size+3)
    width=max(1000,max([int(f.getlength(x)) for x in lines])+64)
    h=68+(size+11)*len(lines)+28
    im=Image.new('RGB',(width,h),'#1b2632');d=ImageDraw.Draw(im)
    d.rectangle((0,0,width,54),fill='#30475b');d.text((20,10),title,font=b,fill='#ffffff')
    for i,x in enumerate(lines):
        color='#b4efca' if x.startswith('PASS') or '... ok' in x or x=='OK' else '#edf3f6'
        d.text((26,70+i*(size+11)),x,font=f,fill=color)
    im.save(ev/name)
def excerpt(file,start,end,name,title):
    lines=(root/file).read_text().splitlines()
    i=next(i for i,l in enumerate(lines) if start in l)
    j=next((j for j in range(i+1,len(lines)) if end in lines[j]),len(lines))
    shown=[]
    for n in range(i,j):
        parts=textwrap.wrap(lines[n],width=91,replace_whitespace=False,drop_whitespace=False,break_long_words=True,break_on_hyphens=False) or ['']
        shown.extend([f'{n+1:>3}  {parts[0]}']+['     '+x for x in parts[1:]])
    render(name,title,shown,21)
excerpt('core.py','    @staticmethod','    def log(self','code_auth.png','core.py | password verification')
excerpt('core.py','    def read','__never__','code_policy.png','core.py | default-deny, SQL and audit')
excerpt('app.py','def read_resource','@app.post("/api/logout")','code_api.png','app.py | session identity to repository')
excerpt('app.py','def identity','@app.middleware','code_session.png','app.py | session validation')
excerpt('static/index.html','async function request','function showStatus','code_fetch.png','static/index.html | HTTP linkage')
excerpt('seed.py','def seed','if __name__','code_seed.png','seed.py | fictional data initialisation')
# Markup is shown as an excerpt of actual HTTP-served page, reflowed at tags, not browser rendering.
html=(ev/'served_home.html').read_text()
part=html[html.index('<div class="notice"'):html.index('<script>')].replace('><','>\n<')
lines=[]
for line in part.splitlines():
    lines.extend(textwrap.wrap(line,width=88,break_long_words=False,break_on_hyphens=False) or [''])
render('code_ui.png','Served HTML | markup review (reflowed)',lines[:24],21)
data=json.loads((ev/'api_examples.json').read_text())
def show(indices,name,title):
    lines=[]
    for i in indices:
        r=data[i]
        lines += [f'{r["method"]} {r["path"]}  -> HTTP {r["status"]}']
        body=r['body']
        if r['case'].startswith('Audit includes'):
            lines+=['  '+json.dumps(x,separators=(', ',': ')) for x in body['rows'][:6]]
            lines+=['  [first six audit rows shown; full JSON in evidence]']
        elif 'rows' in body:
            lines+=['  '+json.dumps(x) for x in body['rows']]
        else:lines+=['  '+json.dumps(body)]
        lines+=['']
    render(name,title,lines,21)
show([1,2,3,4,7,8],'output_clinician.png','Actual HTTP responses | clinician workflow')
show([9,10,11],'output_admin.png','Actual HTTP responses | administrator workflow')
render('test_log.png','Actual log | nine core unit tests',(ev/'unit.log').read_text(),22)
render('evaluation.png','Actual log | integration and benchmark',(ev/'evaluation.log').read_text(),19)
m=json.loads((ev/'metrics.json').read_text())
fig,axes=plt.subplots(1,2,figsize=(9,3.1),layout='constrained')
for ax,k,label in zip(axes,['login','records'],['Login (n=20)','Record read (n=150)']):
    v=[m[k]['median_ms'],m[k]['p95_ms']]
    bars=ax.barh(['Median','95th percentile'],v,color=['#167c80','#254e70'])
    ax.invert_yaxis();ax.set_title(label,fontsize=12,fontweight='bold');ax.set_xlabel('Round-trip latency (ms)')
    ax.set_xlim(0,max(v)*1.34);ax.bar_label(bars,labels=[f'{x:.2f} ms' for x in v],padding=4,fontsize=10)
    ax.spines[['top','right','left']].set_visible(False);ax.grid(axis='x',alpha=.2)
fig.savefig(ev/'latency_chart.png',dpi=180,bbox_inches='tight');plt.close(fig)
