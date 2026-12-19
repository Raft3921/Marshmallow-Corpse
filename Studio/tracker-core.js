const library = import('./vendor/vision/vision.mjs');

export async function createFaceTracker({lite=false, canvas=null}={}) {
  const {FilesetResolver,FaceLandmarker,PoseLandmarker}=await library;
  const folder=new URL('./assets/',import.meta.url);
  const wasm=new URL('./vendor/vision/wasm/',import.meta.url).href.replace(/\/$/,'');
  const files=await FilesetResolver.forVisionTasks(wasm);
  if(!canvas){
    if(typeof OffscreenCanvas==='function')canvas=new OffscreenCanvas(1,1);
    else if(typeof document!=='undefined'){
      canvas=document.createElement('canvas');canvas.width=1;canvas.height=1;
    }
  }
  if(!canvas)throw new Error('このブラウザーでは顔追跡用キャンバスを作成できません');
  const baseOptions=file=>({modelAssetPath:new URL(file,folder).href,delegate:'CPU'});
  const face=await FaceLandmarker.createFromOptions(files,{
    baseOptions:baseOptions('face_landmarker.task'),runningMode:'VIDEO',
    numFaces:1,outputFaceBlendshapes:true,outputFacialTransformationMatrixes:true,canvas
  });
  let pose=null,nextShoulder=0,shoulder=null,arms=null;
  if(!lite){
    try{
      pose=await PoseLandmarker.createFromOptions(files,{
        baseOptions:baseOptions('pose_landmarker_lite.task'),runningMode:'VIDEO',numPoses:1,canvas
      });
    }catch{/* Face tracking remains available when the optional body model is unsupported. */}
  }

  function track(image,time){
    const width=image.videoWidth||image.width,height=image.videoHeight||image.height;
    const result=face.detectForVideo(image,time);
    if(pose&&time>=nextShoulder){
      nextShoulder=time+60;
      const body=pose.detectForVideo(image,time);
      const a=body.landmarks[0]?.[11],b=body.landmarks[0]?.[12];
      const aw=body.worldLandmarks[0]?.[11],bw=body.worldLandmarks[0]?.[12];
      shoulder=a?.visibility>.60&&b?.visibility>.60&&aw&&bw
        ? [Math.atan2((a.y-b.y)*height,(a.x-b.x)*width),Math.atan2(aw.z-bw.z,Math.abs(aw.x-bw.x)),Math.hypot((a.x-b.x)*width,(a.y-b.y)*height)/width]
        : null;
      arms=null;
      const points=body.landmarks[0],world=body.worldLandmarks[0];
      if(points&&world){
        arms={};
        for(const [side,shoulderIndex,elbowIndex,wristIndex] of [['L',11,13,15],['R',12,14,16]]){
          const shoulderPoint=points[shoulderIndex],elbowPoint=points[elbowIndex],wristPoint=points[wristIndex];
          const shoulderWorld=world[shoulderIndex],elbowWorld=world[elbowIndex],wristWorld=world[wristIndex];
          const indexIndex=side==='L'?19:20,pinkyIndex=side==='L'?17:18;
          const indexPoint=points[indexIndex],pinkyPoint=points[pinkyIndex];
          const indexWorld=world[indexIndex],pinkyWorld=world[pinkyIndex];
          if(wristPoint&&wristWorld){
            arms[side]={
              shoulder:shoulderPoint?[shoulderPoint.x,shoulderPoint.y,shoulderPoint.z,shoulderPoint.visibility||0]:null,
              elbow:elbowPoint?[elbowPoint.x,elbowPoint.y,elbowPoint.z,elbowPoint.visibility||0]:null,
              wrist:[wristPoint.x,wristPoint.y,wristPoint.z,wristPoint.visibility||0],
              palm:indexPoint?.visibility>.35&&pinkyPoint?.visibility>.35&&indexWorld&&pinkyWorld
                ? {index:[indexWorld.x,indexWorld.y,indexWorld.z],pinky:[pinkyWorld.x,pinkyWorld.y,pinkyWorld.z]}
                : null,
              worldShoulder:shoulderWorld?[shoulderWorld.x,shoulderWorld.y,shoulderWorld.z]:null,
              worldElbow:elbowWorld?[elbowWorld.x,elbowWorld.y,elbowWorld.z]:null,
              worldWrist:[wristWorld.x,wristWorld.y,wristWorld.z]
            };
          }
        }
      }
    }
    const landmarks=result.faceLandmarks[0],matrix=result.facialTransformationMatrixes[0]?.data;
    if(!landmarks||!matrix)return {type:'tracking'};
    const center=landmarks[168],left=landmarks[33],right=landmarks[263];
    const distance=(a,b)=>Math.hypot((a.x-b.x)*width,(a.y-b.y)*height);
    const eyeSpan=distance(left,right)/width;
    const mouthLeft=landmarks[61],mouthRight=landmarks[291],upperLip=landmarks[13],lowerLip=landmarks[14];
    const mouthWidth=distance(mouthLeft,mouthRight);
    const mouth=mouthWidth>.001?{
      aperture:distance(upperLip,lowerLip)/mouthWidth,
      width:mouthWidth/Math.max(1,distance(landmarks[33],landmarks[263]))
    }:null;
    const scores=Object.fromEntries(result.faceBlendshapes[0].categories.map(item=>[item.categoryName,item.score]));
    const eyeShape=(corners,lids)=>{
      const a=landmarks[corners[0]],b=landmarks[corners[1]];
      const dx=b.x-a.x,dy=(b.y-a.y)*height/width;
      const widthEye=Math.max(.0001,Math.hypot(dx,dy));
      let aperture=0;
      for(const [top,bottom] of lids){
        const u=landmarks[top],v=landmarks[bottom];
        aperture+=Math.abs(dx*(v.y-u.y)*height/width-dy*(v.x-u.x))/widthEye;
      }
      return {width:widthEye,aperture:aperture/(lids.length*widthEye)};
    };
    const pair=[
      eyeShape([362,263],[[385,380],[386,374],[387,373]]),
      eyeShape([33,133],[[160,144],[159,145],[158,153]])
    ];
    return {type:'tracking',matrix,face:[center.x,center.y,eyeSpan],
      eyes:pair.map(e=>e.width),apertures:pair.map(e=>e.aperture),mouth,scores,shoulder,arms};
  }
  return {track,close(){pose?.close();face.close();}};
}
