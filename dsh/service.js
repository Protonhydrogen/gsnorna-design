import {spawn} from 'node:child_process';
import {randomBytes} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {join} from 'node:path';
import {requestLocal} from './local-http.js';
export function createBackend(config){
 let child=null,info=null,pending=null,disposed=false;
 const bridge=fileURLToPath(new URL('../server/bridge.py',import.meta.url));
 function launch(){
  return new Promise((resolve,reject)=>{
   const token=randomBytes(32).toString('hex');
   const proc=spawn(config.python,['-B',bridge,config.projectRoot,join(config.stateDir,'tmp')],{
    cwd:config.projectRoot,windowsHide:true,stdio:['pipe','pipe','pipe'],
    env:{...process.env,GSNORNA_TOKEN:token,PYTHONDONTWRITEBYTECODE:'1',PYTHONIOENCODING:'utf-8'}
   });
   child=proc;let output='',done=false;
   const finish=(err,value)=>{if(done)return;done=true;clearTimeout(timer);err?reject(err):resolve(value)};
   const timer=setTimeout(()=>{proc.kill();finish(Error('gSnoRNA service startup timed out'))},20000);
   proc.stdout.setEncoding('utf8');
   proc.stdout.on('data',chunk=>{
    output+=chunk;if(output.length>8192){proc.kill();finish(Error('Unexpected RNA startup response'));return}
    const at=output.indexOf('\n');if(at<0||done)return;
    try{const next=JSON.parse(output.slice(0,at));
     if(next.kind!=='dsh-gsnorna-design'||!Number.isInteger(next.port)||next.port<1||next.port>65535)throw Error();
     info={origin:'http://127.0.0.1:'+next.port,token};finish(null,info);
    }catch{proc.kill();finish(Error('Invalid RNA startup response'))}
   });
   // Never forward startup environment or user sequences to host logs.
   proc.stderr.resume();proc.stdin.on('error',()=>{});
   proc.on('error',()=>finish(Error('Unable to start the configured Python environment')));
   proc.on('exit',()=>{if(child===proc){child=null;info=null}finish(Error('gSnoRNA service exited before becoming ready'))});
  });
 }
 return {
  get running(){return !!child&&!!info},
  async ensure(){
   if(disposed)throw Error('gSnoRNA service has been disposed');
   if(info)return info;
   if(!pending)pending=launch().finally(()=>{pending=null});
   return pending;
  },
  async request(path,options={}){
   const current=await this.ensure();
   return requestLocal(current.origin+path,{...options,headers:{...options.headers,'X-RNA-Token':current.token},signal:AbortSignal.timeout(180000)});
  },
  async dispose(){
   disposed=true;const proc=child;if(!proc)return;
   await new Promise(resolve=>{
    let ended=false;const finish=()=>{if(ended)return;ended=true;clearTimeout(timer);resolve()};
    const timer=setTimeout(()=>{proc.kill();finish()},3000);
    proc.once('exit',finish);proc.stdin.end('shutdown\n');
    if(proc.exitCode!==null)finish();
   });
   child=null;info=null;
  }
 };
}
