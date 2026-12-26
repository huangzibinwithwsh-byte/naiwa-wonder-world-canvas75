"""Build the browser-only trial from the exact release archive."""
import re,sys,subprocess,zipfile,tempfile,shutil
from pathlib import Path
src=Path(__file__).resolve().parent
parts,site=map(Path,sys.argv[1:3])
web=site/'static'
web.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryFile() as f:
 for part in sorted(parts.glob('game.part*')):
  with part.open('rb') as stream:shutil.copyfileobj(stream,f)
 with zipfile.ZipFile(f) as z:
  for path in z.namelist():
   p=Path(path)
   if '..' in p.parts or p.name.startswith('.') or path.endswith('/'):continue
   if path.startswith('assets/') and p.suffix.lower() in ('.png','.jpg','.jpeg','.glb','.js','.wasm','.wav','.webp','.task','.mp3','.json','.svg','.ogg','.m4a','.webm','.woff2'):
    z.extract(path,site)
   elif path.startswith('web/') and p.suffix in ('.css','.js'):
    (web/p.name).write_bytes(z.read(path))
  html=z.read('web/index.html').decode()
effects=site/'assets/effects'
# Decode the original VP9 alpha at build time. The renderer uses at most
# 3.55s of intro + 0.95s of particles at 2x speed. Keep a 0.55s guard.
subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-y','-c:v','libvpx-vp9',
 '-i',str(effects/'soul-ring-surround.webm'),'-filter_complex',
 '[0:v]split[fg][m];[fg]format=yuv420p[color];[m]alphaextract,scale=in_range=full:out_range=tv,format=yuv420p[mask];[color][mask]vstack',
 '-t','6.0','-an','-c:v','libx264','-crf','10','-preset','veryfast','-threads','4',
 '-pix_fmt','yuv420p','-movflags','+faststart',str(effects/'ring-planes-78.mp4')],check=True)
for name in ('runtime.js','rules.js','recognition.js','parameters.js','naiwa-76.png','ring-frame.js'):
 shutil.copyfile(src/name,web/name)
def change(file,edits,pre=''):
 path=web/file
 s=path.read_text()
 for a,b in edits:
  if isinstance(a,tuple):
   start=s.index(a[0])
   end=s.index(a[1],start)
   s=s[:start]+b+s[end:]
  else:
   assert a in s,(file,a)
   s=s.replace(a,b)
 path.write_text(pre+s)
change('app.js',[
 (('  async function apiFetch(', '  function updateSoundUi()'), '  const apiFetch=localApi;\n'),
 (('  function connectWebSocket()', '  function handleWsMessage(msg)'), ''),
 ('    connectWebSocket();',"""    window.addEventListener('naiwa:match',e=>handleTriggeredEvent(e.detail));
    attach(handleWsMessage);
    setWsBadge('connected','本机实时识别');
    window.nwStep('game');"""),
 ('if (trimmed.startsWith("/")','if (trimmed.startsWith("blob:"+location.origin+"/") || trimmed.startsWith("/")'),
 ("await import('/static/armor-stage.js?v=canvas-75');",''),
], "import {attach,localApi} from './runtime.js';\n")
app=web/'app.js'
app.write_text(app.read_text().replace('鉴定证书已保存到 captures 文件夹并开始下载！','鉴定证书已加入本页画廊，并开始下载！').replace('captureUrl.split("/").pop() || "naiwa_match.jpg"','"奶蛙合照.png"'))
for name in ('armor-stage.js','air-paint.js','photo-booth.js'):
 change(name,[("fetch('/api/","localResponse('/api/")],"import {localResponse} from './runtime.js';\n")
change('armor-stage.js',[('loadAvatar();requestAnimationFrame(render);',"""
window.addEventListener('nw-ready',()=>{loadAvatar();requestAnimationFrame(render);},{once:true});
window.nwStep('stage');""")])
change('live-camera.js',[
 ("this.worker = new Worker('/static/pose-worker.js?v=canvas-73');","const warmed=window.nwWorker;window.nwWorker=null;this.worker=warmed||new Worker('/static/pose-worker.js?v=local76');"),
 ('this.send(data);','if(this.running&&this.ownership.owns)update(this,packet);'),
 (('  async send(data) {','  segment(enabled) {'),''),
 ("this.worker.postMessage({type: 'init', handsEnabled: true,drawingActive:Boolean(this.drawingActive)});","""if(warmed){
      this.worker.postMessage({type:'drawing-mode',enabled:!!this.drawingActive});
      this.worker.onmessage({data:{type:'ready'}});
    }else this.worker.postMessage({type:'init', lightMode:true,handsEnabled:true,drawingActive:!!this.drawingActive});"""),
 ('await initialized;', "if(await initialized===false)throw Error('识别初始化失败，请重新连接');"),
 ('this.worker?.terminate();','this.worker?.terminate();disconnected();')],"import {update,disconnected} from './runtime.js';\n")
