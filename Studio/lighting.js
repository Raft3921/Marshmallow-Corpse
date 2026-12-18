import * as T from 'three';

// PCSS for the studio's orthographic directional light. Depth is linear in
// this projection, so blocker/receiver separation directly controls penumbra.
export function installContactShadows(){
  const chunk=T.ShaderChunk.shadowmap_pars_fragment;
  const original='shadow = step( shadowCoord.z, depth );';
  if(!chunk.includes(original))throw new Error('Unsupported shadow shader');
  T.ShaderChunk.shadowmap_pars_fragment=chunk.replace(original,`
    vec2 texel = 1.0 / shadowMapSize;
    float softness = abs(shadowRadius);
    float searchRadius = max(1.2, softness * 1.1) * shadowMapSize.x / 1024.0;
    float blockerDepth = 0.0;
    float blockers = 0.0;
    for(int i=0; i<4; i++){
      float a = float(i) * 2.39996323;
      vec2 offset = vec2(cos(a),sin(a))*sqrt((float(i)+0.5)/4.0);
      float sampleDepth = texture2D(shadowMap,shadowCoord.xy+offset*texel*searchRadius).r;
      if(sampleDepth < shadowCoord.z){
        blockerDepth += sampleDepth;
        blockers += 1.0;
      }
    }
    if(blockers > 0.0 || depth < shadowCoord.z){
      float averageDepth = blockers > 0.0 ? blockerDepth/blockers : depth;
      // The orthographic depth range is 9.65 model units. A close blocker
      // yields a narrow penumbra; distant blockers have wider soft edges.
      float separation = max(0.0,shadowCoord.z-averageDepth)*9.65;
      float radius = clamp(0.45 + separation*softness*2.4,0.45,softness*1.2+0.65);
      radius *= shadowMapSize.x/1024.0;
      shadow = 0.0;
      for(int i=0; i<12; i++){
        float a = float(i)*2.39996323;
        vec2 offset = vec2(cos(a),sin(a))*sqrt((float(i)+0.5)/12.0);
        float sampleDepth = texture2D(shadowMap,shadowCoord.xy+offset*texel*radius).r;
        shadow += step(shadowCoord.z,sampleDepth);
      }
      shadow /= 12.0;
      if(shadowRadius < 0.0)shadow = smoothstep(0.28,0.72,shadow);
    }
  `);
}

const fullscreenVertex=`
  varying vec2 texCoord;
  void main() {
    texCoord = uv;
    gl_Position = vec4(position.xy, 0.0, 1.0);
  }
`;

const blurFragment=`
  uniform sampler2D source;
  uniform vec2 stepSize;
  varying vec2 texCoord;
  void main() {
    float light = texture2D(source, texCoord).r * .225;
    light += (texture2D(source, texCoord + stepSize).r +
              texture2D(source, texCoord - stepSize).r) * .191;
    light += (texture2D(source, texCoord + 2.0 * stepSize).r +
              texture2D(source, texCoord - 2.0 * stepSize).r) * .118;
    light += (texture2D(source, texCoord + 3.0 * stepSize).r +
              texture2D(source, texCoord - 3.0 * stepSize).r) * .055;
    light += (texture2D(source, texCoord + 4.0 * stepSize).r +
              texture2D(source, texCoord - 4.0 * stepSize).r) * .0235;
    gl_FragColor = vec4(vec3(light), 1.0);
  }
`;

const compositeFragment=`
  uniform sampler2D source;
  varying vec2 texCoord;
  void main() {
    float light = texture2D(source, texCoord).r;
    gl_FragColor = vec4(vec3(1.0, .67, .31), smoothstep(.0, .35, light) * .36);
  }
`;

