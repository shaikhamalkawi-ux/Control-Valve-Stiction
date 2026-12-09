"""Build the standalone HTML from readable source and the two bundled Excel files.
Usage: python build_app.py. Python standard library only; no network access.
"""
from pathlib import Path
import base64
ROOT=Path(__file__).resolve().parent
html=(ROOT/'app_shell.html').read_text(encoding='utf-8')
html=html.replace('@@ENGINE@@',(ROOT/'engine.js').read_text(encoding='utf-8'))
for token,name in [('@@EXAMPLE_XLSX@@','valve_example.xlsx'),('@@TEMPLATE_XLSX@@','valve_data_template.xlsx')]:
    html=html.replace(token,base64.b64encode((ROOT/name).read_bytes()).decode('ascii'))
(ROOT/'index.html').write_text(html,encoding='utf-8')
print('Built standalone index.html')
