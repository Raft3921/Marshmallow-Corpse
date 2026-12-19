import * as T from 'three';

export class HandDrag {
  constructor(bones){
    this.arms={};
    for(const side of ['L','R']){
      const upper=bones['UpperArm'+side],lower=bones['Forearm'+side],hand=bones['Hand'+side];
      if(!upper||!lower||!hand)throw Error('腕のリグが見つかりません');
      this.arms[side]={upper,lower,hand,upperRest:upper.quaternion.clone(),lowerRest:lower.quaternion.clone(),
        handRest:hand.quaternion.clone(),point:new T.Vector3(),target:new T.Vector3(),
        plane:new T.Plane(),held:false,mix:0};
    }
    this.ray=new T.Raycaster();this.ndc=new T.Vector2();
    this.end=new T.Vector3();this.shoulder=new T.Vector3();this.elbow=new T.Vector3();
    this.direct=new T.Vector3();this.pole=new T.Vector3();this.hint=new T.Vector3();
    this.from=new T.Vector3();this.to=new T.Vector3();
    this.parentRotation=new T.Quaternion();this.rotation=new T.Quaternion();
    this.solvedUpper=new T.Quaternion();this.solvedLower=new T.Quaternion();
  }
  set(side,x,y,camera,begin=false){
    const arm=this.arms[side];
    if(begin){
      camera.getWorldDirection(this.direct);
      // Reach in front of the shoulder so the wrist stays visible beside the face.
      arm.upper.getWorldPosition(this.end);
      this.end.addScaledVector(this.direct,-.57);
      arm.plane.setFromNormalAndCoplanarPoint(this.direct,this.end);
      arm.held=true;
      if(arm.mix<.05)arm.hand.getWorldPosition(arm.point);
    }
    this.ray.setFromCamera(this.ndc.set(x,y),camera);
    this.ray.ray.intersectPlane(arm.plane,arm.target);
  }
  track(side,x,y,camera){
    if(!this.arms[side])return;
    this.set(side,x,y,camera,!this.arms[side].held);
  }
  release(side){this.arms[side].held=false;}
  releaseAll(){for(const side of ['L','R'])this.release(side);}
  align(bone,rest,axis,worldVector,result){
    bone.parent.getWorldQuaternion(this.parentRotation).invert();
    this.to.copy(worldVector).applyQuaternion(this.parentRotation).normalize();
    this.from.copy(axis).applyQuaternion(rest).normalize();
    this.rotation.setFromUnitVectors(this.from,this.to);
    return result.copy(this.rotation).multiply(rest);
  }
  update(dt){
    for(const [side,arm] of Object.entries(this.arms)){
      const {upper,lower,hand,upperRest,lowerRest,handRest}=arm;
      arm.mix=T.MathUtils.lerp(arm.mix,arm.held?1:0,1-Math.exp(-dt*(arm.held?19:9)));
      if(arm.mix<.001){
        upper.quaternion.copy(upperRest);lower.quaternion.copy(lowerRest);hand.quaternion.copy(handRest);
        continue;
      }
      if(arm.held)arm.point.lerp(arm.target,1-Math.exp(-dt*24));
      upper.getWorldPosition(this.shoulder);
      const scale=upper.getWorldScale(this.hint).y;
      const first=lower.position.length()*scale,second=hand.position.length()*scale;
      this.direct.copy(arm.point).sub(this.shoulder);
      const distance=Math.max(Math.abs(first-second)+.022,Math.min(first+second-.014,this.direct.length()));
      if(this.direct.lengthSq()<1e-7)this.direct.set(1,-1,0);
      this.direct.normalize();
      this.end.copy(this.shoulder).addScaledVector(this.direct,distance);
      this.hint.set(.04,-.92,side==='L'?-.42:.42);
      upper.parent.getWorldQuaternion(this.parentRotation);
      this.hint.applyQuaternion(this.parentRotation);
      this.pole.set(.10,-.93,side==='L'?-.43:.43).lerp(this.hint,.18);
      this.pole.addScaledVector(this.direct,-this.pole.dot(this.direct));
      if(this.pole.lengthSq()<1e-5)this.pole.set(1,0,0).addScaledVector(this.direct,-this.direct.x);
      this.pole.normalize();
      const along=(first*first-second*second+distance*distance)/(2*distance);
      const bend=Math.sqrt(Math.max(.00001,first*first-along*along));
      this.elbow.copy(this.shoulder).addScaledVector(this.direct,along).addScaledVector(this.pole,bend);
      this.align(upper,upperRest,lower.position,this.elbow.sub(this.shoulder),this.solvedUpper);
      this.elbow.add(this.shoulder);
      upper.quaternion.copy(upperRest).slerp(this.solvedUpper,arm.mix);
      upper.updateWorldMatrix(false,true);
      lower.getWorldPosition(this.elbow);
      this.align(lower,lowerRest,hand.position,this.end.sub(this.elbow),this.solvedLower);
      lower.quaternion.copy(lowerRest).slerp(this.solvedLower,arm.mix);
      hand.quaternion.copy(handRest);
      lower.updateWorldMatrix(false,true);
    }
  }
}
