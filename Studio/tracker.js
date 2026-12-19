let tracker;
self.onmessage=async({data})=>{
  try{
    if(data.type==='init'){
      tracker=await (await import('./tracker-core.js?v=20261219-0929')).createFaceTracker({lite:data.lite,canvas:data.canvas});
      postMessage({type:'ready'});
      return;
    }
    if(tracker)postMessage(tracker.track(data.bitmap,data.time));
    else postMessage({type:'tracking'});
  }catch(error){
    postMessage({type:'error',message:String(error)});
  }finally{
    data.bitmap?.close();
  }
};