change('pose-worker.js',[
 ("const files=await vision.FilesetResolver.forVisionTasks('/assets/vision');","""
      const read=async(key,file)=>{
        const res=await fetch('/assets/vision/'+file);
        if(!res.ok)throw Error(file);
        const bytes=new Uint8Array(await res.arrayBuffer());
        self.postMessage({type:'loaded',key});
        return bytes;
      };
      const [files,poseData,handData]=await Promise.all([vision.FilesetResolver.forVisionTasks('/assets/vision'),read('body','pose_landmarker_lite.task'),read('hands','hand_landmarker.task')]);"""),
 ("modelAssetPath:'/assets/vision/pose_landmarker_full.task'",'modelAssetBuffer:poseData'),
 ("modelAssetPath:'/assets/vision/hand_landmarker.task'",'modelAssetBuffer:handData'),
 (("self.postMessage({type:'warning',message:'手部","faceDetector=await"),"throw error;\n      }\n      if(!data.lightMode)try {\n        ")])
change('photo-booth.js',[
 ('this.loadSet(this.setId);this.canvas=',"this.states.set(this.setId,{session:new BoothSession({onCountdown:event=>this.onCountdown(event)})});this.canvas="),
 (' loadSet(id){',' loadSet(id,full=true){'),
 ('frame.src=f.src;return frame;', 'return frame;'),
 ('image.src=sheetSource(id);\n  }',"""image.src=sheetSource(id);
  }
  const a=this.assets.get(id);
  if(full&&!a.requested){a.requested=true;boothSet(id).frames.forEach((f,i)=>{a.images[i].src=f.src;});}"""),
 ("if(kind==='sets')this.loadSet(item.key.slice(4));","if(kind==='sets')this.loadSet(item.key.slice(4),false);"),
 ('key=setId+(a?.template?.width||0)',"key=setId+':'+(a?.images[i]?.naturalWidth||0)+':'+(a?.template?.width||0)")])
change('air-paint.js',[
 ("this.celebrationImages.heart.src=", "const warmStickers=()=>{this.celebrationImages.heart.src="),
 ("this.celebration=new DrawingCelebration", "};window.addEventListener('naiwa:drawing',warmStickers,{once:true});this.celebration=new DrawingCelebration"),
 ('this.modeChoice.innerHTML=',"this.prepareChoice=()=>{if(this.modeChoice.childElementCount)return;this.modeChoice.innerHTML="),
 ('this.box.append(this.modeChoice);',"};this.box.append(this.modeChoice);window.addEventListener('naiwa:opening',this.prepareChoice,{once:true});"),
 (' showPlayChoice(){',' showPlayChoice(){this.prepareChoice();')])
change('mode-opening.js',[
 ('src="/assets/openings/paint-', 'data-src="/assets/openings/paint-'),
 ('  viewport.append(this.root);',"""  this.warm=()=>this.root.querySelectorAll('img[data-src]').forEach(img=>{img.fetchPriority='low';img.src=img.dataset.src;delete img.dataset.src;});
  window.addEventListener('naiwa:opening',this.warm,{once:true});
  viewport.append(this.root);"""),
 ('const theme=POSTERS[mode];',"if(mode==='paint')this.warm();const theme=POSTERS[mode];")])
change('character-voice.js',[('for(const key of Object.keys(CHARACTER_CUES))this.buffer(key).catch(()=>{});',"""for(const key of ['pose','spirit','palm','spiritOut','palmOut','paint'])this.buffer(key).catch(()=>{});
    const warm=({detail})=>{if(!detail.active)return;window.removeEventListener('naiwa:drawing',warm);for(const key of Object.keys(CHARACTER_CUES))this.buffer(key).catch(()=>{});};window.addEventListener('naiwa:drawing',warm);""")])
html=html.replace('<body>','<body>\n'+(src/'boot.html').read_text()).replace('/assets/images/02_arms_crossed.jpg','/static/naiwa-76.png')
html=html.replace('</head>',"""<link rel="icon" type="image/png" href="/static/naiwa-76.png">
<link rel="apple-touch-icon" href="/static/naiwa-76.png">
<link rel="preload" as="fetch" crossorigin href="/assets/vision/vision_wasm_internal.wasm">
<style>.brand-logo img{transform:none}.brand-logo{border:0;background:#fff}</style>
</head>""")
html=re.sub(r'<script type="module".+?</script>\s*<script type="module".+?</script>','<script type="module" src="/static/game.js?v=local76"></script>',html)
assert 'game.js?v=local76' in html
from upgrade import upgrade
html=upgrade(change,src,web,html)
change('live-camera.js',[('local76','local78')])
(site/'index.html').write_text(html)
(web/'entry.js').write_text("import './app.js';import './armor-stage.js';")
subprocess.run([sys.argv[3],str(web/'entry.js'),'--bundle','--format=esm','--minify','--outfile='+str(web/'game.js')],check=True)
if '--test' in sys.argv:sys.exit(0)
for path in web.glob('*.js'):
 if path.name not in ('game.js','pose-worker.js'):path.unlink()
