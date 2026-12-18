// Record only the WebGL stage. MediaRecorder produces H.264 in an MP4 container.
export class AvatarRecorder {
  constructor({canvas,button,status,prepare,restore}){
    Object.assign(this,{canvas,button,status,prepare,restore});
    this.mime=typeof MediaRecorder==='undefined'?null:[
      'video/mp4;codecs=avc1.64002A','video/mp4;codecs=avc1.640028',
      'video/mp4;codecs=avc1.420034','video/mp4;codecs=avc1'
    ].find(type=>MediaRecorder.isTypeSupported(type));
    this.recording=null;
    button.onclick=()=>this.recording?this.finish():this.start();
  }
  ready(){
    this.button.disabled=!this.mime;
    if(!this.mime)this.status.textContent='このブラウザーではMP4録画を利用できません。Chromeを更新してください。';
  }
  start(){
    if(this.recording||!this.mime)return;
    let stream;
    try{
      const {height,fps=30}=this.prepare();
      stream=this.canvas.captureStream(fps);
      // High-profile AVC keeps fine strands and soft gradients at a lower rate.
      // Keep a little more headroom for 60 fps, where each frame gets fewer bits.
      const bitrate=height>=1080?(fps===60?12_000_000:8_000_000):(fps===60?7_000_000:4_500_000);
      const recorder=new MediaRecorder(stream,{mimeType:this.mime,videoBitsPerSecond:bitrate});
      const take={recorder,stream,parts:[],started:performance.now(),failed:false};
      recorder.ondataavailable=({data})=>{if(data.size)take.parts.push(data);};
      recorder.onerror=({error})=>{
        take.failed=true;
        this.status.textContent='録画エラー '+(error?.message||'');
        if(recorder.state!=='inactive')recorder.stop();else this.dispose(take);
      };
      recorder.onstop=()=>{
        if(!take.failed&&take.parts.length)this.save(take);
        else if(!take.failed)this.status.textContent='映像がありません。少し時間をおいて録画を停止してください。';
        this.dispose(take);
      };
      recorder.start(1000);
      this.recording=take;
      this.button.textContent='停止して保存';
      document.body.classList.add('recording');
      this.update();
    }catch(error){
      stream?.getTracks().forEach(track=>track.stop());
      this.restore();
      this.status.textContent='録画を開始できません。'+error.message;
    }
  }
  update(){
    if(!this.recording||this.recording.recorder.state!=='recording')return;
    const elapsed=Math.floor((performance.now()-this.recording.started)/1000);
    this.status.textContent='録画中 '+Math.floor(elapsed/60)+':'+String(elapsed%60).padStart(2,'0');
  }
  finish(){
    if(!this.recording||this.recording.recorder.state!=='recording')return;
    this.status.textContent='MP4を保存しています';
    this.button.disabled=true;
    this.recording.recorder.stop();
  }
  dispose(take){
    take.stream.getTracks().forEach(track=>track.stop());
    this.recording=null;
    this.button.disabled=false;
    this.button.textContent='録画開始';
    document.body.classList.remove('recording');
    this.restore();
  }
  save(take){
    const file=new Blob(take.parts,{type:'video/mp4'});
    const url=URL.createObjectURL(file);
    const anchor=document.createElement('a');
    const stamp=new Date().toLocaleString('sv-SE').replaceAll(':','-').replace(' ','_');
    anchor.href=url;anchor.download='マシュマロ配信_'+stamp+'.mp4';
    document.body.append(anchor);anchor.click();anchor.remove();
    setTimeout(()=>URL.revokeObjectURL(url),60000);
    this.status.textContent='MP4を保存しました';
  }
}
