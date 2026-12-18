import argparse,json,re,time,zipfile,webbrowser,base64
from pathlib import Path
from datetime import datetime
from playwright.sync_api import sync_playwright
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parent
BANK=set(json.loads((ROOT/'excluded_urls.local.json').read_text())) if (ROOT/'excluded_urls.local.json').exists() else set()
COOKIE=re.compile(r'^(reject all(?: cookies)?|decline all|only necessary(?: cookies)?|necessary cookies only|continue without accepting|rechazar todas(?: las cookies)?|solo necesarias|recusar tudo|rejeitar tudo|tout refuser|alle ablehnen)$',re.I)
JS=r'''(sel)=>{const visible=e=>{let r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'&&Number(s.opacity)>0&&!e.closest('[hidden]')};window.__qaIds??=new WeakMap();window.__qaNext??=0;const uid=e=>{if(!window.__qaIds.has(e))window.__qaIds.set(e,++window.__qaNext);return window.__qaIds.get(e)};let nodes=[...document.querySelectorAll(sel||'[role=status],[role=alert],[aria-live],.toast,.notification,.snackbar,.alert,.message,output,p,span,div')];return nodes.filter(e=>visible(e)&&(e.innerText||e.value||'').trim()&&(e.innerText||e.value||'').trim().length<350&&(sel||(/saved|success|copied|clipboard|error|failed|added|removed|updated|completed|warning|sent|result|total|guardado|copiado|correctamente|eliminado|enviado/i.test(e.innerText)&&!Array.from(e.children).some(c=>c.innerText?.trim()===e.innerText.trim())))).slice(0,250).map(e=>{let path=e.id?'#'+CSS.escape(e.id):null;if(!path){let a=[],n=e;while(n&&n!==document.body){a.unshift(n.localName+':nth-child('+([...n.parentElement.children].indexOf(n)+1)+')');n=n.parentElement}path='body>'+a.join('>')}let live=null;for(let n=e;n;n=n.parentElement){let ar=n.getAttribute('aria-live'),role=n.getAttribute('role');if(ar!==null||['status','alert','log'].includes(role)){live={id:uid(n),role,live:ar||({status:'polite',alert:'assertive',log:'polite'}[role]),html:n.outerHTML.slice(0,1600)};break}}let r=e.getBoundingClientRect();return {text:(e.innerText||e.value||'').trim(),opacity:Number(getComputedStyle(e).opacity),target:path,html:e.outerHTML.slice(0,4000),value:e.value??null,live,hidden:!!e.closest('[aria-hidden=true],[inert]'),focused:e.contains(document.activeElement),box:{x:r.x,y:r.y,w:r.width,h:r.height}}})}'''
def cookies(page):
 log=[]
 for frame in page.frames:
  try:
   for b in frame.get_by_role('button',name=COOKIE).all():
    if b.is_visible() and b.evaluate("e=>/cookie|consent|privacy|privacidad/i.test(e.parentElement.parentElement.innerText)"):
     log.append(b.inner_text());b.click(timeout=2000);break
  except Exception:pass
 return log

