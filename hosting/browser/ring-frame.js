// The top half carries color, the bottom half the original alpha plane.
// Both share one decode clock, even on browsers that discard WebM alpha.
function surface(w,h){
  const c=document.createElement('canvas');c.width=w;c.height=h;return c;
}
function gpuPass(w,h){
  const canvas=surface(w,h);
  const gl=canvas.getContext('webgl',{alpha:true,antialias:false,depth:false,stencil:false,premultipliedAlpha:true,preserveDrawingBuffer:true});
  if(!gl)return null;
  const program=gl.createProgram();
  function load(kind,src){
    const shader=gl.createShader(kind);
    gl.shaderSource(shader,src);gl.compileShader(shader);gl.attachShader(program,shader);
    gl.deleteShader(shader);
  }
  load(gl.VERTEX_SHADER,`attribute vec2 pos;
    varying vec2 uv;
    void main(){gl_Position=vec4(pos,0.,1.);uv=vec2(.5+.5*pos.x,.25-.25*pos.y);}`);
  load(gl.FRAGMENT_SHADER,`precision highp float;
    varying vec2 uv; uniform sampler2D frame;
    void main(){
      float a=texture2D(frame,uv+vec2(0.,.5)).r;
      if(a<=4.0/255.0)a=0.;
      gl_FragColor=vec4(texture2D(frame,uv).rgb*a,a);
    }`);
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))return null;
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
  const pos=gl.getAttribLocation(program,'pos');
  gl.vertexAttribPointer(pos,2,gl.FLOAT,false,0,0);gl.enableVertexAttribArray(pos);
  gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());
  for(const p of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_2D,p,gl.NEAREST);
  for(const p of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,p,gl.CLAMP_TO_EDGE);
  return video=>{
    if(gl.isContextLost())return null;
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,video);
    gl.drawArrays(gl.TRIANGLES,0,3);
    return canvas;
  };
}
function cpuPass(w,h){
  const src=surface(w,h*2).getContext('2d',{willReadFrequently:true});
  const out=surface(w,h).getContext('2d');
  return video=>{
    src.drawImage(video,0,0,w,h*2);
    const frame=src.getImageData(0,0,w,h*2),d=frame.data,n=w*h*4;
    for(let i=0;i<n;i+=4){const a=d[i+n];d[i+3]=a<=4?0:a;}
    out.putImageData(frame,0,0,0,0,w,h);
    return out.canvas;
  };
}
// Only one effect is active at once. Reuse its compositor for both layers.
let pass,lastVideo,lastTime,lastCanvas;
export function ringFrame(video,w,h){
  if(video.readyState<2||video.videoWidth!==w||video.videoHeight!==2*h)return null;
  if(video===lastVideo&&video.currentTime===lastTime&&lastCanvas&&!video.seeking)return lastCanvas;
  if(!pass){try{pass=gpuPass(w,h);}catch{}}
  try{lastCanvas=pass?.(video);}catch{lastCanvas=null;}
  if(!lastCanvas){pass=cpuPass(w,h);lastCanvas=pass(video);}
  lastVideo=video;lastTime=video.currentTime;
  return lastCanvas;
}
