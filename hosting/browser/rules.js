import {handLabel,classify,ok} from './recognition.js';
import {dismissalEvidence} from './prayer-dismiss.js?v=canvas-63';
const core=[0,11,12,13,14,15,16,19,20,23,24,25,26,27,28,31,32];
const inside=q=>q.x>=0&&q.y>=0&&q.x<=1&&q.y<=1;
const d=(a,b,r)=>Math.hypot((a.x-b.x)*r,a.y-b.y);
function praying(p,hands,r){
 const w=Math.abs(p[11].x-p[12].x)*r,c=(p[11].x+p[12].x)/2,y=(p[11].y+p[12].y)/2;
 if(w<.08||![0,11,12].every(i=>inside(p[i])&&p[i].visibility>=(i?.5:.4)))return false;
 const wrists=[p[15],p[16]];
 const upright=hands.filter(h=>{
   if(h.length!==21||!h.every(inside))return false;
   const s=d(h[0],h[9],r);
   if(ok(h,r))return false;
   return s>.012&&h[0].y-h[9].y>=s*.5&&[5,9,13,17].filter(i=>h[i+3].y<h[i].y-s*.35).length>=3;
 });
 const near=upright.filter(h=>Math.abs(h[0].x-c)*r<w*.3&&p[0].y+w*.03<h[0].y&&h[0].y<y+w*.8);
 const check=([a,b])=>{
  const height=(a.y+b.y)/2;
  if(!inside(a)||!inside(b)||Math.abs(a.x-b.x)*r>=w*.28||Math.abs(a.y-b.y)>=w*.18||
     Math.abs((a.x+b.x)/2-c)*r>=w*.22||height<=p[0].y+w*.05||height>=y+w*.75||
     [a,b].some((q,i)=>p[13+i].visibility>.5&&p[13+i].y>=0&&p[13+i].y<=q.y))return false;
  if(hands.length)return upright.some(h=>Math.min(d(h[0],a,r),d(h[0],b,r))<w*.28&&Math.abs((h[8].x+h[12].x+h[16].x+h[20].x)/4-c)*r<w*.24);
  return [19,20,21,22].every(i=>inside(p[i])&&p[i].visibility>.5&&Math.abs(p[i].x-c)*r<w*.24)&&
    [a,b].every((q,i)=>p[19+i].y<q.y-w*.1&&p[21+i].y<q.y-w*.04&&p[19+i].y<p[21+i].y-w*.02);
 };
 return (wrists.every(q=>q.visibility>=.35)&&check(wrists))||
   (near.length===2&&d(near[0][0],near[1][0],r)<w*.28&&check(near.map(h=>h[0])))||
   (near.length===1&&wrists.every(q=>inside(q)&&d(q,near[0][0],r)<w*.4)&&check([near[0][0],near[0][0]]));
}
export class Rules{
 constructor(model,config){this.model=model;this.cfg=config;this.reset();}
 reset(){this.active=false;this.latched=false;this.separated=null;this.lastSeen=-Infinity;this.quiet=0;this.since=null;this.last=-Infinity;this.clear();}
 clear(){this.window=[];this.until=0;this.charge=null;this.miss=null;}
 release(t){this.reset();this.quiet=t+2.8;this.latched=true;}
 armor(p,h,r,t,visible){
  if(visible)this.lastSeen=t;
  else if(t-this.lastSeen>3&&this.active)this.reset();
  const e=dismissalEvidence({landmarks:p,handLandmarks:h},r);
  const match=visible&&(praying(p,h,r)||(this.active&&e.prayer));
  if(!match&&e.separated){
    this.separated??=t;
    if(t-this.separated>=.2)this.latched=false;
  }else this.separated=null;
  if(!match&&(this.latched||t-this.last>(this.active?.26:.18)))this.since=null;
  if(match&&!this.latched){
    this.since??=t;this.last=t;
    if(t-this.since>=(this.active?.45:.6)){
      this.active=!this.active;this.latched=true;this.since=null;
      if(!this.active)this.quiet=t+2.8;
    }
  }
  return {active:this.active,charging:this.since!==null,progress:this.since===null?0:Math.min(1,(t-this.since)/(this.active?.45:.6))};
 }
 chargePose(probs,t){
  const c=this.cfg;
  this.window.push(probs);if(this.window.length>c.smoothing_window)this.window.shift();
  const scores={};
  for(const sample of this.window)for(const [k,v] of Object.entries(sample))scores[k]=(scores[k]||0)+v;
  const label=Object.keys(scores).reduce((a,b)=>scores[a]>=scores[b]?a:b);
  const confidence=label==='idle'?0:scores[label]/this.window.length;
  if(t<this.until)return {state:'COOLDOWN',candidate:this.previous,confidence,cooldown_remaining:this.until-t};
  if(confidence>=c.confidence_threshold){
   if(label!==this.charge){this.charge=label;this.start=t;}
   this.miss=null;
   if(t-this.start>=c.hold_seconds){
    this.until=t+c.cooldown_seconds;this.charge=null;this.previous=label;
    return {state:'TRIGGERED',candidate:label,confidence,charge_progress:1,cooldown_remaining:c.cooldown_seconds};
   }
  }else if(this.charge){
   this.miss??=t;if(t-this.miss>c.grace_seconds)this.charge=null;
  }
  return this.charge?{state:'CHARGING',candidate:this.charge,confidence,charge_progress:Math.min(.99,((this.miss??t)-this.start)/c.hold_seconds)}:{state:'IDLE'};
 }
 frame(cam,data,t,running){
  const p=data.landmarks,h=(data.handLandmarks||[]).filter(q=>q.length===21),r=cam.video.videoWidth/cam.video.videoHeight;
  const visible=p.length===33&&[0,11,12].every(i=>p[i].visibility>.4);
  const ready=p.length===33&&[0,11,12,13,14,15,16].every((j,i)=>p[j].visibility>=[.4,.5,.5,.35,.35,.4,.4][i]&&p[j].x>-.03&&p[j].x<1.03&&p[j].y>-.03&&p[j].y<1.03);
  const hand=cam.gesturesEnabled?handLabel(p,h,r):null;
  if(!running||cam.drawingActive)this.reset();
  const armor=running&&!cam.drawingActive&&!cam.armorDissolving&&!cam.drawingSwitchPending?this.armor(p,h,r,t,visible):{active:this.active,charging:false,progress:0};
  const msg={state:'IDLE',armor,armor_trigger:'prayer-v10',person_detected:visible,
    armor_hint:armor.active?'先分开双掌，再次合十解除武魂':armor.charging?'已识别合十，请保持约 0.6 秒':'请在胸前合十，手指朝上',
    recognition:{ready:ready||!!hand,hand_gesture:hand,hint:ready||hand?'本机实时识别中':'请让双肩、双肘和双手入镜'},
    skeleton:visible?core.map(idx=>({idx,x:p[idx].x,y:p[idx].y,v:p[idx].visibility})):[]};
  if(!running||cam.drawingActive||cam.drawingSwitchPending||cam.palmActive||cam.armorDissolving||cam.prayerDismissBlocked||armor.active||armor.charging||t<this.quiet||
    (!ready&&!hand&&t>=this.until))this.clear();
  else Object.assign(msg,this.chargePose(ready||hand?classify(p,h,r,this.model,cam.heartAssist,hand):{idle:1},t));
  return msg;
 }
}
