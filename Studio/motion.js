import * as T from 'three';

const clamp=(value,lo,hi)=>Math.max(lo,Math.min(hi,value));
const fixedStep=1/120;
const down=new T.Vector3(0,-1,0);
const scratch=new T.Vector3(),scratch2=new T.Vector3();

export class HaloPull {
  constructor(scene,bone,anchorLocal,length=.245){
    this.bone=bone;
    this.anchorLocal=anchorLocal.clone();
    this.length=length;
    this.count=9;
    this.nodes=Array.from({length:this.count},(_,i)=>this.anchorLocal.clone().addScaledVector(down,length*i/(this.count-1)));
    this.previous=this.nodes.map(point=>point.clone());
    const vertices=this.count*6,positions=new Float32Array(vertices*3),indices=[];
    for(let row=0;row<this.count-1;row++)for(let side=0;side<6;side++){
      const a=row*6+side,b=row*6+(side+1)%6,c=b+6,d=a+6;
      indices.push(a,b,c,a,c,d);
    }
    this.ropeGeometry=new T.BufferGeometry();
    this.ropeGeometry.setAttribute('position',new T.BufferAttribute(positions,3).setUsage(T.DynamicDrawUsage));
    this.ropeGeometry.setIndex(indices);
    this.rope=new T.Mesh(this.ropeGeometry,new T.MeshPhysicalMaterial({color:0x3b3330,roughness:.42,metalness:.45}));
    this.rope.castShadow=true;
    const socket=new T.Mesh(new T.CylinderGeometry(.011,.014,.027,12),new T.MeshStandardMaterial({color:0xb69568,metalness:.72,roughness:.31}));
    socket.rotation.x=Math.PI/2;
    this.handle=new T.Mesh(new T.SphereGeometry(.022,20,14),new T.MeshPhysicalMaterial({color:0xd8c5a1,metalness:.32,roughness:.23,clearcoat:.78}));
    this.handle.castShadow=true;
    this.cap=new T.Mesh(new T.SphereGeometry(.010,12,8),new T.MeshStandardMaterial({color:0x9a805b,metalness:.74,roughness:.25}));
    this.group=new T.Group();
    this.group.add(this.rope,socket,this.handle,this.cap);
    scene.add(this.group);
    this.anchor=new T.Vector3();
    this.acceleration=new T.Vector3();
    this.tangent=new T.Vector3();
    this.side=new T.Vector3();
    this.normal=new T.Vector3();
  }
  update(dt){
    this.bone.updateWorldMatrix(true,false);
    this.anchor.copy(this.anchorLocal).applyMatrix4(this.bone.matrixWorld);
    const step=Math.min(.025,Math.max(0,dt));
    this.nodes[0].copy(this.anchor);this.previous[0].copy(this.anchor);
    for(let i=1;i<this.count;i++){
      const point=this.nodes[i],old=this.previous[i];
      scratch.copy(point).sub(old).multiplyScalar(.982);
      old.copy(point);point.add(scratch);
      point.y-=9.0*step*step;
      point.x+=Math.sin(performance.now()*.0014+i*.43)*.000018;
    }
    const segment=this.length/(this.count-1);
    for(let iteration=0;iteration<6;iteration++){
      this.nodes[0].copy(this.anchor);
      for(let i=1;i<this.count;i++){
        const a=this.nodes[i-1],b=this.nodes[i],delta=scratch.copy(b).sub(a);
        const distance=delta.length();
        if(distance<1e-8)continue;
        delta.multiplyScalar((distance-segment)/distance);
        b.addScaledVector(delta,i===1?-1:-.52);
        if(i>1)a.addScaledVector(delta,.48);
      }
    }
    const attr=this.ropeGeometry.getAttribute('position');
    for(let row=0;row<this.count;row++){
      const before=this.nodes[Math.max(0,row-1)],after=this.nodes[Math.min(this.count-1,row+1)];
      this.tangent.copy(after).sub(before).normalize();
      this.side.set(0,0,1).cross(this.tangent);
      if(this.side.lengthSq()<1e-6)this.side.set(1,0,0).cross(this.tangent);
      this.side.normalize();this.normal.crossVectors(this.tangent,this.side).normalize();
      for(let radial=0;radial<6;radial++){
        const angle=radial*Math.PI/3;
        scratch2.copy(this.side).multiplyScalar(Math.cos(angle)*.0032)
          .addScaledVector(this.normal,Math.sin(angle)*.0032);
        const index=row*6+radial,p=this.nodes[row].clone().add(scratch2);
        attr.setXYZ(index,p.x,p.y,p.z);
      }
    }
    attr.needsUpdate=true;this.ropeGeometry.computeVertexNormals();
    this.group.children[1].position.copy(this.anchor);
    this.handle.position.copy(this.nodes.at(-1));
    this.cap.position.copy(this.nodes.at(-1)).addScaledVector(this.tangent,-.012);
  }
}

