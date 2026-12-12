from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import json,math,re,hashlib,csv,zipfile
ROOT=Path(__file__).resolve().parents[2]
P=ROOT/'Ghassan_Malkawi/index.html'
OUT=ROOT/'Ghassan_Malkawi'/'outputs'/'browser_qa';OUT.mkdir(parents=True,exist_ok=True)
results=[]
def check(name,cond):
    assert cond,name
    results.append(name);print('PASS',name,flush=True)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    ctx=browser.new_context(viewport={'width':1280,'height':1000},accept_downloads=True,offline=True)
    page=ctx.new_page();errors=[];requests=[];page.on('pageerror',lambda e: errors.append(str(e)));page.on('request',lambda r:requests.append(r.url))
    page.set_content(P.read_text(encoding='utf-8'),wait_until='load');page.wait_for_selector('#dataPreview table');check('Standalone HTML runs offline with English interface',page.locator('html').get_attribute('lang')=='en' and not re.search('[\u0600-\u06ff]',page.locator('body').inner_text()))
    page.screenshot(path=str(OUT/'01_start.png'),full_page=True)
    page.click('#demo');page.wait_for_selector('#results:not([hidden])',timeout=30000);check('One-click demo returns nine models',page.locator('#rows tr').count()==9 and '9/9' in page.locator('#status').inner_text());page.screenshot(path=str(OUT/'02_compare.png'),full_page=True)
    for button,filename,source in [('excelExample','valve_example.xlsx',ROOT/'valve_example.xlsx'),('excelTemplate','valve_data_template.xlsx',ROOT/'valve_data_template.xlsx')]:
        with page.expect_download() as d:page.click('#'+button)
        dl=d.value;dst=OUT/filename;dl.save_as(dst);check('Download '+filename+' exact bytes',dst.read_bytes()==source.read_bytes() and zipfile.ZipFile(dst).testzip() is None)
    page.set_input_files('#file',str(OUT/'valve_example.xlsx'));expect(page.locator('#preview')).to_contain_text('201',timeout=10000);expect(page.locator('#preview')).to_contain_text('valve_example.xlsx');page.click('#run');page.wait_for_selector('#results:not([hidden])',timeout=30000);check('Downloaded filled Excel example imports and runs',page.locator('#rows tr').count()==9 and '9/9' in page.locator('#status').inner_text())
    with page.expect_download() as d:page.click('#metrics')
    d.value.save_as(OUT/'comparison.csv');check('Nine comparison scores export',len(list(csv.DictReader((OUT/'comparison.csv').open())))==9)
    page.set_input_files('#file',str(OUT/'valve_data_template.xlsx'));expect(page.locator('#run')).to_be_disabled();expect(page.locator('#status')).to_have_class('status error');check('Empty template rejected with usable error',True)
    page.click('[data-mode=pair]');page.click('#pairDemo');page.wait_for_selector('#pairResults:not([hidden])',timeout=30000);check('Paired example fits all nine models in both directions',page.locator('#pairRows tr').count()==18 and '18/18' in page.locator('#pairStatus').inner_text());
    a=page.evaluate('pairResult');check('Shared-output bound equals half record RMSE',abs(a['floor']-a['d']/2)<1e-12 and a['d']>0);check('All 18 directed RMSE inequalities satisfied',all(x['status']=='OK' and x['directed_lower']-1e-9<=x['target_rmse']<=x['directed_upper']+1e-9 for x in a['rows']));page.screenshot(path=str(OUT/'03_pair.png'),full_page=True)
    with page.expect_download() as d:page.click('#pairExampleB')
    d.value.save_as(OUT/'valve_pair_example_b.xlsx');check('Second filled Excel download exact bytes',(OUT/'valve_pair_example_b.xlsx').read_bytes()==(ROOT/'Ghassan_Malkawi/web/valve_pair_example_b.xlsx').read_bytes())
    page.set_input_files('#pairFileA',str(OUT/'valve_example.xlsx'));expect(page.locator('#pairNameA')).to_contain_text('201 rows');page.set_input_files('#pairFileB',str(OUT/'valve_pair_example_b.xlsx'));expect(page.locator('#pairNameB')).to_contain_text('201 rows');page.check('#pairConfirm');page.click('#pairRun');page.wait_for_selector('#pairResults:not([hidden])',timeout=30000);check('Downloaded Excel pair round trips and runs', '18/18' in page.locator('#pairStatus').inner_text());
    z=page.evaluate('pairResult');check('Paired Excel example matches built-in result',abs(z['d']-a['d'])<1e-10)
    with page.expect_download() as d:page.click('#pairDownload')
    d.value.save_as(OUT/'pair.csv');check('Paired export contains 18 rows',len(list(csv.DictReader((OUT/'pair.csv').open())))==18)
    bad=OUT/'bad_alignment.csv';r=page.evaluate('ValveLab.synthetic()');r[1][1]+=1;bad.write_text('Time,OP,MV\n'+'\n'.join(','.join(map(str,x)) for x in r));page.set_input_files('#pairFileB',str(bad));expect(page.locator('#pairNameB')).to_contain_text('201 rows');page.check('#pairConfirm');page.click('#pairRun');expect(page.locator('#pairStatus')).to_contain_text('Alignment HOLD');check('Mismatched command is held, not silently aligned',page.locator('#pairResults').is_hidden())
    page.click('[data-mode=proof]');page.click('#sjInside');v=page.evaluate('sjResult');check('S/J midpoint reproduces nominal sequence',v['sameState'] and v['maxDifference']<1e-10 and abs(v['maxProbeDifference']-.99)<1e-10);page.screenshot(path=str(OUT/'04_proof.png'),full_page=True)
    page.click('#sjOutside');v=page.evaluate('sjResult');check('Outside S/J interval changes nominal trajectory',v['maxDifference']>1e-3 and not v['sameState']);page.click('#pressureRun');check('Pressure example recurrence evaluates correctly','93.000000, 87.700000' in page.locator('#pressureOut').inner_text());page.click('[data-mode=evidence]');check('Embedded archive table has 160 rows',page.locator('#archiveTable tbody tr').count()==160)
    page.select_option('#archiveSelect','2');check('Directed bound archive has 144 rows',page.locator('#archiveTable tbody tr').count()==144);page.fill('#archiveSearch','ANFIS9');check('Archive search filters rows',0<page.locator('#archiveTable tbody tr').count()<144)
    with page.expect_download() as d:page.click('#archiveDownload')
    d.value.save_as(OUT/'archived_bounds.csv');check('Archived download is byte-identical', (OUT/'archived_bounds.csv').read_bytes()==(ROOT/'Ghassan_Malkawi/evidence/directed_triangle_144.csv').read_bytes());page.screenshot(path=str(OUT/'05_evidence.png'),full_page=True)
    check('No uncaught JavaScript errors',not errors);check('No network requests while operating offline',not [x for x in requests if x.startswith(('https:','http:'))]);
    page.set_viewport_size({'width':390,'height':844});page.click('[data-mode=compare]');page.screenshot(path=str(OUT/'06_mobile.png'),full_page=True);check('Mobile page has no document horizontal overflow',page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
    browser.close()
(OUT/'BROWSER_QA.json').write_text(json.dumps({'status':'PASS','tested':results,'browser':'Chromium headless, exact HTML content loaded offline (file URL blocked by environment policy)','network_requests':[]},indent=2)+'\n')
print('TOTAL',len(results),flush=True)
