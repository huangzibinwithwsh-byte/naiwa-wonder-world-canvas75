// Pure browser equivalent of the canvas-75 pose pipeline. Coordinates are already mirrored.
const core=[0,11,12,13,14,15,16,19,20,23,24,25,26,27,28,31,32];
const upper=[0,11,12,13,14,15,16], fingers=[5,9,13,17];
const mid=(a,b)=>({x:(a.x+b.x)/2,y:(a.y+b.y)/2});
const norm=(a,b,r=1)=>Math.hypot((a.x-b.x)*r,a.y-b.y);
const inside=p=>p.x>=0&&p.x<=1&&p.y>=0&&p.y<=1;
const visible=(p,i,t)=>p[i].visibility>=t&&inside(p[i]);
const valid=h=>h.length===21&&h.every(inside);
const vector=(a,b,r)=>[(a.x-b.x)*r,a.y-b.y,((a.z||0)-(b.z||0))*r];
const dist=(a,b,r)=>Math.hypot(...vector(a,b,r));
function angle(a,b,c,r){
 const u=vector(a,b,r),v=vector(c,b,r);
 if(!r){u[0]=a.x-b.x;v[0]=c.x-b.x;u[2]=v[2]=0;}
 const l=Math.hypot(...u)*Math.hypot(...v);
 return l<1e-8?0:Math.acos(Math.max(-1,Math.min(1,u.reduce((s,x,i)=>s+x*v[i],0)/l)))/Math.PI;
}
export function features(p){
 if(p.length!==33||[11,12,23,24].reduce((s,i)=>s+p[i].visibility,0)<1.2)return null;
 const center=mid(p[23],p[24]),scale=norm(mid(p[11],p[12]),center);
 if(!(scale>=.0001))return null;
 const x=core.flatMap(i=>[(p[i].x-center.x)/scale,(p[i].y-center.y)/scale]);
 for(const [a,b,c] of [[11,13,15],[12,14,16],[23,11,13],[24,12,14],[11,23,25],[12,24,26],[23,25,27],[24,26,28]])x.push(angle(p[a],p[b],p[c],0));
 x.push(norm(p[15],p[16])/scale,norm(p[27],p[28])/scale,(p[15].y-p[0].y)/scale,(p[16].y-p[0].y)/scale);
 return x.every(Number.isFinite)?Float32Array.from(x):null;
}
export function predict(p,m){
 let x=features(p);
 if(!x)return {idle:1};
 for(let i=0;i<x.length;i++)x[i]=Math.fround(x[i]-m.mean[i])/m.scale[i];
 for(const [k,{bias,weights}] of m.layers.entries()){
   const y=bias.slice();
   for(let i=0;i<x.length;i++)for(let j=0;j<y.length;j++)y[j]+=x[i]*weights[i][j];
   x=k===m.layers.length-1?y:y.map(v=>Math.max(0,v));
 }
 const max=Math.max(...x),ex=x.map(v=>Math.exp(v-max)),sum=ex.reduce((a,b)=>a+b);
 return Object.fromEntries(m.labels.map((k,i)=>[k,ex[i]/sum]));
}
export function ok(h,r){
 const s=dist(h[0],h[9],r);
 if(s<.012||dist(h[4],h[8],r)>=s*.4)return false;
 return fingers.every(i=>{
  const len=[0,1,2].reduce((l,j)=>l+dist(h[i+j],h[i+j+1],r),0);
  const reach=dist(h[i],h[i+3],r)/Math.max(1e-6,len),bend=angle(h[i],h[i+1],h[i+3],r)*180;
  return i===5?reach<.8||bend<145:reach>.82&&bend>140;
 });
}
function atMouth(p,h,s,r){
 if(p.length!==33||![0,9,10].every(i=>visible(p,i,.5)))return false;
 const m=mid(p[9],p[10]),w=norm(p[9],p[10],r),a=h[8],b=h[6];
 const rad=Math.max(s*.15,Math.min(s*.4,w*.85));
 if(w<.006||m.y<=p[0].y||a.y>=m.y+rad*.35||b.y<=m.y-rad*.6||a.y<=p[0].y-s*.5)return false;
 const [x,y]=vector(b,a,r),[u,v]=vector(m,a,r);
 const t=Math.max(0,Math.min(1,(x*u+y*v)/Math.max(x*x+y*y,1e-8)));
 return Math.hypot(u-x*t,v-y*t)<rad;
}
export function handLabel(p,hands,r){
 const body=p.length===33&&[0,11,12].every(i=>p[i].visibility>=.45);
 const wrists=body?[p[15],p[16]].filter(a=>a.visibility>.4):[];
 const labels=new Set();
 for(const h of hands.filter(valid)){
  if(wrists.length&&!wrists.some(a=>norm(h[0],a,r)<norm(p[11],p[12],r)*.5))continue;
  const d=(a,b)=>dist(h[a],h[b],r),s=d(0,9),bend=(a,b,c)=>angle(h[a],h[b],h[c],r)*180;
  if(s<.025)continue;
  const [i,m,f,l]=fingers.map(j=>bend(j,j+1,j+2)>145&&bend(j+1,j+2,j+3)>140&&d(j+3,0)>d(j+1,0)*1.08);
  const dy=h[5].y-h[8].y;
  if(i&&!m&&!f&&!l&&dy>s*.6&&Math.abs(h[5].x-h[8].x)*r<dy*.45&&atMouth(p,h,s,r))labels.add('13_shush');
  if(i&&m&&!f&&!l&&d(8,12)>s*.35)labels.add('11_victory');
  if(!i&&!m&&!f&&!l&&bend(2,3,4)>145&&d(4,0)>d(3,0)*1.12&&h[2].y-h[4].y>s*.35&&d(4,5)>s*.8)labels.add('12_thumbsup');
 }
 return labels.size===1?[...labels][0]:null;
}
const best=o=>Object.keys(o).reduce((a,b)=>o[b]>o[a]?b:a);
export function classify(p,hands,r,m,assist,hand){
 if(hand)return {[hand]:.97,idle:.03};
 const raw=predict(p,m);
 const w=norm(p[11],p[12],r),c=mid(p[11],p[12]),n=p[0],wr=[p[15],p[16]],el=[p[13],p[14]];
 const span=(a,b)=>Math.abs(a.x-b.x)*r;
 const spread=span(...wr),level=Math.abs(wr[0].y-wr[1].y),es=span(...el);
 if(assist){
  const clear=w>=.1&&upper.every(i=>p[i].visibility>=.55);
  if(clear){
   const over=wr.every((a,i)=>a.y<n.y-.12*w&&el[i].y>a.y+.15*w)&&spread>.08*w&&spread<.65*w&&level<.25*w&&es>1.2*w;
   const chest=wr.every((a,i)=>a.y>c.y-.1*w&&a.y<c.y+.85*w&&el[i].y>a.y-.1*w)&&spread>.12*w&&spread<1.1*w&&level<.28*w&&span(mid(...wr),c)<.35*w&&es>Math.max(.85*w,spread+.2*w);
   if(over)return {'09_heart':.97,idle:.03};
   if(chest&&hands.length===2){
    const [a,b]=hands,s=(norm(a[0],a[9],r)+norm(b[0],b[9],r))/2,top=mid(a[8],b[8]),bottom=mid(a[4],b[4]);
    if(hands.every(h=>wr.some(q=>norm(h[0],q,r)<.45*w))&&s>.05*w&&s<.65*w&&norm(a[8],b[8],r)<s*.85&&norm(a[4],b[4],r)<s*.95&&norm(top,bottom,r)>s*.35&&top.y<bottom.y+s*.15&&norm(a[0],b[0],r)>s*.85)return {'09_heart':.97,idle:.03};
   }
  }
  const label=best(raw);
  if(w>=.1&&['01_kungfu','04_belly_laugh'].includes(label)){
   for(const i of [0,1]){
    const a=p[11+i],sign=a.x>c.x?1:-1,b=wr[i],d=wr[1-i];
    if(sign*(b.x-a.x)*r>w*.38&&sign*(b.x-el[i].x)*r>w*.1&&b.y>c.y-w*.38&&b.y<c.y+w*.32&&d.y>c.y+w*.30&&d.y<c.y+w*1.15&&span(d,c)<w*.4&&d.y-b.y>w*.28&&norm(b,d,r)>w*.8)return {'01_kungfu':.97,idle:.03};
   }
  }
  if(label==='09_heart'){
   const near=wr.map(q=>norm(q,n,r)<.55*w&&q.y<c.y+.02*w);
   if(clear&&wr.some((a,i)=>near[i]&&!near[1-i]&&a.y>n.y-.12*w&&wr[1-i].y>a.y+.22*w&&el[i].y>a.y+.18*w))return {'05_think':.96,idle:.04};
   return {idle:1};
  }
 }
 for(const id of ['07_point_laugh','08_balance'])if(id in raw){raw.idle+=raw[id];delete raw[id];}
 return raw;
}