const stageFragment=`
  uniform sampler2D stageColor;
  uniform sampler2D stageDepth;
  uniform vec2 pixelStep;
  uniform float distanceRange;
  uniform float nearPlane;
  uniform float aspect;
  uniform bool atmosphere;
  uniform vec3 chromaColor;
  varying vec2 texCoord;

  void main() {
    vec2 uv=texCoord;
    float rawDepth=texture2D(stageDepth,uv).r;
    vec4 stage=texture2D(stageColor,uv);
    float coverage=clamp(stage.a,0.0,1.0);
    bool back=coverage<.001;
    vec4 contact=vec4(0.0);
    vec4 outerContact=vec4(0.0);
    float contactDepth=1.0;
    float outerContactDepth=1.0;
    for(int y=-1;y<=1;y++){
      for(int x=-1;x<=1;x++){
        if(x==0&&y==0)continue;
        vec2 offset=vec2(float(x),float(y))*pixelStep;
        vec4 sampleColor=texture2D(stageColor,uv+offset);
        if(sampleColor.a>contact.a){
          contact=sampleColor;
          contactDepth=texture2D(stageDepth,uv+offset).r;
        }
        sampleColor=texture2D(stageColor,uv+offset*2.0);
        if(sampleColor.a>outerContact.a){
          outerContact=sampleColor;
          outerContactDepth=texture2D(stageDepth,uv+offset*2.0).r;
        }
      }
    }
    bool innerVisible=rawDepth+.0005>=contactDepth;
    bool outerVisible=rawDepth+.0005>=outerContactDepth;
    bool innerOutline=coverage<.12&&contact.a>.95&&innerVisible;
    bool outerOutline=coverage<.12&&!innerOutline&&outerContact.a>.95&&outerVisible;
    bool outsideOutline=innerOutline||outerOutline;
    vec3 outlineColor=contact.rgb/max(contact.a,.001)*.12;
    vec3 outerOutlineColor=outerContact.rgb/max(outerContact.a,.001)*.06;
    vec2 fromLight=(uv-vec2(.23,.67))*vec2(aspect,1.0);
    vec2 fromRim=(uv-vec2(.82,.39))*vec2(aspect,1.0);
    float warm=exp(-dot(fromLight,fromLight)*5.20);
    float cool=exp(-dot(fromRim,fromRim)*3.60);
    float lowHaze=exp(-pow((uv.y-.29)*2.55,2.0));
    vec3 night=vec3(.017,.014,.022);
    vec3 mist=vec3(.29,.24,.22)*warm + vec3(.105,.127,.174)*cool + vec3(.038,.035,.043)*lowHaze;
    vec3 background=night+mist*.33;
    if(back&&!atmosphere&&!outsideOutline){
      gl_FragColor=vec4(chromaColor,1.0);
      #include <colorspace_fragment>
      return;
    }
    vec3 color=background;
    if(!back){
      float depth=rawDepth*distanceRange+nearPlane;
      vec3 base=stage.rgb/max(coverage,.001);
      color=base;
      if(atmosphere){
        float depth=rawDepth*distanceRange+nearPlane;
        float airy=smoothstep(6.55,8.25,depth)*.065+warm*.082+cool*.032;
        color=mix(color,night+mist*.81,airy);
        color+=vec3(1.0,.65,.37)*warm*.019;
      }
    }
    if(atmosphere)color=mix(background,color,coverage);
    if(outsideOutline)color=innerOutline?outlineColor:outerOutlineColor;
    gl_FragColor=vec4(color,1.0);
    #include <tonemapping_fragment>
    if(!atmosphere&&!outsideOutline)gl_FragColor.rgb=mix(chromaColor,gl_FragColor.rgb,coverage);
    #include <colorspace_fragment>
  }
`;

