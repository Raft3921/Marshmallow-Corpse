import * as T from 'three';

export class HandDrag {
  constructor(bones){
    this.arms={};
    for(const side of ['L','R']){
      const upper=bones['UpperArm'+side],lower=bones['Forearm'+side],hand=bones['Hand'+side];
      if(!upper||!lower||!hand)throw Error('腕のリグが見つかりません');
      this.arms[side]={upper,lower,hand,upperRest:upper.quaternion.clone(),lowerRest:lower.quaternion.clone(),
        handRest:hand.quaternion.clone(),point:new T.Vector3(),target:new T.Vector3(),
        handOrientationBase:null,handOrientationOffset:null,handOrientation:new T.Quaternion(),
        plane:new T.Plane(),held:false,mix:0};
    }
    this.ray=new T.Raycaster();this.ndc=new T.Vector2();
    this.end=new T.Vector3();this.shoulder=new T.Vector3();this.elbow=new T.Vector3();
    this.direct=new T.Vector3();this.pole=new T.Vector3();this.hint=new T.Vector3();
    this.from=new T.Vector3();this.to=new T.Vector3();
    this.parentRotation=new T.Quaternion();this.rotation=new T.Quaternion();
    this.solvedUpper=new T.Quaternion();this.solvedLower=new T.Quaternion();this.solvedHand=new T.Quaternion();
    this.poseVector=new T.Vector3();this.worldWristInput=new T.Vector3();
    this.forearmX=new T.Vector3();this.forearmY=new T.Vector3();this.forearmZ=new T.Vector3();
    this.palmXInput=new T.Vector3();this.palmYInput=new T.Vector3();
    this.palmX=new T.Vector3();this.palmY=new T.Vector3();this.palmZ=new T.Vector3();
    this.palmMatrix=new T.Matrix4();this.palmRotation=new T.Quaternion();
    this.forearmRotation=new T.Quaternion();this.orientationRelative=new T.Quaternion();
    this.orientationInverse=new T.Quaternion();this.handTarget=new T.Quaternion();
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
  track(side,x,y,camera,pose=null){
    const arm=this.arms[side];
    if(!arm)return;
    this.set(side,x,y,camera,!this.arms[side].held);
    if(pose?.elbow?.[3]>=.55&&pose?.palm&&pose?.worldElbow&&pose?.worldWrist){
      this.trackOrientation(arm,pose);
    }
  }
  resetOrientation(){
    for(const arm of Object.values(this.arms)){
      arm.handOrientationBase=null;
      arm.handOrientationOffset=null;
      arm.handOrientation.identity();
    }
  }
  trackOrientation(arm,pose){
    const {palm,worldElbow,worldWrist}=pose;
    this.worldWristInput.fromArray(worldWrist);
    this.forearmY.subVectors(this.worldWristInput,this.poseVector.fromArray(worldElbow));
    this.palmXInput.fromArray(palm.pinky).sub(this.poseVector.fromArray(palm.index));
    this.palmYInput.fromArray(palm.index).add(this.poseVector.fromArray(palm.pinky))
      .multiplyScalar(.5).sub(this.worldWristInput);
    if(this.forearmY.lengthSq()<1e-7||this.palmXInput.lengthSq()<1e-7||this.palmYInput.lengthSq()<1e-7)return;
    this.forearmY.normalize();
    this.forearmX.copy(this.palmXInput).addScaledVector(this.forearmY,-this.palmXInput.dot(this.forearmY));
    if(this.forearmX.lengthSq()<1e-7)return;
    this.forearmX.normalize();
    this.forearmZ.crossVectors(this.forearmX,this.forearmY).normalize();
    this.palmX.copy(this.forearmX);
    this.palmY.copy(this.palmYInput).addScaledVector(this.palmX,-this.palmYInput.dot(this.palmX)).normalize();
    if(this.palmY.lengthSq()<1e-7)return;
    this.palmZ.crossVectors(this.palmX,this.palmY).normalize();
    this.palmMatrix.makeBasis(this.forearmX,this.forearmY,this.forearmZ);
    this.forearmRotation.setFromRotationMatrix(this.palmMatrix).invert();
    this.palmMatrix.makeBasis(this.palmX,this.palmY,this.palmZ);
    this.palmRotation.setFromRotationMatrix(this.palmMatrix).normalize();
    this.orientationRelative.copy(this.forearmRotation).multiply(this.palmRotation);
    if(!arm.handOrientationBase){
      arm.handOrientationBase=this.orientationRelative.clone();
      this.orientationInverse.copy(arm.handOrientationBase).invert();
      arm.handOrientationOffset=arm.handRest.clone().multiply(this.orientationInverse);
    }
    arm.handOrientation.copy(this.orientationRelative);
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
      if(arm.held)arm.point.lerp(arm.target,1-Math.exp(-dt*7));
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
      lower.updateWorldMatrix(false,true);
      if(arm.handOrientationBase&&arm.handOrientationOffset){
        this.solvedHand.copy(arm.handOrientationOffset).multiply(arm.handOrientation);
        this.handTarget.copy(handRest).slerp(this.solvedHand,arm.mix);
        hand.quaternion.slerp(this.handTarget,1-Math.exp(-dt*9));
      }else hand.quaternion.copy(handRest);
    }
  }
}
