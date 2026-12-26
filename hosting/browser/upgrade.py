"""Patch the pinned canvas-75 build before bundling. Keep original artwork and resolution."""
def upgrade(change,src,web,html):
 change('character-voice.js',[
  ('Object.entries({',"""Object.entries({
 ...Object.fromEntries(voiceConfig.poses.filter(p=>p.audio_url).map(p=>['match:'+p.id,{url:p.audio_url,text:p.speech}])),"""),
  ("const promise=this.fetchBuffer(CHARACTER_CUES[key].url)","const url=CHARACTER_CUES[key].url;if(this.buffers.has(url))return this.buffers.get(url);const promise=this.fetchBuffer(url)"),
  ('this.buffers.delete(key)','this.buffers.delete(url)'),
  ('this.buffers.set(key,promise);','this.buffers.set(url,promise);return promise;'),
  ('if(!this.buffers.has(key)){','{'),
  ('  return this.buffers.get(key);',''),
  ("if(this.context.state==='suspended')","if(['suspended','interrupted'].includes(this.context.state))"),
  ("'palmOut','paint']","'palmOut','paint',...Object.keys(CHARACTER_CUES).filter(k=>k.startsWith('match:'))]"),
  ("else this.unlock();","else if(this.context)this.unlock();"),
 ],"import {config as voiceConfig} from './parameters.js';\n")
 change('app.js',[
  (('  function unlockAudioContext(', '  function setBurstAudioStatus('),"""
  async function unlockAudioContext(silent=true){
    if(appState.muted)return;
    const player=window.naiwaCharacterVoice;
    if(!player)return;
    appState.audioUnlocked=await player.unlock();
    updateSoundUi();
    if(!silent)showToast(appState.audioUnlocked?'奶蛙原声已开启':'请再次点按开启声音','info',1800);
  }
  function stopCurrentAudio(){
    const player=window.naiwaCharacterVoice;
    if(player?.status.key?.startsWith('match:'))player.stop();
  }
  """),
  (('  function playEventAudio(event)', '  function extractModelSummary('),"""
  function playEventAudio(event){
    if(appState.muted){setBurstAudioStatus('已静音 · 点右上角扬声器开启');return;}
    if(!event.audio_url)return setBurstAudioStatus('这款暂时没有配音');
    const player=window.naiwaCharacterVoice;
    if(!player)return;
    // Match takes priority over intro speech. The same unlocked audio context
    // handles both and a new summon naturally cancels an older match.
    player.play('match:'+event.pose_id);
  }
  window.addEventListener('naiwa:character-voice',({detail:d})=>{
    if(!d.key?.startsWith('match:'))return;
    if(d.error){
      setBurstAudioStatus('点「试听原声」重新开启声音');
      appState.audioUnlocked=false;
      dom.audioUnlockPill.classList.toggle('hidden',appState.muted);
    }else setBurstAudioStatus(d.phase==='playing'?'正在播放奶蛙原声':d.phase==='ended'?'原声播放完成':'正在准备原声…');
  });
  """),
  ("window.addEventListener('naiwa:character-voice',({detail})=>{if(detail?.active)stopCurrentAudio();});",""),
  ('    // 游戏开始 / 停止超大主控按钮',"""
    const testVoice=document.getElementById('nw-listen');
    document.getElementById('nw-draw').onclick=()=>document.getElementById('air-paint-toggle').click();
    testVoice.onclick=async()=>{
      if(appState.muted){appState.muted=false;saveMutedPref(false);updateSoundUi();}
      const player=window.naiwaCharacterVoice;
      if(!player)return;
      testVoice.textContent='准备中…';
      const ok=await player.play('match:09_heart');
      testVoice.textContent=ok?'正在试听':'点此重试';
      setTimeout(()=>{testVoice.textContent='试听原声';},2300);
    };
    // 游戏开始 / 停止超大主控按钮"""),
 ])
 change('soul-ring.js',[
  ('this.metadata=metadata;',"""metadata={...metadata,video:'/assets/effects/ring-planes-78.mp4'};
    this.metadata=metadata;"""),
  ('  maskFor(packet){',"""  frame(){
    return ringFrame(this.video,this.metadata.width,this.metadata.height);
  }
  maskFor(packet){"""),
  ('let source=this.dissolve.source(this.video,progress);',"""const frame=this.frame();
    if(!frame){for(const c of this.canvases)c.hidden=true;return;}
    let source=this.dissolve.source(frame,progress);"""),
  ('this.video.currentTime=0;',"""const startAt=Math.min(this.metadata.redReadyMs??3550,(now-this.clockStart)*(this.metadata.playbackRate??1))/1000;
      this.video.currentTime=startAt;"""),
  ("this.video.preload='auto';this.video.src=metadata.video;", "this.video.preload='auto';"),
  ("this.video.load();","""// Share the full-resolution clip between body and palm. Avoid two
    // independent range streams competing when the game first opens.
    if(!SoulRing.media)SoulRing.media=new Map();
    if(!SoulRing.media.has(metadata.video))SoulRing.media.set(metadata.video,
      fetch(metadata.video).then(r=>{if(!r.ok)throw Error();return r.blob()})
        .then(blob=>URL.createObjectURL(blob)).catch(()=>metadata.video));
    SoulRing.media.get(metadata.video).then(url=>{this.video.src=url;this.video.load();});"""),
  ("if(!active){","if(!active){this.clockStart=null;"),
  ("if(this.ready&&!this.started){","""this.clockStart??=now;
    if(this.ready&&!this.started){"""),
  ("const mediaElapsed=this.video.currentTime*1000,redReady=this.metadata.redReadyMs??3550;","""const redReady=this.metadata.redReadyMs??3550;
    const expected=(now-this.clockStart)*(this.metadata.playbackRate??1);
    // Keep the media clock while smooth. Limit a stalled decoder to 120ms drift.
    const mediaElapsed=Math.max(this.video.currentTime*1000,expected-120);"""),
  ('    const ratio=Math.min(dpr,1.5);',"""    if(phase.ringOpacity<=.001||!this.ready||this.error||this.video.readyState<2){
      for(const c of this.canvases)if(!c.hidden)c.hidden=true;
      return;
    }
    const ratio=Math.min(dpr,1.5);""")
 ])
 change('soul-ring.js',[],"import {ringFrame} from './ring-frame.js';\n")
 change('palm-stage.js',[
  ("const source=this.ring.dissolve.source(this.ring.video,phase.dissolve);","""const frame=this.ring.frame();
    if(!frame){this.ringMesh.visible=this.ringGlow.visible=false;return true;}
    // The red ring rotates in 3D on a still frame. Reuse its uploaded texture.
    const refresh=phase.dissolve>0||!this.ring.video.paused||this.ring.video.seeking||this.stillTime!==this.ring.video.currentTime;
    if(refresh){
    this.stillTime=this.ring.video.paused&&!this.ring.video.seeking&&!phase.dissolve?this.ring.video.currentTime:null;
    const source=this.ring.dissolve.source(frame,phase.dissolve);"""),
  ('this.ringTexture.needsUpdate=true;', 'this.ringTexture.needsUpdate=true;\n    }'),
 ])
 change('armor-stage.js',[
  ("const sequenceActive=requested&&Boolean(ringEffect?.ready)&&!ringEffect?.error;","const sequenceActive=requested&&Boolean(sequence);"),
  ('    resize();',"""    resize();
    // Prepare shader programs before a first summon. Never wait on this for input.
    renderer.compileAsync?.(scene,camera).catch(()=>{});"""),
  ('if(summonState.ringOpacity>.001)avatarMask=avatarOcclusion.capture(renderer,scene,camera,summonEffect);',"""if(summonState.ringOpacity>.001&&ringEffect.ready&&!ringEffect.error){
      if(preview||avatarOcclusion.frame!==packet?.receivedAt||!avatarOcclusion.last){
        avatarOcclusion.frame=packet?.receivedAt;
        avatarOcclusion.last=avatarOcclusion.capture(renderer,scene,camera,summonEffect);
      }
      avatarMask=avatarOcclusion.last;
    }else avatarOcclusion.last=null;
    // A fully transparent body has already supplied its mask. Do not draw it twice.
    if(appearance?.solid===0)avatar.visible=false;"""),
  ('if(renderer){if(active||palmVisible)renderer.render(scene,camera);else renderer.clear();}',"""if(renderer){
    if(avatar?.visible||summonEffect?.points.visible||palmVisible)renderer.render(scene,camera);
    else if(active||renderer.didDraw)renderer.clear();
    renderer.didDraw=active||!!palmVisible;
  }
  if(!render.lastInfo||now-render.lastInfo>=200){
    render.lastInfo=now;"""),
  ('  requestAnimationFrame(render);\n}', '  }\n  requestAnimationFrame(render);\n}'),
 ])
 change('skin-samples.js',[
  ('  for(let k=0;k<indices.length;k++){','  const r=[0,0,0,0],d=[0,0,0,0];\n  for(let k=0;k<indices.length;k++){'),
  ('anchor=real[skinIndex.array[i*4]],r=[0,0,0,0],d=[0,0,0,0];','anchor=real[skinIndex.array[i*4]];r.fill(0);d.fill(0);'),
  ('anchor.reduce((sum,v,a)=>sum+v*b[a],0)','(anchor[0]*b[0]+anchor[1]*b[1]+anchor[2]*b[2]+anchor[3]*b[3])'),
  ('Math.hypot(...r)','Math.hypot(r[0],r[1],r[2],r[3])'),
  ('rotation.set(...r)','rotation.set(r[0],r[1],r[2],r[3])')
 ])
 change('ring-dissolve.js',[
  ('    this.reset();',"""    this.tiles=[];
    for(let y=0;y<height;y+=8)for(let x=0;x<width;x+=8)this.tiles.push([tileRank(x/8,y/8),x,y]);
    this.tiles.sort((a,b)=>a[0]-b[0]);
    this.reset();"""),
  (('    for(let y=0;y<this.height;y+=8)','    ctx.fill();'),"""    for(const tile of this.tiles){if(tile[0]>=progress)break;ctx.rect(tile[1],tile[2],8,8);}
""")
 ])
 marker='<div class="air-paint-controls"'
 action_start=html.index('<span id="armor-actions"')
 actions=html[action_start:html.index('</span>',action_start)+7]
 html=html.replace(actions,'').replace(marker,actions+(src/'guide.html').read_text()+marker)
 html=html.replace('<div class="armor-controls"','<details class="nw-settings"><summary>摄像头设置与识别检查</summary><div class="armor-controls"')
 html=html.replace('<!-- 舞台底部轻量提示条 -->','</details><!-- 舞台底部轻量提示条 -->')
 return html.replace('local76','local78')
