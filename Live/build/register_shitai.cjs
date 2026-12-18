// Orthographic registration of the user's artwork for Blender and the comparison viewport.
// Coordinate origin is the upper left of the unmodified 1000 x 1000 file.
const fs=require('node:fs'),path=require('node:path'),{chromium}=require('playwright');
const local=name=>path.join(__dirname,name);
(async()=>{
  const browser=await chromium.launch(fs.existsSync(chromium.executablePath())?{}:{channel:'chrome'});
  try {
    const page=await browser.newPage();
    const {guide,landmarks}=await page.evaluate(async uri=>{
      const im=new Image();im.src=uri;await im.decode();
      if(im.width!==1000||im.height!==1000)throw Error('Wrong reference');
      const canvas=document.createElement('canvas');canvas.width=canvas.height=1000;
      const ctx=canvas.getContext('2d');ctx.drawImage(im,0,0);
      const rgba=ctx.getImageData(0,0,1000,1000).data;
      function center(x0,y0,x1,y1,test){
        let x=0,y=0,n=0;
        for(let j=y0;j<y1;j++)for(let i=x0;i<x1;i++){
          let k=(j*1000+i)*4;
          if(rgba[k+3]>127&&test(rgba[k],rgba[k+1],rgba[k+2])){x+=i+.5;y+=j+.5;n++}
        }
        if(n<350)throw Error('Insufficient landmark samples');
        return [x/n,y/n];
      }
      const blue=(r,g,b)=>b>65&&b-r>60&&r<65;
      const l=center(440,546,506,595,blue),r=center(546,546,611,595,blue);
      // Stop at the bottom lip, excluding the trail of ink.
      const m=center(497,630,559,661,(r,g,b)=>Math.max(r,g,b)<45);
      const cx=(l[0]+r[0])/2,cy=(l[1]+r[1])/2,slope=(l[1]-r[1])/(r[0]-l[0]);
      const level=(x,y)=>y+slope*(x-cx), lipY=level(...m);
      // Move complete scanlines equally, preserving all horizontal distances.
      // The drawing's crown, fringe, eyes, mouth and chin locate the median.
      const axes=[[347,516],[494,524],[cy,cx],[lipY,m[0]],[693,524]];
      function axis(y){
        for(let i=1;i<axes.length;i++)if(y<=axes[i][0]){
          let [a,x]=axes[i-1],[b,z]=axes[i],t=Math.max(0,(y-a)/(b-a));
          return x+(z-x)*t*t*(3-2*t);
        }
        return axes.at(-1)[1];
      }
      const landmarks={source:{l,r,m},axes,slope,halfSpan:(r[0]-l[0])/2,eyeY:cy,lipY};
      // Inverse project a 420 x 440 viewing window sampled at 2x.
      canvas.width=840;canvas.height=880;
      const view=ctx.createImageData(840,880);
      for(let j=0;j<880;j++){
        const row=287+(j+.5)/2,shift=axis(row)-526;
        for(let i=0;i<840;i++){
          const x=316+(i+.5)/2+shift,y=row-slope*(x-cx);
          const x0=Math.floor(x-.5),y0=Math.floor(y-.5),u=x-.5-x0,v=y-.5-y0;
          const k=4*(j*840+i),p=4*(y0*1000+x0);
          let sum=0,channels=[0,0,0];
          for(const [d,f] of [[0,(1-u)*(1-v)],[4,u*(1-v)],[4000,(1-u)*v],[4004,u*v]]){
            let a=rgba[p+d+3]*f;sum+=a;
            for(let c=0;c<3;c++)channels[c]+=a*rgba[p+d+c];
          }
          if(sum)for(let c=0;c<3;c++)view.data[k+c]=channels[c]/sum;
          view.data[k+3]=sum;
        }
      }
      ctx.putImageData(view,0,0);
      return {guide:canvas.toDataURL(),landmarks};
    },'data:image/png;base64,'+fs.readFileSync(local('したい.png')).toString('base64'));
    fs.writeFileSync(local('shitai_guide.png'),Buffer.from(guide.split(',')[1],'base64'));
    fs.writeFileSync(local('shitai_landmarks.json'),JSON.stringify(landmarks,null,2)+'\n');
    console.log(landmarks);
  }finally{await browser.close()}
})();