class GarmentSurface {
  constructor(data,chest){
    this.data=data;
    this.chest=chest;
    this.bind=chest.matrixWorld.clone().invert();
    this.toWorld=new T.Matrix4();
    this.toRest=new T.Matrix4();
  }
  update(){
    this.toWorld.copy(this.chest.matrixWorld).multiply(this.bind);
    this.toRest.copy(this.toWorld).invert();
  }
  depth(y,z){
    const {rows,cols,bottom,top,left,right,depths}=this.data;
    if(y<bottom||y>top||z<left||z>right)return -.33;
    const u=(z-left)/(right-left)*(cols-1),v=(y-bottom)/(top-bottom)*(rows-1);
    const c=Math.min(cols-2,Math.floor(u)),r=Math.min(rows-2,Math.floor(v)),i=r*cols+c;
    const upper=T.MathUtils.lerp(depths[i],depths[i+1],u-c);
    const lower=T.MathUtils.lerp(depths[i+cols],depths[i+cols+1],u-c);
    return T.MathUtils.lerp(upper,lower,v-r);
  }
  pushOut(position,radius){
    scratch.copy(position).applyMatrix4(this.toRest);
    const depth=this.depth(scratch.y,scratch.z)+radius;
    if(scratch.x<depth){
      scratch.x=depth;
      position.copy(scratch).applyMatrix4(this.toWorld);
      return true;
    }
    return false;
  }
}

class Ribbon {
  constructor(mesh,scene,surface){
    this.surface=surface;
    this.rest=[];
    const source=mesh.geometry;
    const pos=source.getAttribute('position'),uv=source.getAttribute('uv');
    const count=9;
    this.samples=[];
    for(let i=0;i<pos.count;i++){
      this.samples.push({point:new T.Vector3().fromBufferAttribute(pos,i),t:clamp(1-uv.getY(i),0,1)});
    }
    // Average over the width of each row to recover the original flat ribbon centre.
    for(let row=0;row<count;row++){
      const point=new T.Vector3();let n=0;
      for(const s of this.samples)if(Math.abs(s.t-row/(count-1))<.002){point.add(s.point);n++;}
      if(!n)throw Error('配信用の紐の頂点を読み込めません');
      this.rest.push(point.multiplyScalar(1/n));
    }
    const geometry=source.clone();
    geometry.morphAttributes={};
    geometry.deleteAttribute('skinIndex');geometry.deleteAttribute('skinWeight');
    this.mesh=new T.Mesh(geometry,mesh.material.clone());
    this.mesh.material.side=T.DoubleSide;
    this.mesh.frustumCulled=false;
    mesh.visible=false;
    scene.add(this.mesh);
    this.nodes=this.rest.map(v=>v.clone());
    this.previous=this.rest.map(v=>v.clone());
    this.anchors=this.rest.map(v=>v.clone());
    this.lengths=this.rest.slice(1).map((v,i)=>v.distanceTo(this.rest[i]));
    this.rotation=new T.Quaternion();
    this.forward=new T.Vector3();
    this.cross=new T.Vector3();
    this.out=new T.Vector3();
  }
  begin(){
    this.rest.forEach((v,i)=>this.anchors[i].copy(v).applyMatrix4(this.surface.toWorld));
  }
  step(dt){
    const nodes=this.nodes,prev=this.previous,anchors=this.anchors;
    nodes[0].copy(anchors[0]);prev[0].copy(anchors[0]);
    for(let i=1;i<nodes.length;i++){
      scratch.copy(nodes[i]).sub(prev[i]).multiplyScalar(.974);
      prev[i].copy(nodes[i]);
      nodes[i].add(scratch);
      nodes[i].y-=8.7*dt*dt;
      nodes[i].addScaledVector(scratch.copy(anchors[i]).sub(nodes[i]),dt*dt*(i<3?31:9));
    }
    for(let j=0;j<5;j++){
      for(let i=1;i<nodes.length;i++){
        const a=nodes[i-1],b=nodes[i],delta=scratch.copy(b).sub(a);
        const length=delta.length();
        if(length<1e-7)continue;
        delta.multiplyScalar((length-this.lengths[i-1])/length);
        b.addScaledVector(delta,i===1?-1:-.59);
        if(i>1)a.addScaledVector(delta,.41);
      }
      for(let i=1;i<nodes.length;i++)this.surface.pushOut(nodes[i],.010);
    }
  }
  render(){
    const attr=this.mesh.geometry.getAttribute('position');
    const n=this.nodes.length;
    this.surface.toWorld.decompose(scratch,this.rotation,this.out);
    this.cross.set(0,0,1).applyQuaternion(this.rotation);
    for(let idx=0;idx<this.samples.length;idx++){
      const {point,t}=this.samples[idx],u=t*(n-1),i=Math.min(n-2,Math.floor(u)),part=u-i;
      scratch.copy(this.nodes[i]).lerp(this.nodes[i+1],part);
      this.forward.copy(this.nodes[i+1]).sub(this.nodes[i]).normalize();
      // Keep the strip broad and roll it gently around the direction of motion.
      scratch2.copy(this.cross).addScaledVector(this.forward,-this.cross.dot(this.forward)).normalize();
      this.out.crossVectors(this.forward,scratch2).normalize();
      const r0=this.rest[i],r1=this.rest[i+1];
      const side=point.z-T.MathUtils.lerp(r0.z,r1.z,part);
      const thickness=point.x-T.MathUtils.lerp(r0.x,r1.x,part);
      scratch.addScaledVector(scratch2,side).addScaledVector(this.out,-thickness);
      attr.setXYZ(idx,scratch.x,scratch.y,scratch.z);
    }
    attr.needsUpdate=true;
    this.mesh.geometry.computeVertexNormals();
  }
}

