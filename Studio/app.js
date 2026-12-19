import * as T from 'three';
import { GarmentMotion, HaloPull, SoftHair } from './motion.js';
import { HandDrag } from './hands.js?v=20261219-0929';
import { AvatarRecorder } from './recording.js';
import { HaloGlow, installContactShadows } from './lighting.js?v=20261218-2246';
import { GLTFLoader } from './vendor/three/loaders/GLTFLoader.js';

const $ = id => document.getElementById(id);
const stage = $('stage'), video = $('camera'), button = $('start'), status = $('status');
const clamp = (v, low=0, high=1) => Math.min(high, Math.max(low,v));
const presets = {
  '自然': {}, 'うれしい': {'Smile L':.72,'Smile R':.83,'Squint L':.21,'Squint R':.24,'A':.32},
  'ウインク': {'Blink R':1,'Smile L':.46,'Smile R':.62,'A':.23},
  '怒り': {'Brow In L':.90,'Brow In R':.9,'Squint L':.39,'Squint R':.36,'M':.9},
  '悲しみ': {'Brow Sad L':.88,'Brow Sad R':.73,'Frown L':.78,'Frown R':.69,'M':.47},
  'びっくり': {'Wide L':.84,'Wide R':.91,'Brow Up L':.85,'Brow Up R':.85,'O':.75}
};
let preset = '自然';
for (const name of Object.keys(presets)) {
  const el = document.createElement('button');
  el.textContent=name;
  el.setAttribute('aria-pressed',name===preset);
  el.onclick=()=>{
    preset=name;
    for(const other of $('expressions').children) other.setAttribute('aria-pressed',other===el);
  };
  $('expressions').append(el);
}

