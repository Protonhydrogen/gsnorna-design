import {isAbsolute,join} from 'node:path';
import {tmpdir} from 'node:os';
import {fileURLToPath} from 'node:url';
import {streamResponse} from './response-stream.js';
import {createBackend} from './service.js';
import {adaptDesignerHTML} from './embed.js';

export const name='dsh-gsnorna-design';
export const inject=['webServer','connection'];
export const VERSION='0.1.0';

const ROOT=fileURLToPath(new URL('../',import.meta.url));

export const Config={'~standard':{version:1,vendor:name,validate(raw){
 const value={...raw};
 const issues=[];
 for(const key of ['projectRoot','python','stateDir'])if(value[key]!==undefined&&(typeof value[key]!=='string'||!value[key]))issues.push({message:key+' must be a path string'});
 return issues.length?{issues}:{value};
}}};

const PREFIX='/gsnorna-api',MODULE=PREFIX+'/gsnorna';

function send(res,status,data,type='application/json; charset=utf-8',headers={}){
 const body=Buffer.isBuffer(data)?data:Buffer.from(typeof data==='string'?data:JSON.stringify(data));
 res.writeHead(status,{'Content-Type':type,'Content-Length':body.length,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'SAMEORIGIN',...headers});res.end(body);
}

async function readBody(req){
 const length=Number(req.headers['content-length']||0);
 if(!Number.isFinite(length)||length>2000000||length<0)throw Error('Request exceeds 2 MB');
 const chunks=[];let size=0;for await(const chunk of req){size+=chunk.length;if(size>2000000)throw Error('Request exceeds 2 MB');chunks.push(chunk)}return Buffer.concat(chunks);
}

export async function apply(ctx,config){
 const settings={...config};
 settings.projectRoot=config?.projectRoot||ROOT;
 settings.python=config?.python||process.env.GSNORNA_PYTHON||'python';
 settings.stateDir=config?.stateDir||join(tmpdir(),'dsh-gsnorna-design');
 const backend=createBackend(settings);
 ctx.effect(()=>()=>backend.dispose(),'gsnorna-design: owned backend lifecycle');
 const handler=async(req,res)=>{
  const rejection=ctx.connection.requestRejection(req);
  if(rejection){req.resume();send(res,rejection,{error:'Unauthorized RNA request'});return}
  try{
   const pathname=new URL(req.url,'http://localhost').pathname;
   if(req.method==='GET'&&pathname===PREFIX+'/health'){
    send(res,200,{ok:true,plugin:name,version:VERSION,modules:['gsnorna']});return;
   }
   if(!pathname.startsWith(MODULE+'/')){req.resume();send(res,404,{error:'RNA route not found'});return}
   const path=pathname.slice(MODULE.length);
   const isPage=req.method==='GET'&&path==='/';
   const isHealth=req.method==='GET'&&path==='/health';
   const isPlot=req.method==='GET'&&/^\/api\/structure\/[0-9a-fA-F-]{32,36}\/\d+\.svg$/.test(path);
   const isPost=req.method==='POST'&&(path==='/api/design'||path==='/api/cleanup');
   if(!(isPage||isHealth||isPlot||isPost)){req.resume();send(res,404,{error:'RNA route not found'});return}
   const body=isPost?await readBody(req):undefined;
   const response=await backend.request(isPage?'/':path,{method:req.method,body,headers:body?{'Content-Type':'application/json'}:{}});
   if(isHealth){
    const health=await response.json();const ok=response.ok&&(health.ok===true||health.status==='ok');
    send(res,ok?200:503,{...health,ok,module:'gsnorna'});return;
   }
   if(response.status===204){send(res,204,'','text/plain');return}
   let content=await response.text(),type=response.headers.get('content-type')||'text/plain; charset=utf-8';
   if(isPage&&response.ok){content=adaptDesignerHTML(content)}
   else if(isPost&&path==='/api/design'&&response.ok){
    const result=JSON.parse(content);
    for(const candidate of result.candidates||[])if(candidate.structure_plot_url?.startsWith('/api/structure/'))candidate.structure_plot_url=MODULE+candidate.structure_plot_url;
    content=JSON.stringify(result);
   }
   if(isPlot&&response.ok){send(res,response.status,content,type,{'X-Content-Type-Options':'nosniff'});return}
   send(res,response.status,content,type);
  }catch(error){if(!res.headersSent&&!res.destroyed)send(res,400,{error:error.message||'RNA service request failed'});else if(!res.destroyed)res.destroy();}
 };
 ctx.effect(()=>ctx.webServer.register({kind:'prefix',path:PREFIX,handler}),'gsnorna-design: authenticated routes');
}