export class StageLighting {
  constructor(){
    this.size=new T.Vector2();
    this.clear=new T.Color();
    this.target=new T.WebGLRenderTarget(1,1,{
      type:T.HalfFloatType,samples:2,depthBuffer:true,
      depthTexture:new T.DepthTexture(1,1,T.UnsignedIntType)
    });
    this.material=new T.ShaderMaterial({
      vertexShader:fullscreenVertex,fragmentShader:stageFragment,depthTest:false,depthWrite:false,
      uniforms:{
        stageColor:{value:this.target.texture},stageDepth:{value:this.target.depthTexture},
        pixelStep:{value:new T.Vector2()},distanceRange:{value:20},nearPlane:{value:.1},
        aspect:{value:1},atmosphere:{value:true},chromaColor:{value:new T.Color()}
      }
    });
  }
  render(renderer,scene,camera,quad,fullscreen,fullscreenCamera){
    renderer.getDrawingBufferSize(this.size);
    const {x:width,y:height}=this.size;
    if(this.target.width!==width||this.target.height!==height)this.target.setSize(width,height);
    const values=this.material.uniforms;
    const outlineStepPixels=2;
    values.pixelStep.value.set(outlineStepPixels/width,outlineStepPixels/height);
    values.distanceRange.value=camera.far-camera.near;
    values.nearPlane.value=camera.near;
    values.aspect.value=width/height;
    values.chromaColor.value.copy(scene.background);
    const background=scene.background;
    const alpha=renderer.getClearAlpha();
    renderer.getClearColor(this.clear);
    renderer.setRenderTarget(this.target);
    scene.background=null;
    renderer.setClearColor(0,0);
    try {
      renderer.render(scene,camera);
    } finally {
      scene.background=background;
      renderer.setClearColor(this.clear,alpha);
      renderer.setRenderTarget(null);
    }
    quad.material=this.material;
    renderer.render(fullscreen,fullscreenCamera);
  }
}
export class HaloGlow {
  constructor(renderer,scene){
    this.renderer=renderer;
    this.scene=scene;
    this.layer=7;
    this.rings=[];
    this.size=new T.Vector2();
    this.maskMaterial=new T.MeshBasicMaterial({color:0xffffff,side:T.DoubleSide,toneMapped:false});
    const options={minFilter:T.LinearFilter,magFilter:T.LinearFilter,depthBuffer:false};
    this.mask=new T.WebGLRenderTarget(1,1,options);
    this.work=new T.WebGLRenderTarget(1,1,options);
    this.fullscreen=new T.Scene();
    this.camera=new T.Camera();
    this.quad=new T.Mesh(new T.PlaneGeometry(2,2));
    this.quad.frustumCulled=false;
    this.fullscreen.add(this.quad);
    this.blur=new T.ShaderMaterial({
      vertexShader:fullscreenVertex,fragmentShader:blurFragment,
      uniforms:{source:{value:this.mask.texture},stepSize:{value:new T.Vector2()}},
      depthTest:false,depthWrite:false,toneMapped:false
    });
    this.composite=new T.ShaderMaterial({
      vertexShader:fullscreenVertex,fragmentShader:compositeFragment,
      uniforms:{source:{value:this.mask.texture}},transparent:true,blending:T.AdditiveBlending,
      depthTest:false,depthWrite:false,toneMapped:false
    });
    this.clear=new T.Color();
    this.stage=new StageLighting();
  }
  add(mesh){
    this.rings.push(mesh);
    mesh.layers.enable(this.layer);
    mesh.material=Array.isArray(mesh.material)?mesh.material.map(m=>m.clone()):mesh.material.clone();
    for(const material of Array.isArray(mesh.material)?mesh.material:[mesh.material]){
      if(!material.emissive)continue;
      const isEdge=material.name.includes('厚紙');
      material.emissive.set(isEdge?0xffad46:0xffce76);
      material.emissiveIntensity=isEdge?.45:1.23;
    }
  }
  render(camera){
    const renderer=this.renderer,scene=this.scene;
    this.stage.render(renderer,scene,camera,this.quad,this.fullscreen,this.camera);
    if(!this.rings.length)return;
    renderer.getDrawingBufferSize(this.size);
    const width=Math.max(1,Math.round(this.size.x/5)),height=Math.max(1,Math.round(this.size.y/5));
    if(this.mask.width!==width||this.mask.height!==height){
      this.mask.setSize(width,height);
      this.work.setSize(width,height);
    }
    const layerMask=camera.layers.mask,background=scene.background,material=scene.overrideMaterial;
    const clearAlpha=renderer.getClearAlpha();
    renderer.getClearColor(this.clear);
    const autoClear=renderer.autoClear,shadowUpdate=renderer.shadowMap.autoUpdate;
    renderer.shadowMap.autoUpdate=false;
    try{
      camera.layers.set(this.layer);
      scene.background=null;
      scene.overrideMaterial=this.maskMaterial;
      renderer.setClearColor(0,0);
      renderer.setRenderTarget(this.mask);
      renderer.clear();
      renderer.render(scene,camera);
      scene.background=background;
      scene.overrideMaterial=material;
      camera.layers.mask=layerMask;
      this.quad.material=this.blur;
      this.blur.uniforms.source.value=this.mask.texture;
      this.blur.uniforms.stepSize.value.set(1.6/width,0);
      renderer.setRenderTarget(this.work);
      renderer.render(this.fullscreen,this.camera);
      this.blur.uniforms.source.value=this.work.texture;
      this.blur.uniforms.stepSize.value.set(0,1.6/height);
      renderer.setRenderTarget(this.mask);
      renderer.render(this.fullscreen,this.camera);
      renderer.setRenderTarget(null);
      renderer.autoClear=false;
      this.quad.material=this.composite;
      renderer.render(this.fullscreen,this.camera);
    } finally {
      camera.layers.mask=layerMask;
      scene.background=background;
      scene.overrideMaterial=material;
      renderer.setRenderTarget(null);
      renderer.setClearColor(this.clear,clearAlpha);
      renderer.autoClear=autoClear;
      renderer.shadowMap.autoUpdate=shadowUpdate;
    }
  }
}