const scene = new T.Scene();
scene.background = new T.Color('#25212e');
const camera = new T.OrthographicCamera(-1,1,1,-1,.1,20);
let renderer;
try {
  renderer = new T.WebGLRenderer({canvas:$('avatar'),antialias:true,powerPreference:'low-power'});
} catch(error) {
  $('notice').textContent='3D表示を開始できません。Chromeのグラフィック アクセラレーションの設定を確認してください。';
  throw error;
}
renderer.outputColorSpace = T.SRGBColorSpace;
renderer.toneMapping = T.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.04;
renderer.shadowMap.enabled=true;
// Raw depth sampling is required for the PCSS blocker search.
installContactShadows();
renderer.shadowMap.type=T.BasicShadowMap;
const ambient=new T.HemisphereLight(0xfff8f1,0xbdb2ac,1.39);
scene.add(ambient);
const keyLight=new T.DirectionalLight(0xfff1e0,1.98);
const keyLightOffset=new T.Vector3(4,3.78,2.3);
keyLight.position.set(4,4.8,2.3);
keyLight.target.position.set(0,1.02,0);
keyLight.castShadow=true;
keyLight.shadow.mapSize.set(1024,1024);
keyLight.shadow.camera.left=-1.35;keyLight.shadow.camera.right=1.35;
keyLight.shadow.camera.top=1.43;keyLight.shadow.camera.bottom=-1.42;
keyLight.shadow.camera.near=.35;keyLight.shadow.camera.far=9;
keyLight.shadow.normalBias=.01;
keyLight.shadow.bias=-.00016;
keyLight.shadow.radius=4.5;
scene.add(keyLight,keyLight.target);
for (const [x,y,z,color,intensity] of [[2,2,-3,0xeef2ff,.64],[-3,4,-2,0xf1edff,1.49]]) {
  const light=new T.DirectionalLight(color,intensity);
  light.position.set(x,y,z);scene.add(light);
}
const haloGlow=new HaloGlow(renderer,scene);
const casters=[];
const pivot=new T.Vector3(0,.88,0), viewOffset=new T.Vector3(), viewDelta=new T.Vector3();
let azimuth=0,elevation=.045,zoom=1,viewDirty=true,recordSize=null;
const compactDevice=matchMedia('(max-width: 760px)').matches||(navigator.deviceMemory&&navigator.deviceMemory<=2)||navigator.hardwareConcurrency<=2;
if(compactDevice)$('quality').value='0.8';
const studioShadows=()=> $('shadowEffect').checked;
function fitView() {
  const width=stage.clientWidth,height=stage.clientHeight;
  const ratio=recordSize?recordSize.width/recordSize.height:width/height;
  const span=Math.max(3.04,2.55/ratio)/zoom;
  camera.top=span/2;camera.bottom=-span/2;camera.left=-span*ratio/2;camera.right=span*ratio/2;
  camera.position.copy(pivot).add(viewOffset).add(viewDelta.set(
    7*Math.cos(azimuth),elevation*7,7*Math.sin(azimuth)));
  camera.lookAt(viewDelta.copy(pivot).add(viewOffset));
  camera.updateProjectionMatrix();camera.updateMatrixWorld();
  if(viewDirty) {
    const highResolution=Boolean(recordSize)||Number($('quality').value)>1;
    const resolution=compactDevice?512:highResolution?1024:640;
    if(keyLight.shadow.mapSize.x!==resolution){
      keyLight.shadow.map?.dispose();
      keyLight.shadow.map=null;
      keyLight.shadow.mapSize.set(resolution,resolution);
    }
    const displayPixelRatio=Math.min(devicePixelRatio,1.5);
    renderer.setPixelRatio(recordSize?1:Math.min(displayPixelRatio*Number($('quality').value),1.75));
    renderer.setSize(recordSize?.width??width,recordSize?.height??height,false);
    viewDirty=false;
  }
}
new ResizeObserver(()=>{viewDirty=true;fitView();}).observe(stage);
$('quality').onchange=()=>{viewDirty=true;fitView();};
function updateShadows(){
  const enabled=studioShadows();
  ambient.intensity=enabled?.92:1.39;
  keyLight.intensity=Number($('lightStrength').value);
  keyLight.color.set($('lightColor').value);
  const angle=T.MathUtils.degToRad(Number($('lightAngle').value));
  keyLightOffset.set(4.38*Math.cos(angle),4.65,4.38*Math.sin(angle));
  keyLight.position.copy(keyLight.target.position).add(keyLightOffset);
  keyLight.shadow.intensity=enabled?Number($('shadowStrength').value):0;
  keyLight.shadow.radius=Number($('shadowSoftness').value)*($('shadowClamp').checked?-1:1);
  keyLight.shadow.camera.left=enabled?-1.79:-1.35;
  keyLight.shadow.camera.right=enabled?1.79:1.35;
  keyLight.shadow.camera.bottom=-1.51;
  keyLight.shadow.camera.far=10;

  keyLight.shadow.camera.updateProjectionMatrix();
  for(const [mesh,receivesShadow] of casters){
    mesh.castShadow=enabled;
    mesh.receiveShadow=enabled&&receivesShadow;
  }
  haloGlow.stage.material.uniforms.atmosphere.value=$('background').value==='dark';
  fitView();
}
$('shadowEffect').onchange=updateShadows;
for(const id of ['shadowSoftness','shadowStrength','shadowClamp','lightAngle','lightStrength','lightColor']){
  $(id).addEventListener('input',updateShadows);
}
$('background').onchange=()=>{
  scene.background.set(({dark:'#25212e',green:'#00c900',blue:'#0055fa'})[$('background').value]);
  updateShadows();
};
$('resetView').onclick=()=>{azimuth=0;elevation=.045;zoom=1;viewOffset.set(0,0,0);fitView();};
const canvas=renderer.domElement;
const recorder=new AvatarRecorder({
  canvas,button:$('record'),status:$('recordStatus'),
  prepare(){
    const [height,fps=30]=$('recordQuality').value.split('-').map(Number);
    recordSize={width:Math.round(height*16/9),height,fps};
    viewDirty=true;fitView();haloGlow.render(camera);
    return recordSize;
  },
  restore(){recordSize=null;viewDirty=true;fitView();}
});
function cursorCoordinates(e){
  const box=canvas.getBoundingClientRect();
  const ratio=recordSize?Math.min(box.width/recordSize.width,box.height/recordSize.height):1;
  const width=recordSize?recordSize.width*ratio:box.width,height=recordSize?recordSize.height*ratio:box.height;
  return [(e.clientX-box.left-box.width*.5)/width*2,-(e.clientY-box.top-box.height*.5)/height*2];
}
const mode=e=>e.metaKey?'zoom':e.shiftKey?'pan':e.ctrlKey?'orbit':null;
const heldHands=new Set();
const touchPoints=new Map();
let cameraDrag=null;
let pinchDistance=0,pinchCenter=null;
const cameraRight=new T.Vector3(),cameraUp=new T.Vector3();
canvas.addEventListener('contextmenu',e=>e.preventDefault());
canvas.addEventListener('pointerdown',e=>{
  if(e.pointerType==='touch'){
    e.preventDefault();canvas.setPointerCapture(e.pointerId);
    touchPoints.set(e.pointerId,new T.Vector2(e.clientX,e.clientY));
    if(touchPoints.size===1)cameraDrag='orbit';
    else if(touchPoints.size===2){
      const points=[...touchPoints.values()];pinchDistance=points[0].distanceTo(points[1]);
      pinchCenter=points[0].clone().add(points[1]).multiplyScalar(.5);cameraDrag='touch';
    }
    return;
  }
  if(e.button!==0&&e.button!==2)return;
  e.preventDefault();
  canvas.setPointerCapture(e.pointerId);
  cameraDrag=mode(e);
  if(cameraDrag||!hands)return;
  const side=e.button===2?'R':'L';
  heldHands.add(side);
  hands.set(side,...cursorCoordinates(e),camera,true);
});
canvas.addEventListener('pointermove',e=>{
  if(!canvas.hasPointerCapture(e.pointerId))return;
  if(e.pointerType==='touch'){
    const previous=touchPoints.get(e.pointerId);if(!previous)return;
    const current=new T.Vector2(e.clientX,e.clientY),movement=current.clone().sub(previous);touchPoints.set(e.pointerId,current);
    if(touchPoints.size===1){azimuth-=movement.x*.009;elevation=clamp(elevation+movement.y*.004,-.42,.50);}
    else if(touchPoints.size===2){
      const points=[...touchPoints.values()],center=points[0].clone().add(points[1]).multiplyScalar(.5);
      const distance=points[0].distanceTo(points[1]);zoom=clamp(zoom*distance/Math.max(1,pinchDistance),.53,2.85);
      const unit=(camera.top-camera.bottom)/canvas.clientHeight;
      cameraRight.setFromMatrixColumn(camera.matrixWorld,0);cameraUp.setFromMatrixColumn(camera.matrixWorld,1);
      viewOffset.addScaledVector(cameraRight,-(center.x-pinchCenter.x)*unit).addScaledVector(cameraUp,(center.y-pinchCenter.y)*unit);
      pinchDistance=distance;pinchCenter=center;
    }
    fitView();return;
  }
  if(cameraDrag){
    if(cameraDrag==='orbit'){
      azimuth-=e.movementX*.009;elevation=clamp(elevation+e.movementY*.004,-.42,.50);
    }else if(cameraDrag==='pan'){
      const unit=(camera.top-camera.bottom)/canvas.clientHeight;
      cameraRight.setFromMatrixColumn(camera.matrixWorld,0);
      cameraUp.setFromMatrixColumn(camera.matrixWorld,1);
      viewOffset.addScaledVector(cameraRight,-e.movementX*unit).addScaledVector(cameraUp,e.movementY*unit);
    }else zoom=clamp(zoom*Math.exp(-e.movementY*.010+e.movementX*.002),.53,2.85);
    fitView();
    return;
  }
  for(const [side,mask] of [['L',1],['R',2]]){
    if(e.buttons&mask){
      hands?.set(side,...cursorCoordinates(e),camera,!heldHands.has(side));
      heldHands.add(side);
    }else if(heldHands.delete(side))hands?.release(side);
  }
});
function releasePointer(){
  touchPoints.clear();pinchDistance=0;pinchCenter=null;
  heldHands.clear();cameraDrag=null;hands?.releaseAll();
}
for(const event of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(event,releasePointer);
addEventListener('blur',releasePointer);
canvas.addEventListener('wheel',e=>{
  e.preventDefault();
  const units=e.deltaMode===1?15:e.deltaMode===2?canvas.clientHeight:1;
  const dx=e.deltaX*units,dy=e.deltaY*units;
  if(e.ctrlKey&&!e.metaKey&&!e.shiftKey){
    azimuth-=dx*.006;
    elevation=clamp(elevation-dy*.004,-.42,.50);
  }else if(e.shiftKey&&!e.metaKey){
    const unit=(camera.top-camera.bottom)/canvas.clientHeight;
    cameraRight.setFromMatrixColumn(camera.matrixWorld,0);
    cameraUp.setFromMatrixColumn(camera.matrixWorld,1);
    viewOffset.addScaledVector(cameraRight,dx*unit).addScaledVector(cameraUp,-dy*unit);
  }else{
    zoom=clamp(zoom*Math.exp(-(dy||dx)*.0028),.53,2.85);
  }
  fitView();
},{passive:false});
function displayOnly(){document.body.classList.toggle('clean');}
$('capture').onclick=displayOnly;
addEventListener('keydown',e=>{
  if(e.key==='Escape')document.body.classList.remove('clean');
  if(e.repeat||e.ctrlKey||e.metaKey||e.altKey||['SELECT','INPUT'].includes(document.activeElement.tagName))return;
  if(e.key.toLowerCase()==='h')displayOnly();
  if(e.key.toLowerCase()==='r'&&!$('record').disabled)$('record').click();
});

const assets = new URL('./assets/', location.href);
const loadImage = name=>new Promise((resolve,reject)=>{
  const image=new Image();
  image.onload=()=>resolve(image);image.onerror=reject;image.src=new URL(name+'.png',assets);
});
const pixelCanvas = size => {
  const c=document.createElement('canvas');c.width=size;c.height=size;return c;
};
function eyeMaterial(art, side) {
  const size=384, map=pixelCanvas(size), iris=pixelCanvas(size), mask=pixelCanvas(size);
  const tinted=pixelCanvas(size), tc=tinted.getContext('2d');
  tc.drawImage(art.iris,0,0,size,size);
  const pigment=tc.getImageData(0,0,size,size);
  for(let i=0;i<pigment.data.length;i+=4){
    const y=Math.floor(i/4/size)/size;
    const value=(.25*pigment.data[i]+.55*pigment.data[i+1]+.20*pigment.data[i+2])*
                (1.045+.095*T.MathUtils.smoothstep(y,.36,.68));
    const palette=side==='L'?[.65,1.01,1.39]:[1.09,.77,1.32];
    palette.forEach((gain,c)=>{pigment.data[i+c]=value*gain;});
  }
  tc.putImageData(pigment,0,0);
  const ctx=map.getContext('2d'), pupil=iris.getContext('2d'), mc=mask.getContext('2d');
  mc.drawImage(art.aperture,0,0,size,size);
  const alpha=mc.getImageData(0,0,size,size).data;
  const columns=[];
  for(let x=0;x<size;x+=2){
    let upper=-1, lower=-1;
    for(let y=0;y<size;y++)if(alpha[(y*size+x)*4+3]>120){
      if(upper<0)upper=y;
      lower=y;
    }
    if(upper>=0)columns.push([x,upper,lower]);
  }
  const texture=new T.CanvasTexture(map);
  texture.flipY=false;texture.colorSpace=T.SRGBColorSpace;
  const mat=new T.MeshBasicMaterial({map:texture,transparent:true,alphaTest:.022,depthWrite:false,side:T.DoubleSide});
  const lashLift={value:0},eyeClosure={value:.27},depthScale={value:1};
  mat.onBeforeCompile=shader=>{
    shader.uniforms.lashLift=lashLift;shader.uniforms.eyeClosure=eyeClosure;
    shader.uniforms.depthScale=depthScale;
    shader.vertexShader=shader.vertexShader
      .replace('#include <common>',`
        #include <common>
        uniform float lashLift;
        uniform float eyeClosure;
        uniform float depthScale;
        attribute vec3 eyeFrame;
        varying float eyeVolume;
        varying vec2 eyeSurface;
      `)
      .replace('#include <skinning_vertex>',`
        // Keep a shallow eye surface so the iris follows the face instead of floating above it.
        float t=eyeFrame.x;
        float seam=min(eyeFrame.z,(240.0+34.0*pow(abs(2.0*t-1.0),1.7)+15.0*(t-.5))/384.0);
        float upper=mix(eyeFrame.y,seam,eyeClosure);
        float lower=mix(eyeFrame.z,seam,smoothstep(.49,1.0,eyeClosure));
        float gap=max(0.0,lower-upper);
        eyeSurface=vec2(2.0*t-1.0,(uv.y-(upper+lower)*.5)/max(.006,gap*.5));
        float radial=max(0.0,1.0-dot(eyeSurface,eyeSurface));
        float dome=pow(radial,.74);
        eyeVolume=dome*smoothstep(.018,.21,gap);
        transformed.x += lashLift+.001*eyeVolume*depthScale;
        #include <skinning_vertex>
      `)
      .replace('#include <project_vertex>',`
        #include <project_vertex>
        gl_Position.z -= .00008 * gl_Position.w;
      `);
    shader.fragmentShader=shader.fragmentShader
      .replace('#include <common>','#include <common>\nvarying float eyeVolume;\nvarying vec2 eyeSurface;')
      .replace('#include <alphatest_fragment>',`
        float ballShade = .98+.02*sqrt(max(0.0,1.0-dot(eyeSurface,eyeSurface)));
        diffuseColor.rgb *= mix(1.0,ballShade,smoothstep(.012,.085,eyeVolume));
        #include <alphatest_fragment>
      `);
  };
  mat.customProgramCacheKey=()=> 'face-fitted-eye-surface-v7';
  const profile=columns.map(([x,upper,lower],i)=>{
    const band=columns.slice(Math.max(0,i-3),i+4);
    return [x,band.reduce((sum,p)=>sum+p[1],0)/band.length,lower];
  });
  // A separate closed-eye layer keeps every white pixel out of a fully closed lid.
  const underEye=pixelCanvas(size),under=underEye.getContext('2d');
  under.drawImage(art.lash,0,0,size,size);
  const underPixels=under.getImageData(0,0,size,size);
  for(let x=0;x<size;x++){
    const col=columns[clamp(Math.round((x-columns[0][0])/2),0,columns.length-1)];
    for(let y=0;y<size;y++){
      underPixels.data[(y*size+x)*4+3]*=clamp((y-col[2]-3)/9);
    }
  }
  under.putImageData(underPixels,0,0);
  let last=[],previousBlink=0,wetness=0,closed=false;
  return {mat,attach(mesh){
    const uv=mesh.geometry.getAttribute('uv');
    const frames=new Float32Array(uv.count*3);
    const first=profile[0][0],last=profile.at(-1)[0];
    for(let i=0;i<uv.count;i++){
      const at=clamp((uv.getX(i)*size-first)/(last-first));
      const index=at*(profile.length-1),lo=Math.floor(index),hi=Math.min(profile.length-1,lo+1);
      frames[i*3]=at;
      frames[i*3+1]=T.MathUtils.lerp(profile[lo][1],profile[hi][1],index-lo)/size;
      frames[i*3+2]=T.MathUtils.lerp(profile[lo][2],profile[hi][2],index-lo)/size;
    }
    mesh.geometry.setAttribute('eyeFrame',new T.BufferAttribute(frames,3));
  },view(lateral){
    const far=side==='L'?Math.max(0,lateral):Math.max(0,-lateral);
    depthScale.value=1-.92*T.MathUtils.smoothstep(far,.17,.72);
  },update(x,y,blink,dt,wide=0){
    if(blink>.68)closed=true;
    if(closed&&blink<.26&&blink<previousBlink){closed=false;wetness=1;}
    wetness*=Math.exp(-dt*4.8);
    previousBlink=blink;
    const opening=clamp(wide)*(1-clamp(blink));
    const restingLid=.27*(1-opening);
    const visualClosure=restingLid+(1-restingLid)*clamp(blink);
    const params=[Math.round(x*7),Math.round(y*4),Math.round(visualClosure*24),
      Math.round(wetness*10),Math.round(opening*16)];
    if(params.every((n,i)=>n===last[i]))return;
    last=params;
    const closure=params[2]/24;
    eyeClosure.value=closure;
    const lashStrength=T.MathUtils.smoothstep(closure,0,1);
    lashLift.value=-.0015+.0039*lashStrength;
    ctx.clearRect(0,0,size,size);
    ctx.drawImage(underEye,0,0);
    const lowerTravel=T.MathUtils.smoothstep(closure,.49,1);
    const contour=profile.map(([cx,upper,lower],i)=>{
      const t=i/(profile.length-1);
      const seam=Math.min(lower,240+34*Math.pow(Math.abs(2*t-1),1.7)+15*(t-.5));
      return [cx,T.MathUtils.lerp(upper,seam,closure),T.MathUtils.lerp(lower,seam,lowerTravel)];
    });
    // The upper and lower lids narrow the same aperture until their edges meet.
    if(closure<1){
      ctx.save();
      ctx.beginPath();
      contour.forEach(([x,top],i)=>i?ctx.lineTo(x,top):ctx.moveTo(x,top));
      for(let i=contour.length-1;i>=0;i--)ctx.lineTo(contour[i][0],contour[i][2]);
      ctx.closePath();
      ctx.clip();
      ctx.drawImage(art.lash,0,0,size,size);
      pupil.clearRect(0,0,size,size);
      pupil.globalCompositeOperation='source-over';
      // A wide-eyed expression reveals more sclera and contracts the colored iris.
      const scale=1.055-.265*params[4]/16;
      const irisX=size*.495*(1-scale)-17+params[0]*(side==='L'?2:-2);
      const irisY=size*.428*(1-scale)-params[1]*2;
      pupil.drawImage(tinted,irisX,irisY,size*scale,size*scale);
      pupil.globalCompositeOperation='destination-in';
      pupil.drawImage(art.aperture,0,0,size,size);
      ctx.drawImage(iris,0,0);
      ctx.restore();
    }
    // Follow the moving lower lid. Let its line merge into the upper lash on closure.
    const lowerOpacity=1-T.MathUtils.smoothstep(closure,.64,.98);
    if(lowerOpacity>0){
      const from=Math.round((contour.length-1)*.10),to=Math.round((contour.length-1)*.96);
      const lowerLine=[];
      for(let i=from;i<=to;i++){
        const [x,,y]=contour[i];
        const t=(i-from)/(to-from);
        const taper=Math.pow(Math.sin(Math.PI*t),.74);
        lowerLine.push([x,y+1.8,(2.6+1.7*t)*taper]);
      }
      ctx.save();
      ctx.globalAlpha=lowerOpacity*.88;
      ctx.fillStyle='#554457';
      ctx.beginPath();
      lowerLine.forEach(([x,y,w],i)=>i?ctx.lineTo(x,y-w):ctx.moveTo(x,y-w));
      for(let i=lowerLine.length-1;i>=0;i--){
        const [x,y,w]=lowerLine[i];
        ctx.lineTo(x,y+w*.72);
      }
      ctx.closePath();
      ctx.fill();
      ctx.restore();
    }
    // Draw one tapered upper lash line in every pose, including the fully open eye.
    const widths=contour.map((_,i)=>{
      const t=i/(contour.length-1);
      const taper=Math.pow(Math.sin(Math.PI*t),.88);
      return .9+(13+8.5*t+2.3*lashStrength)*taper;
    });
    const lowerWidth=.45+.02*lashStrength;
    ctx.fillStyle='#221a29';
    ctx.beginPath();
    contour.forEach(([x,y],i)=>i?ctx.lineTo(x,y-widths[i]):ctx.moveTo(x,y-widths[i]));
    for(let i=contour.length-1;i>=0;i--)ctx.lineTo(contour[i][0],contour[i][1]+widths[i]*lowerWidth);
    ctx.closePath();
    ctx.fill();

    // The outer lash stays anchored to the same point as the upper lid turns.
    const index=Math.round(.83*(contour.length-1));
    const [rootX,lidY]=contour[index],rootY=lidY+widths[index]*lowerWidth-2;
    const previous=contour[index-2],next=contour[index+2];
    const slope=clamp((next[1]-previous[1])/(next[0]-previous[0]),-.55,.58);
    const tangent=1/Math.hypot(1,slope);
    const raise=T.MathUtils.smoothstep(closure,.07,.36)*(1-T.MathUtils.smoothstep(closure,.61,.94));
    const angle=-2.02*raise,cos=Math.cos(angle),sin=Math.sin(angle);
    const tip=(out,down)=>{
      const along=out*cos-down*sin;
      const across=out*sin+down*cos;
      return [rootX+(along-slope*across)*tangent,rootY+(slope*along+across)*tangent];
    };
    ctx.beginPath();
    ctx.moveTo(...tip(-11,-7));
    ctx.bezierCurveTo(...tip(-10,18),...tip(-2,35),...tip(17,47));
    ctx.bezierCurveTo(...tip(17,35),...tip(12,15),...tip(11,-8));
    ctx.closePath();
    ctx.fill();
    if(params[3]>0&&closure<.38){
      // Brief wet meniscus on opening, kept down at the lower lid.
      ctx.save();ctx.globalAlpha=.56*params[3]/10;
      ctx.strokeStyle='#c9cff0';ctx.lineWidth=1.8;ctx.lineCap='round';
      ctx.beginPath();
      for(let i=0;i<profile.length;i++){
        const t=i/(profile.length-1);
        if(t<.28||t>.70)continue;
        const [cx,,cy]=profile[i];
        ctx.lineTo(cx,cy-2.3);
      }
      ctx.stroke();ctx.restore();
    }
    texture.needsUpdate=true;
  }};
}
function fabricNormal(){
  const size=128,data=new Uint8Array(size*size*4);
  const h=(x,y)=>{
    const u=x*Math.PI/8, v=y*Math.PI/8;
    return .20*Math.sin(u)*Math.cos(v*.5)+.20*Math.sin(v)*Math.cos(u*.5)+.04*Math.cos(3*u+v);
  };
  for(let y=0;y<size;y++)for(let x=0;x<size;x++){
    const dx=h(x+1,y)-h(x-1,y),dy=h(x,y+1)-h(x,y-1);
    const i=(y*size+x)*4;
    data.set([128-dx*48,128-dy*48,247,255],i);
  }
  const texture=new T.DataTexture(data,size,size);
  texture.wrapS=texture.wrapT=T.RepeatWrapping;
  texture.magFilter=T.LinearFilter;texture.minFilter=T.LinearMipmapLinearFilter;
  texture.generateMipmaps=true;texture.repeat.set(2,2);texture.needsUpdate=true;
  return texture;
}
function softenSkin(material){
  material.onBeforeCompile=shader=>{
    shader.uniforms.neckSkin={value:material.name==='NeckSkin'?1:0};
    shader.vertexShader=shader.vertexShader.replace('#include <common>','#include <common>\nvarying vec3 avatarFace;')
      .replace('#include <begin_vertex>','#include <begin_vertex>\navatarFace=position;');
    shader.fragmentShader=shader.fragmentShader.replace('#include <common>','#include <common>\nvarying vec3 avatarFace;\nuniform float neckSkin;')
      .replace('#include <shadowmap_pars_fragment>','#include <shadowmap_pars_fragment>\n#include <shadowmask_pars_fragment>')
      .replace('#include <opaque_fragment>',`
        float noseBand = smoothstep(.579,.625,avatarFace.y) *
                         (1.0-smoothstep(.702,.768,avatarFace.y)) *
                         (1.0-smoothstep(.065,.205,abs(avatarFace.z))) *
                         smoothstep(.27,.38,avatarFace.x);
        // A broad neutral studio fill follows the real surface normal. Keep a
        // warm, pale skin color even in the part of the face under the fringe.
        vec3 softDirection=normalize(vec3(-.28,.45,.85));
        float shapeLight=.73+.26*smoothstep(.02,.94,dot(normal,softDirection));
        vec3 baseTint=diffuseColor.rgb*vec3(.92,.875,.854)*shapeLight;
        outgoingLight=mix(outgoingLight,baseTint,.51+.32*noseBand);
        // Lift deep pockets at the corners of the mouth on the skin material.
        // The mouth interior, liquid, and underside of the jaw keep their own shading.
        float cheekWidth = abs(avatarFace.z);
        float cornerFill = smoothstep(.058,.099,cheekWidth) *
                           (1.0-smoothstep(.158,.217,cheekWidth)) *
                           smoothstep(.505,.553,avatarFace.y) *
                           (1.0-smoothstep(.617,.682,avatarFace.y)) *
                           smoothstep(.245,.335,avatarFace.x);
        vec3 softCheekLight = diffuseColor.rgb * vec3(.93,.88,.861);
        outgoingLight=mix(outgoingLight,max(outgoingLight,softCheekLight),cornerFill*.77);

        // Shape the nose bridge with two tapered shadows on the side walls.
        float bridgeHeight = smoothstep(.656,.711,avatarFace.y) *
                             (1.0-smoothstep(.797,.862,avatarFace.y));
        float bridgeCenter = .057 + .017*(1.0-smoothstep(.686,.78,avatarFace.y));
        float falloff = (cheekWidth-bridgeCenter)/.034;
        float bridgeSide = exp(-falloff*falloff) *
                           smoothstep(.012,.032,cheekWidth);
        float lightSide = mix(.82,1.0,smoothstep(-.062,.062,avatarFace.z));
        float noseSide = bridgeHeight*bridgeSide*lightSide*smoothstep(.342,.414,avatarFace.x);
        outgoingLight *= mix(vec3(1.0),vec3(.80,.70,.68),noseSide);
        // Apply real cast shadows after skin and lip-area correction. This
        // preserves the fringe silhouette even where the fill is strongest.
        float visibility=clamp(getShadowMask(),0.0,1.0);
        float penumbra=smoothstep(.14,.86,visibility);
        vec3 shadowTint=mix(vec3(.64,.57,.56),vec3(.54,.48,.48),neckSkin);
        outgoingLight*=mix(shadowTint,vec3(1.0),penumbra);
        // The underside of the jaw retains a gentle contact gradient.
        // Blend the face into the throat across a wide, soft band. A narrow
        // jaw shadow makes the join read like a pinched, wobbly seam.
        float jawContact=smoothstep(.19,.60,avatarFace.y)*neckSkin;
        outgoingLight *= mix(vec3(1.0),vec3(.92,.88,.87),jawContact);
        #include <opaque_fragment>
      `);
  };
  material.customProgramCacheKey=()=> 'soft-skin-v9';
}

function normalizePrintBackground(material){
  const source=material.map?.image;
  if(!source)throw new Error('The hoodie print texture is unavailable');
  const canvas=document.createElement('canvas');
  canvas.width=source.width;
  canvas.height=source.height;
  const context=canvas.getContext('2d',{willReadFrequently:true});
  if(!context)throw new Error('Unable to create a canvas for the hoodie print texture');
  context.drawImage(source,0,0);
  const image=context.getImageData(0,0,canvas.width,canvas.height);
  for(let i=0;i<image.data.length;i+=4){
    const luminance=.2126*image.data[i]+.7152*image.data[i+1]+.0722*image.data[i+2];
    const value=clamp((luminance-24)/40);
    const background=value*value*(3-2*value);
    image.data[i]=Math.round(image.data[i]+(255-image.data[i])*background);
    image.data[i+1]=Math.round(image.data[i+1]+(255-image.data[i+1])*background);
    image.data[i+2]=Math.round(image.data[i+2]+(255-image.data[i+2])*background);
  }
  context.putImageData(image,0,0);
  const map=material.map.clone();
  map.image=canvas;
  map.needsUpdate=true;
  material.map=map;
}

function deepenClothShadows(material){
  material.onBeforeCompile=shader=>{
    shader.fragmentShader=shader.fragmentShader
      .replace('#include <shadowmap_pars_fragment>','#include <shadowmap_pars_fragment>\n#include <shadowmask_pars_fragment>')
      .replace('#include <opaque_fragment>',`
        float clothVisibility=clamp(getShadowMask(),0.0,1.0);
        outgoingLight*=mix(vec3(.78),vec3(1.0),smoothstep(.10,.82,clothVisibility));
        outgoingLight=mix(outgoingLight,diffuseColor.rgb,.46);
        #include <opaque_fragment>
      `);
  };
  material.customProgramCacheKey=()=> 'cloth-contact-v2';
}
function hairTextures(){
  const size=256;
  const color=new Uint8ClampedArray(size*size*4),normal=new Uint8ClampedArray(size*size*4);
  const tau=Math.PI*2;
  const fiber=(u,v)=>{
    const flow=v+.007*Math.sin(tau*(u*.8+v*3))+.004*Math.sin(tau*(u*1.5-v*5));
    return .48*Math.sin(tau*(flow*19+.21*Math.sin(tau*flow*4)))+
      .24*Math.sin(tau*(flow*37+.31*Math.cos(tau*flow*7)))+
      .12*Math.cos(tau*(flow*59+u*.8));
  };
  for(let row=0;row<size;row++)for(let column=0;column<size;column++){
    const u=column/(size-1),v=row/size;
    const streak=fiber(u,v),ribbon=Math.sin(tau*(6*v+.085*Math.sin(6*u)))*.74+
      Math.cos(tau*(9*v+u*.17))*.26;
    const root=.70*Math.pow(1-u,3)+.30*Math.pow(u,3);
    const pale=245-19*root+streak*2+ribbon;
    const transverse=fiber(u,v+1/size)-fiber(u,v-1/size);
    const along=fiber(u+1/size,v)-fiber(u-1/size,v);
    const i=(row*size+column)*4;
    color.set([pale-3,pale-1,pale+4,255],i);
    normal.set([128-along*4,128-transverse*5,253,255],i);
  }
  const makeTexture=bytes=>{
    const texture=new T.DataTexture(bytes,size,size);
    texture.magFilter=T.LinearFilter;
    texture.minFilter=T.LinearMipmapLinearFilter;
    texture.wrapT=T.RepeatWrapping;
    texture.generateMipmaps=true;
    texture.needsUpdate=true;
    return texture;
  };
  const pigment=makeTexture(color);
  pigment.colorSpace=T.SRGBColorSpace;
  return {pigment,relief:makeTexture(normal)};
}

const bones={},base={},motions=[],morphs=[],eyes={};
let avatar,orbitCenter,garment,hands,softHair,haloPull,mainTracker,mainFrameCanvas,mainFrameContext;
const orbitNormal=new T.Vector3(),orbitOffset=new T.Vector3();
const orbitAxes={x:new T.Vector3(),y:new T.Vector3(),z:new T.Vector3()};
const screenBasis=new T.Quaternion().setFromRotationMatrix(new T.Matrix4().makeBasis(
  new T.Vector3(0,0,-1),new T.Vector3(0,1,0),new T.Vector3(1,0,0)));
const neutralQuat=new T.Quaternion(), headGoal=new T.Quaternion(), headFiltered=new T.Quaternion();
const neckFlexion=new T.Euler();
const eyeViewDirection=new T.Vector3(),eyeViewRotation=new T.Quaternion();
const axisTurn=(x,y,z)=>new T.Quaternion().setFromEuler(new T.Euler(x,y,z,'YXZ'));
function rotate(name,rotation) {
  const ref=base[name];
  if(!ref)return;
  bones[name].quaternion.copy(ref.parentInverse).multiply(rotation).multiply(ref.parentWorld).multiply(ref.local);
}
function drive(p,time,dt){
  const chest=axisTurn(-p.tilt||0,p.twist||0,p.lean||0);
  const rel=chest.clone().invert().multiply(headGoal);
  neckFlexion.setFromQuaternion(rel,'YXZ');
  const neck=axisTurn(neckFlexion.x*.48,neckFlexion.y*.34,neckFlexion.z*.42);
  rotate('Chest',chest);
  rotate('Neck',neck);
  rotate('Head',neck.clone().invert().multiply(rel));
  avatar.position.set((p.depth||0)*.2,(p.y||0)*-.90,(p.x||0)*-1.20);
  // Keep the shadow camera centered on the moving upper body.
  keyLight.target.position.copy(avatar.position).addScaledVector(T.Object3D.DEFAULT_UP,1.02);
  keyLight.position.copy(keyLight.target.position).add(keyLightOffset);
  const size=1+(p.depth||0)*.19;
  avatar.scale.setScalar(size);
  for(const mesh of morphs) {
    for(const [key,i] of mesh.controls){
      const amount=p[key]||0;
      const mouthScale=key==='Jaw Open' ? .56 : ['A','E','O'].includes(key) ? .78 : ['I','U'].includes(key) ? .86 : 1;
      mesh.morphTargetInfluences[i]=key.startsWith('Blink ')?amount*.13:key.startsWith('Wide ')?amount*.83:amount*mouthScale;
    }
  }
  camera.getWorldDirection(eyeViewDirection).negate();
  eyeViewDirection.applyQuaternion(eyeViewRotation.copy(headGoal).invert());
  const lateral=eyeViewDirection.z/Math.max(.001,Math.hypot(eyeViewDirection.x,eyeViewDirection.z));
  for(const [side,trackSide] of [['L','Left'],['R','Right']]){
    eyes[side].view(lateral);
    eyes[side].update(p['Gaze X '+trackSide]??p['Gaze X']??0,p['Gaze Y '+trackSide]??p['Gaze Y']??0,p['Blink '+side]||0,dt,p['Wide '+side]||0);
  }
  if(!orbitCenter)return;
  for(const motion of motions){
    const {obj,phase,ink}=motion;
    const theta=time*(ink?1.47:.61)+phase;
    const radius=ink?.285+.031*Math.sin(time*2.7+phase):.195+.022*Math.sin(theta*2+phase);
    const height=ink? .039+.075*Math.sin(theta*.91+phase):.062+.045*Math.sin(theta+phase);
    orbitOffset.copy(orbitCenter)
      .addScaledVector(orbitAxes.x,Math.cos(theta)*radius*.68)
      .addScaledVector(orbitAxes.z,Math.sin(theta)*radius)
      .addScaledVector(orbitAxes.y,height);
    if(!motion.started || dt>.14){
      obj.position.copy(orbitOffset);motion.started=true;
    }else if(ink){
      // Viscous droplets follow slightly behind the orbit and stretch with velocity.
      orbitNormal.copy(orbitOffset).sub(obj.position);
      motion.velocity.addScaledVector(orbitNormal,dt*30).multiplyScalar(Math.exp(-dt*6));
      obj.position.addScaledVector(motion.velocity,dt);
      const stretch=clamp(motion.velocity.length()*1.4,0,.40);
      obj.scale.copy(motion.scale);
      obj.scale.x*=1+stretch;
      obj.scale.y*=1-stretch*.35;
      obj.scale.z*=1-stretch*.23;
    }else{
      obj.position.lerp(orbitOffset,1-Math.exp(-dt*12));
      obj.quaternion.copy(motion.rotation).multiply(axisTurn(.115*Math.sin(theta+.4),.15*Math.sin(theta*.8),.12*Math.cos(theta)));
    }
  }
}

const avatarVersion=new URL(import.meta.url).searchParams.get('v');
const avatarUrl=new URL('avatar.glb.gz',assets);
if(avatarVersion)avatarUrl.searchParams.set('v',avatarVersion);
let avatarRevision;
async function readAvatarRevision(){
  const response=await fetch(avatarUrl,{method:'HEAD',cache:'no-store'});
  return response.ok?response.headers.get('ETag'):null;
}
const avatarUpdate=$('avatarUpdate');
avatarUpdate.onclick=()=>{
  if(!recorder.recording) location.reload();
};
async function watchAvatarRevision(){
  if(document.hidden||!avatarRevision)return;
  try {
    const current=await readAvatarRevision();
    if(!current||current===avatarRevision)return;
    if(!recorder.recording&&!stream&&!worker&&button.textContent!=='停止'){
      location.reload();
    }else{
      avatarUpdate.hidden=false;
      avatarUpdate.disabled=Boolean(recorder.recording);
      avatarUpdate.textContent=recorder.recording?'録画後に更新できます':'更新モデルを開く';
    }
  }catch{/* Keep running the current model if the local server is restarting. */}
}
async function loadAvatar() {
  avatarRevision=await readAvatarRevision().catch(()=>null);
  const loader=new GLTFLoader();
  const [file,collider,...maps]=await Promise.all([fetch(avatarUrl).then(async response=>{
      if(!response.ok)throw Error('モデルを取得できません');
      if(!('DecompressionStream' in window))throw Error('このブラウザーはモデルの軽量転送に対応していません');
      const decoded=await new Response(response.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
      return loader.parseAsync(decoded,new URL('.',avatarUrl).href);
    }),
    fetch(new URL('garment.json',assets)).then(response=>{
      if(!response.ok)throw Error('服の衝突面を読み込めません');
      return response.json();
    }),
    ...['lash','iris','aperture'].map(loadImage)]);
  const art=Object.fromEntries(['lash','iris','aperture'].map((name,i)=>[name,maps[i]]));
  eyes.L=eyeMaterial(art,'L');eyes.R=eyeMaterial(art,'R');
  avatar=file.scene;scene.add(avatar);avatar.updateMatrixWorld(true);
  const hairDetail=hairTextures(), weave=fabricNormal(), ribbons=[];
  const fineStrands=new T.MeshBasicMaterial({
    name:'HairDetail',map:hairDetail.pigment,color:0xe5e4ef,side:T.DoubleSide
  });
  const flyawayStrands=new T.MeshBasicMaterial({
    name:'HairDetailFlyaway',color:0xf1eff7,side:T.DoubleSide
  });
  const fineHairTints={
    HairDetailShadow:0xc9c7d4,
    HairDetailSilver:0xe2e1ec,
    HairDetailSilk:0xf1eff7,
    HairDetailFlyaway:0xf1eff7
  };
  function meshesForRole(obj,role,attributes){
    const meshes=[];
    obj.traverse(child=>{
      if(child.isMesh&&attributes.every(name=>child.geometry?.getAttribute(name)))meshes.push(child);
    });
    if(!meshes.length)throw Error(`モデルの「${obj.name}」に${role}用の形状データがありません`);
    return meshes;
  }
  let source,hairGuides;
  avatar.traverse(obj=>{
    if(obj.userData.softHair)hairGuides=JSON.parse(obj.userData.softHair);
    if(obj.isBone) {
      bones[obj.name]=obj;
      const parentWorld=obj.parent.getWorldQuaternion(new T.Quaternion());
      base[obj.name]={local:obj.quaternion.clone(),parentWorld,parentInverse:parentWorld.clone().invert()};
    }
    if(obj.morphTargetDictionary) {
      obj.controls=Object.entries(obj.morphTargetDictionary);
      morphs.push(obj);
    }
    if(obj.isSkinnedMesh)obj.frustumCulled=false;
    const role=obj.userData.motion;
    if(role==='mouthFlow')source=meshesForRole(obj,role,['position'])[0];
    if(role?.startsWith('ribbon'))ribbons.push(...meshesForRole(obj,role,['position','uv']));
    if(role?.startsWith('Mallow')||role?.startsWith('OrbitInk')){
      const phases={MallowHappy:0,MallowSad:Math.PI*2/3,MallowSleep:Math.PI*4/3};
      motions.push({obj,phase:phases[role]??Number(role.slice(8))*.81,ink:role.startsWith('OrbitInk'),velocity:new T.Vector3()});
    }
    if(obj.isMesh){
      if(Array.isArray(obj.material)){
        obj.material=obj.material.map(material=>material.name==='HairDetailFlyaway'?flyawayStrands:material);
      }else if(obj.material?.name==='HairDetailFlyaway'){
        obj.material=flyawayStrands;
      }
      if(obj.material?.name==='HairDetail')obj.material=fineStrands;
      const materials=Array.isArray(obj.material)?obj.material:[obj.material];
      const hair=materials.some(m=>m.name==='HairSurface');
      const skin=materials.some(m=>m.name==='Skin'||m.name==='NeckSkin');
      const clothing=materials.some(m=>/^(パーカー|白シャツ|フード|Print|リブ)/.test(m.name));
      if(hair||skin||clothing){
        obj.userData.skin=skin;
        casters.push([obj,!obj.name.startsWith('パーカーの袖')]);
      }
      if(obj.name.startsWith('天使の輪｜平たい造形')||obj.parent?.name.startsWith('天使の輪｜平たい造形')){
        haloGlow.add(obj);
      }
      for(const m of materials){
        if(/^(パーカー|フード|白シャツ|Print|リブ|ポケット)/.test(m.name)){
          if(m.name==='Print'){
            m.color.setRGB(.43,.43,.45);
            normalizePrintBackground(m);
          }
          else if(m.name.startsWith('リブ'))m.color.setRGB(.31,.33,.37);
          else if(m.name.startsWith('白シャツ'))m.color.setRGB(.43,.43,.45);
          else{
            m.color.setRGB(.43,.43,.45);
          }
          m.vertexColors=false;
          m.metalness=0;
          m.roughness=.92;
          m.needsUpdate=true;
        }
        if(m.name==='HairSurface'||m.name.startsWith('HairDetail')){
          const isSurface=m.name==='HairSurface';
          if(isSurface){obj.castShadow=true;obj.receiveShadow=true;}
          if(isSurface){
            m.map=null;
            m.normalMap=null;
            m.color.setHex(0xebeefa);
            m.roughness=.86;
            m.emissiveIntensity=.03;
            if(m.isMeshPhysicalMaterial){
              m.anisotropy=.18;
              m.anisotropyRotation=Math.PI/2;
              m.specularIntensity=.14;
            }
            m.needsUpdate=true;
          }
          if(!isSurface){
            if(m.name!=='HairDetailFlyaway'){
              m.visible=false;
              continue;
            }
            m.color.setHex(fineHairTints[m.name]??0xe5e4ef);
            m.roughness=.88;
            m.emissive?.setRGB(0,0,0);
            m.emissiveIntensity=0;
            m.transparent=true;
            m.opacity=.42;
            m.depthWrite=true;
            m.side=T.DoubleSide;
            m.needsUpdate=true;
            if(m.isMeshPhysicalMaterial){
              m.anisotropy=.28;
              m.specularIntensity=.28;
            }
          }
        }
        if(m.name==='Skin'||m.name==='NeckSkin'){
          obj.receiveShadow=true;
          if(!m.userData.softSkin){
            m.color.setRGB(...(m.name==='Skin'?[.94,.91,.89]:[.85,.80,.77]));
            if(m.emissive){
              m.emissive.setRGB(.29,.24,.225);
              m.emissiveIntensity=.10;
            }
            m.roughness=.77;
            softenSkin(m);
            m.userData.softSkin=true;
          }
        }
        if((m.name==='Print'||/^(パーカー|フード|白シャツ)/.test(m.name))&&!m.normalMap){
          m.normalMap=weave;
          const scale=m.name.startsWith('白シャツ')?.01:.015;
          m.normalScale.set(scale,scale);
          m.needsUpdate=true;
        }
        if((m.name==='Print'||/^(パーカー|フード|白シャツ|リブ)/.test(m.name))&&!m.userData.contactShadow){
          deepenClothShadows(m);
          m.userData.contactShadow=true;
          m.needsUpdate=true;
        }
        if(m.name==='Print'){m.alphaTest=0;m.transparent=false;m.depthWrite=true;m.needsUpdate=true;}
      }
    }
    if(role?.startsWith('eye')){
      const eye=eyes[role.at(-1)];
      for(const mesh of meshesForRole(obj,role,['uv'])){
        eye.attach(mesh);
        mesh.material=eye.mat;mesh.renderOrder=3;
        mesh.castShadow=false;mesh.receiveShadow=false;
      }
    }
  });
  // Bring the baked arm pose down to a relaxed position beside the body.
  rotate('UpperArmL',axisTurn(-.88,0,0));rotate('UpperArmR',axisTurn(.88,0,0));
  if(bones.Head){
    const head=bones.Head;
    orbitCenter=head.worldToLocal(new T.Vector3(.027,2.108,0));
    const inverse=head.getWorldQuaternion(new T.Quaternion()).invert();
    orbitAxes.x.set(1,0,0).applyQuaternion(inverse);
    orbitAxes.y.set(0,1,0).applyQuaternion(inverse);
    orbitAxes.z.set(0,0,1).applyQuaternion(inverse);
    for(const motion of motions){
      head.attach(motion.obj);
      motion.rotation=motion.obj.quaternion.clone();
      motion.scale=motion.obj.scale.clone();
    }
  }
  avatar.updateMatrixWorld(true);
  const haloRoot=avatar.getObjectByName('天使の輪｜平たい造形');
  if(haloRoot&&bones.Halo){
    haloRoot.updateWorldMatrix(true,true);bones.Halo.updateWorldMatrix(true,false);
    const direction=new T.Vector3();camera.getWorldDirection(direction);
    const screenRight=new T.Vector3().crossVectors(direction,camera.up).normalize();
    const vertex=new T.Vector3(),anchor=new T.Vector3();let farthest=-Infinity;
    const haloMeshes=[];
    haloRoot.traverse(obj=>{if(obj.isMesh&&obj.geometry?.getAttribute('position'))haloMeshes.push(obj);});
    for(const haloMesh of haloMeshes){
      const position=haloMesh.geometry.getAttribute('position');
      for(let i=0;i<position.count;i++){
        haloMesh.getVertexPosition(i,vertex);haloMesh.localToWorld(vertex);
        const projection=vertex.dot(screenRight);
        if(projection>farthest){farthest=projection;anchor.copy(vertex);}
      }
    }
    if(farthest>-Infinity)haloPull=new HaloPull(scene,bones.Halo,bones.Halo.worldToLocal(anchor),.245);
  }
  garment=new GarmentMotion({scene,chest:bones.Chest,source,ribbons,collider});
  hands=new HandDrag(bones);
  softHair=new SoftHair(bones.Head,bones,hairGuides||[]);
  if(bones.Halo){
    const bounce=new T.PointLight(0xffcb87,.24,.96,2);
    bounce.position.copy(bones.Halo.worldToLocal(new T.Vector3(.018,1.79,0)));
    bones.Halo.add(bounce);
  }
  recorder.ready();
  updateShadows();
  $('notice').hidden=true;button.disabled=false;
}

let stream, worker, pending=false, session=0, lastFrame=0, lastVideo=-1, lastFace=0, freezePose=false;
let samples=[], neutral, shoulderBase, target={}, current={};
const blinkState=[{closed:false,until:0,candidateSince:null},{closed:false,until:0,candidateSince:null}];
function resetBlinks(){
  for(const eye of blinkState){eye.closed=false;eye.until=0;eye.candidateSince=null;}
}
function detectBlink(index,confidence,aperture,now){
  const eye=blinkState[index];
  const full=confidence>=.64 || (aperture!=null && aperture<=.25);
  const reopened=confidence<.37 && (aperture==null || aperture>.52);
  if(full&&!eye.closed){
    eye.candidateSince??=now;
    if(now-eye.candidateSince>=40){eye.closed=true;eye.until=now+54;}
  }else if(!eye.closed)eye.candidateSince=null;
  else if(eye.closed&&reopened&&now>=eye.until)eye.closed=false;
  if(eye.closed)return 1;
  const motion=T.MathUtils.smoothstep(confidence,.18,.78);
  const gap=aperture==null?0:1-T.MathUtils.smoothstep(aperture,.36,.80);
  return Math.min(.92,Math.max(motion,gap));
}
const targetHead=new T.Quaternion();
const mat4=new T.Matrix4();
const videoOptions = {width:{ideal:640},height:{ideal:480},frameRate:{ideal:24,max:30}};
function resetTracking() {
  resetBlinks();
  samples=[];neutral=null;shoulderBase=null;target={};targetHead.identity();lastFace=0;
  hands?.releaseAll();
  hands?.resetOrientation();
  status.textContent='正面を向いて、力を抜いてください';
}
$('calibrate').onclick=resetTracking;
function trackingRotation(values){
  mat4.set(...values);
  return new T.Quaternion().setFromRotationMatrix(new T.Matrix4().extractRotation(mat4)).normalize();
}
const smoothInput=(value,limit)=>clamp(value,-limit,limit);
function solve(packet, now){
  if(!packet.face){
    status.textContent=neutral?'顔を探しています':'顔を中央に映してください';
    hands?.releaseAll();
    return;
  }
  const q=trackingRotation(packet.matrix);
  if(!neutral){
    const shoulder=packet.shoulder;
    samples.push({q,head:packet.face,scores:packet.scores,shoulder,eyes:packet.eyes,apertures:packet.apertures,mouth:packet.mouth});
    if(samples.length<14){status.textContent='正面を設定中 '+samples.length+' / 14';return;}
    const middle=key=>{
      const values=samples.map(s=>s.scores[key]||0).sort((a,b)=>a-b);
      return values[Math.floor(values.length/2)];
    };
    const scores=Object.fromEntries(Object.keys(packet.scores).map(k=>[k,middle(k)]));
    const eyes=packet.eyes&&packet.eyes.map((_,i)=>samples.map(s=>s.eyes?.[i]||packet.eyes[i]).sort((a,b)=>a-b)[7]);
    const head=packet.face.map((_,i)=>samples.map(s=>s.head[i]).sort((a,b)=>a-b)[7]);
    const average=samples[0].q.clone();
    samples.slice(1).forEach((s,i)=>average.slerp(s.q,1/(i+2)));
    // Estimate the open aperture from the wider calibration frames to reject incidental blinks.
    const apertures=packet.apertures?.map((_,i)=>{
      const values=samples.map(s=>s.apertures?.[i]).filter(Number.isFinite).sort((a,b)=>a-b);
      const open=values[Math.floor((values.length-1)*.78)];
      return Math.max(.125,open||.18);
    });
    const median=values=>{
      const sorted=values.filter(Number.isFinite).sort((a,b)=>a-b);
      return sorted.length?sorted[Math.floor(sorted.length/2)]:0;
    };
    const mouth=packet.mouth?{
      aperture:median(samples.map(s=>s.mouth?.aperture)),
      width:median(samples.map(s=>s.mouth?.width))
    }:null;
    neutral={q:average.invert(),head,scores,eyes,apertures,mouth};
    if(shoulder)shoulderBase=shoulder;
    samples=[];
  }
  lastFace=now;
  const rel=q.multiply(neutral.q);
  const rotation=new T.Euler().setFromQuaternion(rel,'YXZ');
  const bounded=axisTurn(-smoothInput(rotation.x,.5),smoothInput(rotation.y,.98),smoothInput(rotation.z,.54));
  targetHead.copy(screenBasis).multiply(bounded).multiply(screenBasis.clone().invert());
  const [x,y,span]=packet.face, [nx,ny,ns]=neutral.head;
  const depth=smoothInput(span/(ns*Math.max(.72,Math.cos(rotation.y)))-1,.38);
  const b=packet.shoulder;
  if(!shoulderBase&&b)shoulderBase=b;
  const [roll,yaw,width]=shoulderBase||[0,0,1];
  target={
    x:smoothInput(x-nx,.35),y:smoothInput(y-ny,.29),depth,
    tilt:b?smoothInput(b[0]-roll,.32)*.73:rotation.z*.21,
    twist:b?smoothInput(b[1]-yaw,.5)*.73:rotation.y*.23,
    lean:b?smoothInput((depth-(b[2]/width-1))*.45,.17):rotation.x*.15
  };
  const score=(key,gain=1)=>clamp(((packet.scores[key]||0)-(neutral.scores[key]||0))*gain);
  const turn=Math.max(Math.abs(rotation.y),Math.abs(new T.Euler().setFromQuaternion(trackingRotation(packet.matrix),'YXZ').y)*.76);
  const wideTrust=1-T.MathUtils.smoothstep(turn,.22,.48);
  const farEye=packet.eyes&&neutral.eyes
    ? (packet.eyes[0]/neutral.eyes[0]<packet.eyes[1]/neutral.eyes[1]?'Left':'Right')
    : null;
  const sides=['Left','Right'];
  const signals=sides.map((side,i)=>{
    const raw=Number(packet.scores['eyeBlink'+side])||0;
    const baseline=Math.min(.26,neutral.scores['eyeBlink'+side]||0);
    const confidence=Math.max(0,raw-baseline,raw*.79);
    const gap=packet.apertures?.[i],open=neutral.apertures?.[i];
    return {confidence,aperture:Number.isFinite(gap)&&open?gap/open:null};
  });
  const blinks=signals.map(({confidence,aperture},i)=>{
    // At sharp turns the visible eye is a better cue than a compressed far eye.
    if(sides[i]===farEye&&wideTrust<.15){
      confidence=signals[1-i].confidence;
      aperture=signals[1-i].aperture;
    }
    return detectBlink(i,confidence,aperture,now);
  });
  const gapWide=signals.every(s=>s.aperture!=null)
    ? T.MathUtils.smoothstep(Math.min(...signals.map(s=>s.aperture)),1.08,1.37):0;
  const bilateralWide=Math.max(gapWide,Math.min(score('eyeWideLeft',2.05),score('eyeWideRight',2.05)));
  for(const [side,suffix] of [['Left','L'],['Right','R']]){
    const blink=blinks[side==='Left'?0:1];
    const smile=score('mouthSmile'+side,1.44),frown=score('mouthFrown'+side,2.13);
    const tense=score('browDown'+side,1.64),sad=score('browInnerUp',1.45)*(1-score('browOuterUp'+side));
    target['Blink '+suffix]=blink;
    target['Smile '+suffix]=Math.max(0,smile-frown);
    target['Frown '+suffix]=Math.max(0,frown-smile);
    target['Squint '+suffix]=Math.max(score('eyeSquint'+side,1.08),smile*.33)*(1-blink);
    target['Wide '+suffix]=bilateralWide*wideTrust*(1-blink);
    target['Brow In '+suffix]=tense;
    target['Brow Sad '+suffix]=sad*(1-tense);
    target['Brow Up '+suffix]=score('browOuterUp'+side,1.45)*(1-tense)*(1-sad);
  }
  for(const [side,suffix] of [['Left','L'],['Right','R']]){
    const horizontal=side==='Left'
      ? score('eyeLookOutLeft')-score('eyeLookInLeft')
      : score('eyeLookInRight')-score('eyeLookOutRight');
    const vertical=score('eyeLookUp'+side)-score('eyeLookDown'+side);
    target['Gaze X '+side]=smoothInput(horizontal*1.2,1);
    target['Gaze Y '+side]=smoothInput(vertical*1.2,1);
  }
  target['Gaze X']=(target['Gaze X Left']+target['Gaze X Right'])*.5;
  target['Gaze Y']=(target['Gaze Y Left']+target['Gaze Y Right'])*.5;
    const mouthTurnTrust=1-T.MathUtils.smoothstep(Math.abs(rotation.y),.34,.94);
    const measuredGap=packet.mouth&&neutral.mouth
      ? clamp((packet.mouth.aperture-neutral.mouth.aperture-.006)*4.1)*mouthTurnTrust:0;
    const jaw=clamp(Math.max(score('jawOpen',2.55),measuredGap));
  const round=Math.max(score('mouthPucker',1.32),score('mouthFunnel',1.36));
  const widthMotion=packet.mouth&&neutral.mouth?.width>0
    ? clamp((packet.mouth.width/neutral.mouth.width-1-.012)*1.8)*mouthTurnTrust:0;
  const wide=clamp(Math.max(score('mouthStretchLeft',1.65),score('mouthStretchRight',1.65),widthMotion));
  const close=Math.max(score('mouthClose',1.55),score('mouthPressLeft',1.25),score('mouthPressRight',1.25));
  const smile=Math.max(score('mouthSmileLeft',.42),score('mouthSmileRight',.42));
  const a=clamp(jaw*.92*(1-round*.48));
  const e=clamp((jaw*.58+wide*.28)*(1-round));
  const o=clamp(round*(.72+jaw*.32));
  const u=clamp(round*(1-jaw*.48));
  const i=clamp((wide*.88+smile*.14)*(1-round)*(1-jaw*.68));
  const m=clamp(.72+close*.30-jaw*.74-round*.68-wide*.63);
  Object.assign(target,{'Jaw Open':jaw,A:a,E:e,O:o,U:u,I:i,M:m});
  let armTracked=false;
  if(packet.arms&&hands){
    for(const side of ['L','R']){
      if(heldHands.has(side))continue;
      const wrist=packet.arms[side]?.wrist;
      if(wrist&&wrist[3]>=.55){
        // Pose landmarks use the unmirrored camera image; the avatar canvas is not mirrored.
        const x=wrist[0]*2-1;
        const y=1-wrist[1]*2;
        hands.track(side,x,y,camera,packet.arms[side],screenBasis);
        armTracked=true;
      }else{
        hands.release(side);
      }
    }
  }else if(hands){
    hands.releaseAll();
  }
  const label=armTracked?'顔 ＋ 肩・腕を追従中':b?'顔 ＋ 肩を追従中':'顔を追従中';
  if(status.textContent!==label)status.textContent=label;
}
async function listCameras(){
  const selected=$('device').value;
  const devices=await navigator.mediaDevices.enumerateDevices();
  const cameras=devices.filter(d=>d.kind==='videoinput'&&d.deviceId);
  $('device').replaceChildren(new Option('標準カメラ',''));
  cameras.forEach((d,i)=>$('device').append(new Option(d.label||'カメラ '+(i+1),d.deviceId)));
  if(cameras.some(d=>d.deviceId===selected))$('device').value=selected;
}
function stop(message='待機中'){
  const wasTracking=!!stream||!!worker||!!mainTracker;
  session++;
  if(worker)worker.terminate();
  worker=null;pending=false;
  hands?.releaseAll();
  mainTracker?.close();mainTracker=null;mainFrameCanvas=null;mainFrameContext=null;
  stream?.getTracks().forEach(track=>track.stop());
  stream=null;video.pause();video.srcObject=null;video.classList.remove('on');
  button.textContent='カメラ開始';button.disabled=!avatar;$('calibrate').disabled=true;
  resetBlinks();
  // Retain the last tracked pose when the camera is stopped. The idle sway is
  // only used before tracking begins or while the user has never tracked.
  if(wasTracking)freezePose=true;
  lastFace=0;neutral=null;status.textContent=message;
}
function friendly(error){
  if(error.name==='NotAllowedError')return 'カメラを許可してください。Macの「プライバシーとセキュリティ」でもChromeのカメラ許可を確認できます。';
  if(error.name==='NotFoundError')return '利用できるカメラが見つかりません。';
  if(error.name==='NotReadableError')return 'カメラを開けません。他のアプリのカメラ使用を止めてから試してください。';
  return 'カメラを開始できませんでした。'+(error.message?' '+error.message:'');
}
async function start(){
  const id=++session;
  button.textContent='停止';
  status.textContent='カメラの許可を待っています';
  try {
    const deviceId=$('device').value;
    const input=await navigator.mediaDevices.getUserMedia({audio:false,video:{...videoOptions,
      ...(deviceId?{deviceId:{exact:deviceId}}:{facingMode:'user'})}});
    if(id!==session){input.getTracks().forEach(t=>t.stop());return;}
    stream=input;
    freezePose=false;
    for(const track of stream.getVideoTracks())track.onended=()=>stop('カメラが切断されました');
    video.srcObject=stream;await video.play();
    if(id!==session)return;
    video.classList.add('on');
    listCameras().catch(console.warn);
    status.textContent='顔トラッキングを準備しています';
    if(typeof OffscreenCanvas!=='function'||typeof createImageBitmap!=='function'){
      await startMainTracker(id);
      return;
    }
    worker=new Worker('./tracker.js?v=20261219-0929');
    const active=worker;
    worker.onerror=event=>{
      if(worker!==active)return;
      if(/document|OffscreenCanvas/i.test(event.message||''))startMainTracker(id).catch(error=>stop('トラッキングを起動できません。'+error.message));
      else stop('トラッキングを起動できません。'+event.message);
    };
    worker.onmessage=({data})=>{
      if(worker!==active)return;
      if(data.type==='ready'){
        $('calibrate').disabled=false;resetTracking();lastFrame=0;lastVideo=-1;
        requestAnimationFrame(now=>captureFrame(now,active));
      }else if(data.type==='tracking'){
        pending=false;solve(data,performance.now());
      }else if(data.type==='error'){
        if(/document|OffscreenCanvas/i.test(data.message||''))startMainTracker(id).catch(error=>stop('トラッキングを起動できません。'+error.message));
        else stop('トラッキングを停止しました。'+data.message);
      }
    };
    const taskCanvas=new OffscreenCanvas(1,1);
    worker.postMessage({type:'init',lite:compactDevice,canvas:taskCanvas},[taskCanvas]);
  }catch(error){if(id===session)stop(friendly(error));}
}
async function startMainTracker(id){
  if(id!==session)return;
  if(worker){worker.terminate();worker=null;}
  status.textContent='スマホ向け顔追跡を準備しています';
  const {createFaceTracker}=await import('./tracker-core.js?v=20261219-0929');
  const taskCanvas=document.createElement('canvas');taskCanvas.width=1;taskCanvas.height=1;
  const tracker=await createFaceTracker({lite:compactDevice,canvas:taskCanvas});
  if(id!==session){tracker.close();return;}
  mainTracker=tracker;
  mainFrameCanvas=document.createElement('canvas');
  mainFrameCanvas.width=640;mainFrameCanvas.height=480;
  mainFrameContext=mainFrameCanvas.getContext('2d',{alpha:false});
  $('calibrate').disabled=false;resetTracking();lastFrame=0;lastVideo=-1;
  requestAnimationFrame(now=>captureMainFrame(now,id));
}
async function captureFrame(now,active){
  if(active!==worker||!stream)return;
  requestAnimationFrame(now=>captureFrame(now,active));
  if(pending||now-lastFrame<41||video.currentTime===lastVideo||video.readyState<2)return;
  pending=true;lastFrame=now;lastVideo=video.currentTime;
  try{
    const w=Math.min(640,video.videoWidth),h=Math.round(video.videoHeight*w/video.videoWidth);
    const bitmap=await createImageBitmap(video,{resizeWidth:w,resizeHeight:h});
    if(worker!==active){bitmap.close();return;}
    active.postMessage({type:'frame',bitmap,time:now},[bitmap]);
  }catch(error){if(active===worker){pending=false;console.warn(error);}}
}
function captureMainFrame(now,activeSession){
  if(activeSession!==session||!stream||!mainTracker)return;
  requestAnimationFrame(next=>captureMainFrame(next,activeSession));
  if(pending||now-lastFrame<66||video.currentTime===lastVideo||video.readyState<2)return;
  pending=true;lastFrame=now;lastVideo=video.currentTime;
  try{
    const width=Math.min(640,video.videoWidth),height=Math.max(1,Math.round(video.videoHeight*width/video.videoWidth));
    if(mainFrameCanvas.width!==width||mainFrameCanvas.height!==height){mainFrameCanvas.width=width;mainFrameCanvas.height=height;}
    mainFrameContext.drawImage(video,0,0,width,height);
    const result=mainTracker.track(mainFrameCanvas,now);
    pending=false;solve(result,performance.now());
  }catch(error){pending=false;stop('顔追跡を続けられません。'+error.message);}
}
button.onclick=()=>stream||worker||button.textContent==='停止'?stop():start();
$('device').onchange=()=>{if(stream||worker){stop();start();}};
navigator.mediaDevices?.addEventListener('devicechange',()=>listCameras().catch(console.warn));
listCameras().catch(()=>{});

let lastDraw=0,nextDraw=0,lastInterval=0,bodyRoll=0,hoodLag=0;
function animate(now){
  requestAnimationFrame(animate);
  if(!avatar)return;
  // Advance on a stable display-frame schedule. 60 by default, or the recording rate.
  const interval=1000/(recordSize?.fps||60);
  if(lastInterval!==interval||!lastDraw){nextDraw=now;lastInterval=interval;}
  if(now+1.6<nextDraw)return;
  nextDraw=Math.max(nextDraw+interval,now-interval*.20);
  const dt=clamp(lastDraw?(now-lastDraw)/1000:interval/1000,.006,.072);
  lastDraw=now;
  if(stream&&lastFace&&now-lastFace>310){target={};targetHead.identity();}
  const pose={...target};
  const expression=presets[preset];
  const speech=Math.max(...['A','I','U','E','O'].map(k=>pose[k]||0));
  for(const [key,value] of Object.entries(expression)){
    if(key.length===1)pose[key]=(pose[key]||0)+value*clamp(1-speech*1.8);
    else pose[key]=Math.max(pose[key]||0,value);
  }
  const vowelKeys=['A','I','U','E','O','M'];
  const total=Math.max(1,vowelKeys.reduce((sum,key)=>sum+(pose[key]||0),0));
  for(const key of vowelKeys)pose[key]=(pose[key]||0)/total;
  if(!stream&&!freezePose&&preset==='自然'){
    const t=now/1000;
    const blink=Math.pow(Math.max(0,Math.cos(t*1.21)),140);
    pose['Blink L']=pose['Blink R']=blink;
    pose.tilt=.024*Math.sin(t*1.25);
    targetHead.copy(axisTurn(.020*Math.sin(t),.060*Math.sin(t*.8),.011*Math.cos(t)));
  }
  for(const k of new Set([...Object.keys(current),...Object.keys(pose)])){
    const amount=pose[k]||0;
    if(k.startsWith('Blink')&&amount>=.995){
      current[k]=1;
      continue;
    }
    const previous=current[k]||0;
    const mouthKey=['Jaw Open','Smile L','Smile R','Frown L','Frown R'].includes(k);
    const hz=k.startsWith('Blink')?33:mouthKey?19:k.length===1?17+8*Math.abs(amount-previous):10;
    current[k]=previous+(amount-previous)*(1-Math.exp(-hz*dt));
  }
  headFiltered.slerp(targetHead,1-Math.exp(-20*dt));
  headGoal.slerp(headFiltered,1-Math.exp(-24*dt));
  const lean=current.tilt||0;
  bodyRoll+=(lean-bodyRoll)*dt*5;
  hoodLag+=(clamp((bodyRoll-lean)*6,-.65,.65)-hoodLag)*dt*8;
  current['布の横揺れ']=hoodLag*.65;
  current['背面のたわみ']=clamp((current.lean||0)*.9,-.22,.22);
  drive(current,now/1000,dt);
  avatar.updateMatrixWorld(true);
  haloPull?.update(dt);
  hands.update(dt);
  softHair.update(dt);
  garment.update(dt);
  haloGlow.render(camera);
  recorder.update();
}
addEventListener('pagehide',()=>{recorder.finish();stop();});
loadAvatar().then(()=>{
  requestAnimationFrame(animate);
  setInterval(watchAvatarRevision,1800);
}).catch(error=>{
  $('notice').textContent='モデルを読み込めませんでした。'+error.message;console.error(error);
});
