import {Rules} from './rules.js';
import {model,config} from './parameters.js';

const poses=new Map(config.poses.map(p=>[p.id,p]));
const rules=new Rules(model,config.recognition);
const gallery=[],pity=new Map();
let phase='stopped',goAt=0,session=0,notify=()=>{},previous=-Infinity;
function game(){
 return {phase,active:phase==='running',countdown_left:phase==='countdown'?Math.max(0,(goAt-performance.now())/1000):0};
}
function publish(msg={}){
 notify({game:game(),mode:'infer',has_model:true,armor_trigger:'prayer-v10',...msg});
}
export function attach(fn){notify=fn;publish();}
function remember(url,id){
 const item={url,filename:'奶蛙-'+id+'-'+Date.now()+'.png',created_at:new Date().toISOString()};
 gallery.unshift(item);
 if(gallery.length>24){const old=gallery.pop();if(old.url.startsWith('blob:'))URL.revokeObjectURL(old.url);}
 return item;
}
async function poster(pose,confidence){
 const v=document.getElementById('live-camera');
 const frame=document.createElement('canvas');frame.width=1280;frame.height=680;
 const ctx=frame.getContext('2d'),accent=pose.color,ink='#0f172a',white='#f8fafc';
 const rect=(x,y,w,h,r,fill,stroke)=>{
  ctx.beginPath();ctx.roundRect(x,y,w,h,r);
  if(fill){ctx.fillStyle=fill;ctx.fill();}
  if(stroke){ctx.lineWidth=3;ctx.strokeStyle=stroke;ctx.stroke();}
 };
 const text=(s,x,y,size,color,max=1100,align='left')=>{
  ctx.fillStyle=color;ctx.font='bold '+size+'px system-ui,sans-serif';ctx.textAlign=align;ctx.textBaseline='middle';ctx.fillText(s,x,y,max);
 };
 const bg=ctx.createLinearGradient(0,0,1280,680);bg.addColorStop(0,ink);bg.addColorStop(1,'#30283c');
 rect(0,0,1280,680,0,bg);rect(10,10,1260,660,24,null,accent);
 if(pose.is_hidden){rect(5,5,1270,670,26,null,'#f472b6');rect(15,15,1250,650,22,null,'#38bdf8');}
 rect(32,22,14,34,6,accent);
 text(pose.is_hidden?'★ SSR 隐藏款降临 · 奶蛙家人同框认证 ★':'奶蛙家人鉴定 · 同框认证海报',60,39,26,white);
 text(new Date().toLocaleString(),1040,39,18,'#94a3b8',300,'right');rect(1060,22,185,34,17,accent);
 text('匹配度 '+(confidence*100).toFixed(1)+'%',1152,39,20,ink,170,'center');
 function panel(img,x,mirror){
  ctx.save();rect(x,74,582,444,22,'#fcfbf7');ctx.clip();
  if(img){
   const w=img.videoWidth||img.naturalWidth,h=img.videoHeight||img.naturalHeight;
   const s=mirror?Math.max(582/w,444/h):Math.min(582/w,444/h);
   ctx.translate(x+291,296);if(mirror)ctx.scale(-1,1);
   ctx.drawImage(img,-w*s/2,-h*s/2,w*s,h*s);
  }else text('奶蛙奇妙世界',x+291,296,32,ink,500,'center');
  ctx.restore();rect(x,74,582,444,22,null,mirror?'#64748b':accent);
  rect(x+14,88,112,30,15,mirror?ink:accent);
  text(mirror?'实拍定格':'认证奶蛙',x+70,103,16,mirror?white:ink,96,'center');
 }
 // Freeze the trigger frame before any asynchronous work.
 panel(v.readyState>=2&&v.videoWidth?v:null,34,true);
 const img=new Image();img.src=pose.image_url;
 if(!img.complete)await img.decode();
 panel(img.naturalWidth?img:null,664,false);
 rect(610,266,60,60,30,accent,ink);text('SYNC',640,296,18,ink,56,'center');
 rect(34,536,1212,118,20,'#1e293b','#475569');rect(48,554,10,82,5,accent);
 text(pose.name,78,572,36,white,340);text(pose.subtitle||'',425,575,20,accent,590);
 text('「'+pose.speech+'」',78,622,22,white,930);
 text(Math.round(confidence*100)+'%',1145,580,44,accent,164,'center');text('动作同步率',1145,624,16,white,164,'center');
 const blob=await new Promise(resolve=>frame.toBlob(resolve,'image/png'));
 return blob?URL.createObjectURL(blob):'';
}
async function match(id,confidence,preview=false){
 const current=session;
 let pose=poses.get(id),rolled_from='',pity_triggered=false;
 if(!pose)return;
 const hidden=pose.hidden_variant;
 if(!preview&&hidden){
  const count=(pity.get(id)||0)+1;
  pity_triggered=!!hidden.pity_after&&count>=hidden.pity_after;
  if(pity_triggered||Math.random()<hidden.probability){rolled_from=id;pose=poses.get(hidden.pose_id);pity.set(id,0);}
  else pity.set(id,count);
 }
 let url='';
 try{url=await poster(pose,confidence);}catch(e){console.warn('合照暂不可用',e.message);}
 if(current!==session){if(url)URL.revokeObjectURL(url);return;}
 if(url)remember(url,pose.id);
 return {...pose,pose_id:pose.id,capture_url:url,confidence,rolled_from,pity_triggered};
}
export function update(cam,data){
 const t=performance.now()/1000;
 if(phase==='countdown'&&t*1000>=goAt)phase='running';
 if(t-previous>.4){rules.clear();rules.since=null;rules.separated=null;}
 previous=t;
 const msg=rules.frame(cam,data,t,phase==='running');
 publish(msg);
 if(msg.state==='TRIGGERED')match(msg.candidate,msg.confidence).then(event=>{
  if(event)window.dispatchEvent(new CustomEvent('naiwa:match',{detail:event}));
 });
}
export function disconnected(){session++;rules.reset();publish();}
export async function localApi(url,options={}){
 switch(url){
 case '/api/config':return {...config,game:game()};
 case '/api/captures':return gallery.slice();
 case '/api/game/start':
  session++;rules.reset();phase='countdown';goAt=performance.now()+3000;publish();return {game:game()};
 case '/api/game/stop':
  phase='stopped';disconnected();return {game:game()};
 case '/api/armor/release':rules.release(performance.now()/1000);publish();return {};
 case '/api/interaction/mode':disconnected();return {};
 case '/api/drawing/capture':
 case '/api/armor/capture':
 case '/api/captures/save_certificate':{
   const src=JSON.parse(options.body).data_url;
   if(!src.startsWith('data:image/png;base64,'))throw Error('无法保存图片');
   if(url==='/api/drawing/capture')return {filename:'奶蛙画布-'+Date.now()+'.png',url:src};
   const blob=await (await fetch(src)).blob();
   return remember(URL.createObjectURL(blob),url.includes('armor')?'武魂':'证书');
 }
 default:
  if(url.startsWith('/api/preview/'))return {event:await match(decodeURIComponent(url.split('/').pop()),.99,true)};
  throw Error('此功能仅支持开发版');
 }
}
export async function localResponse(url,opts){
 const result=await localApi(url,opts);return {ok:true,json:async()=>result};
}
