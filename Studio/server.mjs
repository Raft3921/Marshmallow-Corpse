import { createServer } from 'node:http';
import { createReadStream } from 'node:fs';
import { stat } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { resolve, extname, sep } from 'node:path';

const root=fileURLToPath(new URL('.',import.meta.url));
const mime={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8',
  '.js':'text/javascript; charset=utf-8','.mjs':'text/javascript; charset=utf-8',
  '.json':'application/json','.png':'image/png','.wasm':'application/wasm','.glb':'model/gltf-binary','.task':'application/octet-stream'};
const publicFiles=new Set(['index.html','app.js','style.css','tracker.js','tracker-core.js','motion.js','hands.js','recording.js','lighting.js']);
const server=createServer(async (req,res)=>{
  if(req.method!=='GET'&&req.method!=='HEAD'){res.writeHead(405);res.end();return;}
  try{
    const url=new URL(req.url,'http://127.0.0.1');
    const relative=decodeURIComponent(url.pathname).replace(/^\/+/, '')||'index.html';
    const path=resolve(root,relative);
    const within=path.startsWith(resolve(root,'assets')+sep)||path.startsWith(resolve(root,'vendor')+sep);
    if(!within&&!publicFiles.has(relative))throw Error('missing');
    const info=await stat(path);
    if(!info.isFile())throw Error('missing');
    res.writeHead(200,{'Content-Type':mime[extname(path)]||'application/octet-stream',
      'Content-Length':info.size,'ETag':JSON.stringify(info.mtimeMs.toString(36)+'-'+info.size.toString(36)),'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff'});
    if(req.method==='HEAD')res.end();else createReadStream(path).on('error',()=>res.destroy()).pipe(res);
  }catch{res.writeHead(404);res.end();}
});
const port=Number(process.env.MARSH_STUDIO_PORT||17383);
server.on('error',error=>{console.error(error.message);process.exitCode=1;});
server.listen(port,'127.0.0.1',()=>console.log('http://127.0.0.1:'+server.address().port));