def run(browser,case,out,i,video):
 folder=out/f'P{i:02d}';folder.mkdir();data={'case':case,'results':[]};ctx=None;page=None
 try:
  kwargs={'viewport':{'width':1440,'height':1000}}
  if video:kwargs['record_video_dir']=str(folder/'raw_video')
  ctx=browser.new_context(**kwargs);page=ctx.new_page();url=(ROOT/case['fixture']).as_uri() if case.get('fixture') else case['url'];data['url']=url
  if url in BANK:raise ValueError('URL del banco excluida')
  r=None
  if case.get('fixture'):page.set_content((ROOT/case['fixture']).read_text())
  else:r=page.goto(url,wait_until='domcontentloaded',timeout=25000)
  if r and r.status>=400:raise ValueError(f'HTTP {r.status}')
  page.wait_for_timeout(800);data['cookies']=cookies(page)
  if case.get('manual') or not case.get('approved_demo'):raise ValueError('Revisión manual: acción no autorizada para automatización')
  if not case.get('fixture') and not case.get('selector') and not case.get('button_text'):raise ValueError('Se requiere control específico autorizado')
  data['sequence']=[]
  for step in case.get('setup',[]):
   ctl=page.locator(step['selector']) if 'selector' in step else page.get_by_text(step['text'],exact=True).and_(page.locator('button,input[type=button],[role=button]'))
   if ctl.count()!=1:raise ValueError('Paso ambiguo o ausente: '+str(step))
   if step.get('type')=='fill':ctl.fill(step['value'],timeout=4000)
   else:ctl.click(timeout=4000)
   data['sequence'].append(step);page.wait_for_timeout(150)
  if case.get('setup_radio'):page.locator(case['setup_radio']).check(timeout=4000)
  loc=page.locator(case['selector']) if case.get('selector') else page.get_by_role('button',name=case['button_text'],exact=True)
  if loc.count()!=1:raise ValueError('Control ausente o ambiguo; especificar selector único')
  loc.scroll_into_view_if_needed();loc.click(trial=True,timeout=4000);data['control']={'text':loc.inner_text(),'html':loc.evaluate('e=>e.outerHTML'),'setup':data['sequence']};before=page.evaluate(JS,case.get('message_selector'));data['before']=before
  live_before=page.evaluate("()=>[...document.querySelectorAll('[aria-live],[role=status],[role=alert],[role=log]')].map(e=>{if(!window.__qaIds.has(e))window.__qaIds.set(e,++window.__qaNext);return window.__qaIds.get(e)})")
  page.screenshot(path=str(folder/'before.png'));oldurl=page.url
  loc.click(timeout=5000);seen=set((x['target'],x['text']) for x in before)
  for n in range(int(case.get("polls",40))):
   if page.url!=oldurl:data['navigation']=True;break
   for m in page.evaluate(JS,case.get('message_selector')):
    key=(m['target'],m['text'])
    if key in seen:
     existing=next((x for x in data['results'] if (x['target'],x['text'])==key),None)
     if existing and m['opacity']>existing.get('capture_opacity',0)+0.15 and existing.get('evidence'):
      try:
       path=out/existing['evidence'];page.screenshot(path=str(path),timeout=3000);im=Image.open(path);b=m['box'];ImageDraw.Draw(im).rectangle((max(0,b['x']-3),max(0,b['y']-3),min(im.width-1,b['x']+b['w']+3),min(im.height-1,b['y']+b['h']+3)),outline='red',width=4);im.save(path);existing['capture_opacity']=m['opacity']
      except Exception:pass
     continue
    seen.add(key);m['live_preexisting']=bool(m['live'] and m['live']['id'] in live_before);m['classification']='Revisar foco o contenido oculto' if m['focused'] or m['hidden'] else (('Región live preexistente: verificar anuncio' if m['live_preexisting'] else 'Candidato: región live nueva; verificar anuncio') if m['live'] and m['live']['live']!='off' else 'Candidato: sin región live activa identificada');m['decision']='pending';m['nvda']='pending';m['comment']='';data['results'].append(m)
    path=folder/f'G{len(data["results"]):02d}_highlight.png'
    try:
     page.screenshot(path=str(path),timeout=3000);im=Image.open(path);b=m['box'];ImageDraw.Draw(im).rectangle((max(0,b['x']-3),max(0,b['y']-3),min(im.width-1,b['x']+b['w']+3),min(im.height-1,b['y']+b['h']+3)),outline='red',width=4);im.save(path);m['evidence']=str(path.relative_to(out));m['capture_opacity']=m['opacity']
    except Exception as e:m['evidence_error']=str(e)
   page.wait_for_timeout(100)
  if not data['results']:data['note']='Sin mensaje detectado; no equivale a cumplimiento.';page.screenshot(path=str(folder/'diagnostic.png'));data['diagnostic']=f'P{i:02d}/diagnostic.png'
 except Exception as e:
  data['error']=str(e)
  if page:
   try:page.screenshot(path=str(folder/'diagnostic.png'),timeout=3000);data['diagnostic']=f'P{i:02d}/diagnostic.png'
   except Exception:pass
 finally:
  if ctx:
   v=page.video if page else None;ctx.close()
   if v:
    try:v.save_as(str(folder/'interaction.webm'));v.delete();data['video']=f'P{i:02d}/interaction.webm'
    except Exception as e:data['video_error']=str(e)
 return data

def main():
 p=argparse.ArgumentParser();p.add_argument('--config',default='cases.json');p.add_argument('--no-video',action='store_true');p.add_argument('--no-open',action='store_true');p.add_argument('--headed',action='store_true');p.add_argument('--chromium-path');p.add_argument('--ticket',type=int,default=1430);a=p.parse_args();cases=json.loads(Path(a.config).read_text());stamp=datetime.now().strftime('%Y%m%d_%H%M%S');out=ROOT/'results'/stamp;out.mkdir(parents=True,exist_ok=True);data={'version':'0.3.0','ticket':a.ticket,'run':stamp,'pages':[]}
 with sync_playwright() as pw:
  browser=pw.chromium.launch(headless=not a.headed,executable_path=a.chromium_path)
  for i,c in enumerate(cases,1):
   print(c['name'],flush=True)
   try:d=run(browser,c,out,i,not a.no_video)
   except Exception as e:d={'case':c,'error':str(e),'results':[]}
   data['pages'].append(d)
  browser.close()
 for pg in data['pages']:
  for m in pg['results']:
   if m.get('evidence'):
    m['evidence_base64']=base64.b64encode((out/m['evidence']).read_bytes()).decode('ascii')
 (out/'scan.json').write_text(json.dumps(data,ensure_ascii=False,indent=2));(out/'review.html').write_text((ROOT/'review.html').read_text().replace('/*DATA*/null',json.dumps(data,ensure_ascii=False).replace('<','\\u003c'),1));z=out.with_suffix('.zip')
 with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as f:
  for file in out.rglob('*'):
   if file.is_file():f.write(file, file.relative_to(out))
 print(z)
 if not a.no_open:webbrowser.open((out/'review.html').as_uri())
if __name__=='__main__':main()