class Droplets {
  constructor(source,surface,scene){
    this.source=source;
    this.surface=surface;
    const attr=source.geometry.getAttribute('position');
    // New droplets detach from the hanging end of the existing strand.
    const indices=Array.from({length:attr.count},(_,i)=>i).sort((a,b)=>attr.getY(a)-attr.getY(b));
    this.tip=indices.slice(0,8);
    this.seed=481;
    this.clock=.27;
    this.totalHits=0;
    this.onChest=0;
    this.base=new T.Vector3();
    this.lastBase=new T.Vector3();
    this.speed=new T.Vector3();
    this.contact=new T.Vector3();
    this.local=new T.Vector3();
    this.pose=new T.Object3D();
    this.dir=new T.Vector3();
    this.buffer=Array.from({length:82},()=>({
      state:0,age:0,size:0,position:new T.Vector3(),speed:new T.Vector3(),local:new T.Vector3()
    }));
    const material=new T.MeshPhysicalMaterial({
      color:0x080610,roughness:.18,metalness:.075,clearcoat:1,clearcoatRoughness:.12
    });
    this.instances=new T.InstancedMesh(new T.SphereGeometry(1,10,8),material,this.buffer.length+1);
    this.instances.frustumCulled=false;
    this.instances.instanceMatrix.setUsage(T.DynamicDrawUsage);
    scene.add(this.instances);
  }
  random(){
    this.seed=(Math.imul(this.seed,1664525)+1013904223)>>>0;
    return this.seed/4294967296;
  }
  begin(dt){
    this.lastBase.copy(this.base);
    this.base.set(0,0,0);
    for(const i of this.tip)this.base.add(this.source.getVertexPosition(i,scratch));
    this.base.multiplyScalar(1/this.tip.length).applyMatrix4(this.source.matrixWorld);
    if(this.lastBase.lengthSq()>.001)this.speed.copy(this.base).sub(this.lastBase).divideScalar(dt).clampLength(0,1.8);
  }
  place(state,position,size){
    const p=this.buffer.find(p=>!p.state) ||
      (state===1?this.buffer.reduce((old,item)=>item.state===3&&(!old||item.age>old.age)?item:old,null):null);
    if(!p)return;
    p.state=state;p.age=0;p.size=size;
    p.position.copy(position);p.speed.set(0,0,0);
    return p;
  }
  step(dt){
    this.clock-=dt;
    if(this.clock<=0){
      this.clock=.24+this.random()*.11;
      const p=this.place(1,this.base,.0075+this.random()*.005);
      if(p){
        p.speed.copy(this.speed).multiplyScalar(.65);
        p.speed.x+=.25+this.random()*.08;
        p.speed.y-=.13;
        p.speed.z+=(this.random()-.5)*.13;
      }
    }
    const surface=this.surface;
    for(const p of this.buffer){
      if(!p.state)continue;
      p.age+=dt;
      if(p.state===1||p.state===4){
        p.speed.y-=8.8*dt;
        p.speed.multiplyScalar(1-.48*dt);
        p.position.addScaledVector(p.speed,dt);
        this.local.copy(p.position).applyMatrix4(surface.toRest);
        const depth=surface.depth(this.local.y,this.local.z);
        if(depth>.06&&this.local.x-p.size<depth){
          p.local.copy(this.local);
          p.local.x=depth+p.size*.56;
          p.state=2;p.age=0;p.rivulet=0;
          p.flow=clamp(Math.abs(p.speed.y)*.23,.29,.91);
          p.speed.multiplyScalar(.38);
          if(p.size>.007){
            this.totalHits++;
            const impact=p.position.copy(p.local).applyMatrix4(surface.toWorld);
            for(let i=0;i<2;i++){
              const splash=this.place(4,impact,p.size*(.27+.17*this.random()));
              if(!splash)continue;
              splash.position.x+=.009;
              splash.speed.set(.17+this.random()*.14,.24+this.random()*.26,(i?1:-1)*(.12+this.random()*.24));
            }
          }
        }else if(p.age>1.4||p.position.y< -1.25)p.state=0;
      }else if(p.state===2){
        // Gravity advances the bead down the sloping surface, leaving a thin wet trail.
        p.local.y-=p.flow*dt;
        p.local.z+=p.speed.z*dt*.52;
        const depth=surface.depth(p.local.y,p.local.z);
        p.flow=Math.min(1.20,p.flow+.98*dt);
        p.local.x=depth+p.size*.56;
        if(depth<.06){p.state=0;continue;}
        p.position.copy(p.local).applyMatrix4(surface.toWorld);
        p.rivulet-=dt;
        if(p.rivulet<0&&p.size>.006){
          p.rivulet=.038+this.random()*.013;
          const smear=this.place(3,p.position,p.size*(.53+this.random()*.22));
          if(smear){
            smear.local.copy(p.local);
            smear.linger=1.4+this.random()*.45;
            smear.length=.010+p.rivulet*p.flow*.54;
          }
        }
        if(p.local.y<-.16&&p.size>.007)this.onChest++;
        if(p.age>1.65)p.state=0;
      }else if(p.state===3){
        p.position.copy(p.local).applyMatrix4(surface.toWorld);
        if(p.age>p.linger)p.state=0;
      }
    }
  }
  render(){
    for(let i=0;i<this.instances.count;i++){
      const p=this.buffer[i],pose=this.pose;
      if(!p){
        const growth=clamp((.36-this.clock)/.29,.24,1);
        pose.position.copy(this.base).addScaledVector(down,.007*growth);
        pose.quaternion.identity();pose.scale.set(.006*growth,.011*growth,.006*growth);
      }else if(p.state){
        pose.position.copy(p.position);
        if(p.state===2||p.state===3){
          const fade=p.state===3?clamp((p.linger-p.age)*1.45,.12,1):1;
          const size=p.size*fade;
          if (p.state===3){
            const next=this.contact.copy(p.local);next.y-=.014;
            next.x=this.surface.depth(next.y,next.z)+p.size*.56;
            next.applyMatrix4(this.surface.toWorld);
            this.dir.copy(next).sub(p.position).normalize();
            pose.quaternion.setFromUnitVectors(down,this.dir);
          }else pose.quaternion.identity();
          pose.scale.set(size*.67,(p.state===3?p.length:size*1.85)*fade,size*.69);
        }else{
          this.dir.copy(p.speed);
          if(this.dir.lengthSq()<.001)this.dir.copy(down);
          pose.quaternion.setFromUnitVectors(down,this.dir.normalize());
          pose.scale.set(p.size,p.size*(1+clamp(p.speed.length()*.42,0,.92)),p.size);
        }
      }else{
        pose.position.set(0,-5,0);pose.scale.setScalar(0);
      }
      pose.updateMatrix();
      this.instances.setMatrixAt(i,pose.matrix);
    }
    this.instances.instanceMatrix.needsUpdate=true;
  }
}

