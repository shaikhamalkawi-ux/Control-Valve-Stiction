"""Build the standalone English research application. No external dependencies or network.
The root engine and benchmark workbooks are reused without modification. The only engine
change is exposing the two existing fitting functions to the additional paired-record UI.
"""
from pathlib import Path
import base64,csv,json,argparse
ROOT=Path(__file__).resolve().parent
WEB=ROOT/'web'

def require_replace(text,old,new):
    if text.count(old)!=1:raise ValueError(f'Build anchor missing or duplicated: {old[:100]}')
    return text.replace(old,new,1)

def build():
    s=(WEB/'base_app_shell.html').read_text(encoding='utf-8')
    engine=(ROOT.parent/'engine.js').read_text(encoding='utf-8')
    engine=require_replace(engine,'return {parse,synthetic,analyze,split,names,labels};','return {parse,synthetic,analyze,split,names,labels,fuzzy,conventional};')
    s=require_replace(s,'@@ENGINE@@',engine)
    for token,name in [('@@EXAMPLE_XLSX@@','valve_example.xlsx'),('@@TEMPLATE_XLSX@@','valve_data_template.xlsx')]:
        s=require_replace(s,token,base64.b64encode((ROOT.parent/name).read_bytes()).decode('ascii'))
    # Keep the browser title, heading, and English UI translation identical to the paper title.
    s=require_replace(s,'<title>Valve Stiction Reconstruction Lab</title>','<title>Offline Reconstruction of Control-Valve Stiction Hysteresis: Fuzzy and Conventional Methods and Cross-Valve Transfer Limits</title>')
    s=require_replace(s,'<h1 data-i18n="title">Valve Stiction Reconstruction Lab</h1>','<h1 data-i18n="title">Offline Reconstruction of Control-Valve Stiction Hysteresis: Fuzzy and Conventional Methods and Cross-Valve Transfer Limits</h1>')
    s=require_replace(s,'"title":"Valve Stiction Reconstruction Lab"','"title":"Offline Reconstruction of Control-Valve Stiction Hysteresis: Fuzzy and Conventional Methods and Cross-Valve Transfer Limits"')
    css='''
    :root{--navy:#153247;--accent:#087c83;--bg:#f4f7fa;--muted:#465c6a;--line:#d6e2e8}
    header{padding-top:24px;padding-bottom:22px}header h1{max-width:760px}main{margin-top:16px}nav.modes{display:flex;gap:8px;flex-wrap:wrap;padding:8px 0 5px}nav.modes button{flex:1 1 210px;min-height:48px;text-align:center;border-color:#a7bac6;background:#fff}nav.modes button[aria-pressed=true]{color:white;background:var(--navy);border-color:var(--navy)}.introcard{margin:8px 0 14px;background:#fff;border:1px solid var(--line);border-radius:10px;padding:12px 16px}.introcard p{margin:0;color:#465c6a}.check{display:flex;align-items:start;gap:10px;margin:14px 0;font-weight:500}.check input{width:18px;height:18px;flex:none;margin-top:4px}.buttonlink{display:inline-block;border:1px solid var(--navy);border-radius:6px;padding:9px 14px;text-decoration:none;color:var(--navy);font-weight:600}.kpi strong{font-size:20px}.table-wrap{max-height:590px;overflow:auto}th{position:sticky;top:0;background:#f5f8fa;z-index:1}#archiveTable th{white-space:normal;min-width:115px}#archiveTable tbody tr:first-child{background:transparent}#pairRows tr:first-child{background:transparent}output{display:block;font-weight:700;font-size:21px;padding:7px 0}.field small{display:block;overflow-wrap:anywhere}.grid input[type=number]{width:100%}#pressureRun{margin-top:10px}#archiveSearch{margin-bottom:12px}.download-note{font-size:13px;color:var(--muted)}.example-preview{font-variant-numeric:tabular-nums;font-size:13px;margin-top:12px}.example-preview table{min-width:0;max-width:480px}.example-preview th,.example-preview td{padding:4px 8px;text-align:right}.plot svg{max-height:380px}.mode-caption{color:var(--muted);font-size:13px;margin:0 0 6px}@media print{nav.modes,.introcard,#pairPanel>section:first-child,button,input,select,label,details,.buttonlink{display:none!important}.table-wrap{max-height:none;overflow:visible}th{position:static}section{break-inside:auto}header{padding:8px}}
    '''
    s=require_replace(s,'</style>',css+'\n</style>')
    s=require_replace(s,'<main>','''<main><nav class="modes" aria-label="Research tools"><button data-mode="compare" aria-pressed="true">1. Compare nine models</button><button data-mode="pair" aria-pressed="false">2. Compare two records</button><button data-mode="proof" aria-pressed="false">3. Explore mathematical limits</button><button data-mode="evidence" aria-pressed="false">4. View research evidence</button></nav><div class="introcard"><p><b>Start here:</b> Run the built-in example, or download the Excel example and blank template. No account, server, Python installation or internet connection is needed for local analysis.</p></div><div id="comparePanel">''')
    s=require_replace(s,'<footer>Research demonstration v1.1', '''</div>\n'''+(WEB/'research_sections.html').read_text(encoding='utf-8')+'''<footer>Standalone research demonstration v2.0''')
    s=require_replace(s,'<a href="https://github.com/shaikhamalkawi-ux/Control-Valve-Stiction">Source code and instructions</a>.','<a href="https://github.com/shaikhamalkawi-ux/Control-Valve-Stiction/tree/main/Ghassan_Malkawi">Source code and instructions (online)</a>.')
    s=s.replace('Blue: observed samples; orange: held-out estimates.','Teal: observed samples; orange: held-out estimates.')
    s=s.replace('stroke="#778b99"','stroke="#263d4b" stroke-width="1.6"').replace('stroke="#176d78" stroke-width="2"','stroke="#176d78" stroke-width="2.5"').replace('fill="#526674"','fill="#263d4b"').replace('font-size="10"','font-size="11"')
    s=s.replace('browser v1.1','browser v2.0')
    s=s.replace('Open this HTML file, try the example or load your measurements, then compare nine models.','Compare nine models, evaluate aligned records, explore mathematical limits, and inspect archived research results.')
    s=s.replace('First visit? Click “Try the example”. To use your own data, download the Excel template, fill it in, and select the saved file below.','First visit? Click “Try the example” to load and analyze a simulated record. To use your own data, download the Excel template, fill it in, and select the saved file below.')
    s=s.replace('Download Excel example','Download filled Excel example').replace('Download Excel template','Download blank Excel template')
    # More direct file feedback, and prevent stale concurrent reads from replacing the latest selection.
    s=require_replace(s,"$('file').onchange=async()=>{let file=$('file').files[0];if(!file)return;try{", "let fileTicket=0;\n$('file').onchange=async()=>{let file=$('file').files[0],ticket=++fileTicket;if(!file)return;reset();data=null;$('run').disabled=true;status('Reading file…');try{")
    s=require_replace(s,"setData(a,`${file.name} (user-supplied; fault not independently verified)`)}catch(e){fail(e)}};", "if(ticket!==fileTicket)return;setData(a,`${file.name} (user-supplied; fault not independently verified)`)}catch(e){if(ticket===fileTicket)fail(e)}};")
    s=s.replace("$('demo').onclick=()=>{sim(true);$('run').click()};$('generate').onclick=()=>sim();", "$('demo').onclick=()=>{fileTicket++;$('file').value='';sim(true);$('run').click()};$('generate').onclick=()=>{fileTicket++;$('file').value='';sim();};")
    s=s.replace("$('usepaste').onclick=()=>{try{setData", "$('usepaste').onclick=()=>{fileTicket++;$('file').value='';try{setData")
    # Keep a compact preview of numeric inputs, without adding markup containing user-provided strings.
    s=require_replace(s,'<div id="preview" aria-live="polite"></div></section>','<div id="preview" aria-live="polite"></div><div id="dataPreview" class="example-preview"></div></section>')
    s=require_replace(s,"$('run').disabled=false;status(tr('ready'))}","$('run').disabled=false;status(tr('ready'));showDataPreview(a)}")
    s=require_replace(s,"function fail(e){reset();data=null;", "function showDataPreview(a){const box=$('dataPreview');box.replaceChildren();const label=document.createElement('p');label.textContent='First 5 input rows';box.append(label);const table=document.createElement('table'),thead=document.createElement('thead'),tbody=document.createElement('tbody'),tr0=document.createElement('tr');['Time','OP','MV'].forEach(v=>{const th=document.createElement('th');th.textContent=v;tr0.append(th)});thead.append(tr0);for(const r of a.slice(0,5)){let tr=document.createElement('tr');r.forEach(x=>cell(tr,Number(x).toPrecision(7)));tbody.append(tr)}table.append(thead,tbody);box.append(table)}\nfunction fail(e){reset();data=null;$('dataPreview').replaceChildren();")
    # The historical UI has bottom initialization before the new extension scripts; no external assets.
    evidence=ROOT/'evidence'
    datasets=[
        ('transfer_scores_160.csv','Measured V1 cross-valve transfer scores','Archived 160 scores, including 144 matched-model comparisons and 16 descriptive controls; not new browser fits.'),
        ('shared_output_floors.csv','Exact common-output bounds (V1)','Equal-weight common-output RMSE floor on the stated recorded grids.'),
        ('directed_triangle_144.csv','Directed transfer bounds','Archived source fit and target RMSE, with retrospective triangle bounds.'),
        ('v4_path_information_limits.csv','Phase-only information limits (V4)','12 recorded cycles from one graphite valve; local phase diameter and half-diameter.'),
        ('v4_model_summary.csv','V4 model summaries','Archived held-cycle summaries; source record coverage limits generalization.'),
        ('dense_calibration_scenario_32_group_winners.csv','Calibration scenario winners','Four scenario groups. The alternative sensor-scale hypotheses are not validated calibration.'),
        ('dense_calibration_scenario_288_model_scores.csv','Calibration scenario model scores','All 288 archived model scores for hypothetical scale scenarios.'),
        ('weight_guard_diagnostic.csv','Gaussian weight normalization','132 fixed-coefficient comparisons; the alternative normalization is evaluation-only.'),
        ('simulated_operating_condition_scores.csv','Simulated operating conditions','Generated-law scenarios, not additional physical experiments.'),
    ]
    tables=[]
    for filename,label,description in datasets:
        tables.append(dict(filename=filename,label=label,description=description,csv=(evidence/filename).read_bytes().decode('utf-8')))
    with (evidence/'nominal_generator.csv').open(newline='') as f:
        rows=list(csv.DictReader(f))[:201]
    nominal=[[float(r[k]) for k in ('t_s','u_controller_pct','x_valve_pct')] for r in rows]
    archive=dict(tables=tables,nominal=nominal,proof=json.loads((evidence/'archived_proof_summary.json').read_text()),guard=json.loads((evidence/'weight_guard_summary.json').read_text()),calibration=json.loads((evidence/'calibration_scenario_qa.json').read_text()))
    serialized=json.dumps(archive,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')
    ui=(WEB/'research_ui.js').read_text(encoding='utf-8')
    ui=require_replace(ui,'@@PAIR_B_XLSX@@',base64.b64encode((WEB/'valve_pair_example_b.xlsx').read_bytes()).decode('ascii'))
    extension='\n<script id="archivedEvidence" type="application/json">'+serialized+'</script>\n<script id="researchEngine">'+(WEB/'research_tools.js').read_text(encoding='utf-8')+'</script>\n<script>'+ui+'</script>\n'
    s=require_replace(s,'</body></html>',extension+'</body></html>')
    if '@@' in s:raise ValueError('Unexpanded build marker')
    return s.encode('utf-8')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');args=p.parse_args();target=ROOT/'index.html';b=build()
    if args.check:
        assert target.read_bytes()==b,'Standalone HTML differs from source build'
        print('Standalone build parity: PASS')
    else:
        target.write_bytes(b);print(f'Built {target.name}: {len(b):,} bytes')