export class GarmentMotion {
  constructor({scene,chest,source,ribbons,collider}){
    this.surface=new GarmentSurface(collider,chest);
    this.ribbons=ribbons.map(ribbon=>new Ribbon(ribbon,scene,this.surface));
    this.drops=new Droplets(source,this.surface,scene);
    this.balance=0;
  }
  update(dt){
    this.surface.update();
    this.drops.begin(dt);
    for(const ribbon of this.ribbons)ribbon.begin();
    this.balance+=dt;
    while(this.balance>=fixedStep){
      this.drops.step(fixedStep);
      for(const ribbon of this.ribbons)ribbon.step(fixedStep);
      this.balance-=fixedStep;
    }
    this.drops.render();
    for(const ribbon of this.ribbons)ribbon.render();
  }
}

// Each lock uses five guide points in world space. Its root is fixed to the skull.
export class SoftHair {
  constructor(head,bones,guides){
    this.head=head;
    const inverse=head.matrixWorld.clone().invert();
    this.locks=guides.map((guide,index)=>{
      const joints=guide.joints.map(name=>bones[name]);
      const local=[new T.Vector3(...guide.root).applyMatrix4(inverse),...joints.map(joint=>joint.position.clone())];
      const world=local.map(v=>v.clone().applyMatrix4(head.matrixWorld));
      return {joints,local,point:world,previous:world.map(v=>v.clone()),
        rest:world.map(v=>v.clone()),rotation:joints.map(j=>j.quaternion.clone()),
        flexibility:guide.flexibility??(.84+(index%5)*.045)};
    });
    this.accumulator=0;
    this.inverse=new T.Matrix4();
    this.first=new T.Vector3();this.second=new T.Vector3();
    this.rotation=new T.Quaternion();
  }
  step(dt){
    for(const lock of this.locks){
      const {point,previous,rest,flexibility}=lock;
      point[0].copy(rest[0]);
      for(let i=1;i<point.length;i++){
        const p=point[i],t=i/(point.length-1);
        scratch.copy(p).sub(previous[i]).multiplyScalar(.970);
        previous[i].copy(p);
        p.add(scratch);
        p.y-=3.9*dt*dt*flexibility*t;
        p.addScaledVector(scratch.copy(rest[i]).sub(p),dt*dt*T.MathUtils.lerp(406,49,t));
      }
      for(let iteration=0;iteration<4;iteration++){
        for(let i=1;i<point.length;i++){
          const d=scratch.copy(point[i]).sub(point[i-1]),length=d.length();
          if(length<1e-7)continue;
          const restLength=rest[i].distanceTo(rest[i-1]);
          d.multiplyScalar((length-restLength)/length);
          point[i].addScaledVector(d,i===1?-1:-.67);
          if(i>1)point[i-1].addScaledVector(d,.33);
        }
        for(let i=1;i<point.length;i++){
          // Limit how far the guides leave their styled shape to avoid crossing the face.
          const distance=.022+i*.020;
          point[i].copy(scratch.copy(point[i]).sub(rest[i]).clampLength(0,distance).add(rest[i]));
        }
      }
    }
  }
  update(dt){
    this.inverse.copy(this.head.matrixWorld).invert();
    for(const lock of this.locks)lock.local.forEach((point,i)=>lock.rest[i].copy(point).applyMatrix4(this.head.matrixWorld));
    this.accumulator+=dt;
    while(this.accumulator>=fixedStep){
      this.step(fixedStep);
      this.accumulator-=fixedStep;
    }
    for(const lock of this.locks){
      const {point,local,joints,rotation}=lock;
      for(let j=0;j<joints.length;j++){
        const i=j+1;
        const next=Math.min(point.length-1,i+1),prev=i-1;
        const joint=joints[j];
        joint.position.copy(point[i]).applyMatrix4(this.inverse);
        this.first.copy(local[next]).sub(local[prev]).normalize();
        this.second.copy(point[next]).applyMatrix4(this.inverse)
          .sub(scratch.copy(point[prev]).applyMatrix4(this.inverse)).normalize();
        this.rotation.setFromUnitVectors(this.first,this.second);
        joint.quaternion.copy(this.rotation).multiply(rotation[j]);
      }
    }
  }
}
