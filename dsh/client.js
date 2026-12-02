window.__ModuleLoader__.load({id:'dsh-gsnorna-design',factory:(require)=>{
 const React=require('react'),h=React.createElement,{useState,useEffect,useRef}=React;
 const inject=['slots','layout','locale'];
 const MODULE={id:'gsnorna',label:'gSnoRNA design',description:'ACA19 / ACA36 · snoRNA 设计与二级结构',path:'gsnorna-api/gsnorna/'};
 const css=`html[data-windows-titlebar] div:has(>[data-rightbar-col]):has(.dsh-gsnorna){grid-template-columns:var(--dsh-windows-sidebar-width,280px) minmax(0,1fr) 0!important} .dsh-gsnorna{height:100%;width:100%;min-height:0;min-width:0;display:flex;flex:1;flex-direction:column;overflow:hidden;background:var(--dsw-alias-bg-base,#fff);color:var(--dsw-alias-label-primary,#243047);padding:0;box-sizing:border-box}.dsh-gsnorna>header{padding:10px clamp(12px,1.5vw,24px);display:flex;gap:10px;align-items:center;border-bottom:1px solid var(--dsw-alias-border-l2,#e6e9ed);flex-shrink:0}.dsh-gsnorna>header strong{font-size:15px;margin-right:auto}.dsh-gsnorna button{font:inherit;color:inherit;background:var(--dsw-alias-bg-layer-1,#fff);border:1px solid var(--dsw-alias-border-l2,#d9dfdf);border-radius:8px;padding:7px 12px;cursor:pointer}.dsh-gsnorna iframe{display:block;border:0;width:100%;height:0;flex:1 1 0%;min-height:0;min-width:0;background:var(--dsw-alias-bg-base,#fff)}.dsh-gsnorna-status{padding:30px;color:var(--dsw-alias-label-secondary,#5b6b65)}.dsh-gsnorna-status[role=alert]{color:var(--dsw-alias-state-error-primary,#a53434)}@media(max-width:700px){.dsh-gsnorna>header{gap:6px}.dsh-gsnorna button{padding:6px 9px}}.dsh-gsnorna{container-type:inline-size;container-name:gsnorna-shell}.dsh-gsnorna>header.gsnorna-bar{height:36px;min-height:36px;padding:3px 6px;gap:6px;position:relative;z-index:10}.dsh-gsnorna>header.gsnorna-bar button{font-size:11px;padding:4px 8px;border-radius:5px;white-space:nowrap}.gsnorna-shell-actions{position:relative;font-size:11px}.gsnorna-shell-actions>summary{padding:4px 8px;cursor:pointer;list-style:none;border:1px solid var(--dsw-alias-border-l2,#d9dfdf);border-radius:5px}.gsnorna-shell-actions>div{position:absolute;right:0;top:30px;display:grid;gap:6px;z-index:30;width:130px;background:var(--dsw-alias-bg-layer-1,#fff);border:1px solid var(--dsw-alias-border-l2,#d9dfdf);padding:8px;border-radius:6px;box-shadow:0 6px 20px #0002}.gsnorna-shell-actions button{width:100%;text-align:left}.gsnorna-shell-actions>summary:focus-visible{outline:2px solid var(--dsw-alias-brand-primary,#087c70);outline-offset:2px}`;
 function Workspace({ctx}){
  // An inactive auxiliary pane can retain an empty host grid track.
  useEffect(()=>{ctx.layout.closeRightbar?.()},[ctx]);
  const [attempt,retry]=useState(0),[ready,setReady]=useState(false),[error,setError]=useState('');
  const frame=useRef(null),themeProbe=useRef(null),themeNonce=useRef((()=>{try{return crypto.randomUUID()}catch{return Math.random().toString(36).slice(2)+Date.now().toString(36)}})());
  function readTheme(){
   const probe=themeProbe.current;if(!probe)return null;
   const read=name=>{probe.style.color='var('+name+', rgba(0,0,0,0))';const value=getComputedStyle(probe).color;return value&&value!=='rgba(0, 0, 0, 0)'?value:null};
   const dark=document.body.hasAttribute('data-ds-dark-theme')||document.body.classList.contains('dark')||document.documentElement.classList.contains('dark');
   const pick=(name,fallback)=>read(name)||fallback,bg=pick('--dsw-alias-bg-base','#fff'),text=pick('--dsw-alias-label-primary','#243047'),accent=pick('--dsw-alias-brand-primary','#087c70');
   return {channel:'dsh-gsnorna-design',type:'theme',nonce:themeNonce.current,dark,tokens:{
    '--wb-bg':bg,'--wb-bg-raised':pick('--dsw-alias-bg-layer-1',bg),'--wb-bg-sunken':pick('--dsw-alias-bg-layer-2',bg),
    '--wb-text':text,'--wb-text-secondary':pick('--dsw-alias-label-secondary',text),'--wb-text-muted':pick('--dsw-alias-label-tertiary',text),
    '--wb-border':pick('--dsw-alias-border-l2',dark?'rgba(255,255,255,.14)':'#e6e9ed'),'--wb-border-strong':pick('--dsw-alias-border-l3',dark?'rgba(255,255,255,.2)':'#d9dfdf'),
    '--wb-accent':accent,'--wb-accent-strong':'color-mix(in srgb, '+accent+' 85%, '+text+')','--wb-accent-weak':'color-mix(in srgb, '+accent+' 14%, '+bg+')',
    '--wb-accent-text':pick('--dsw-alias-link',accent),'--wb-on-accent':pick('--dsw-alias-label-primary-inverted','#fff'),'--wb-focus-ring':'color-mix(in srgb, '+accent+' 35%, transparent)',
    '--wb-danger':pick('--dsw-alias-state-error-primary','#a53434'),'--wb-success':pick('--dsw-alias-state-success-primary','#16836e'),'--wb-warn':pick('--dsw-alias-state-warn-primary','#a65b0a'),
    '--wb-notice-bg':dark?'#3a2a12':'#fff6e8','--wb-shadow':dark?'rgba(0,0,0,.45)':'rgba(24,29,44,.10)'
   }};
  }
  function pushTheme(){const frameWindow=frame.current?.contentWindow,payload=readTheme();if(frameWindow&&payload)frameWindow.postMessage(payload,location.origin)}
  useEffect(()=>{const probe=document.createElement('span');probe.setAttribute('aria-hidden','true');probe.style.cssText='position:absolute;left:-9999px;top:0;width:0;height:0;overflow:hidden;pointer-events:none';document.body.append(probe);themeProbe.current=probe;const observer=new MutationObserver(pushTheme);observer.observe(document.documentElement,{attributes:true,attributeFilter:['class','style','data-ds-dark-theme']});observer.observe(document.body,{attributes:true,attributeFilter:['class','style','data-ds-dark-theme']});window.addEventListener('focus',pushTheme);return()=>{observer.disconnect();window.removeEventListener('focus',pushTheme);themeProbe.current=null;probe.remove()}},[]);
  useEffect(()=>{let alive=true,timer,failures=0;setReady(false);setError('');
   const connect=async()=>{try{const host=await fetch('gsnorna-api/health',{credentials:'same-origin',signal:AbortSignal.timeout(20000)}),info=await host.json();if(!host.ok||!Array.isArray(info.modules)||!info.modules.includes('gsnorna'))throw Error('RNA 后台尚未就绪，正在重试');const r=await fetch(MODULE.path+'health',{credentials:'same-origin',signal:AbortSignal.timeout(60000)}),v=await r.json();if(!r.ok||!v.ok)throw Error(v.error||'RNA 服务暂不可用');if(alive){setError('');setReady(true);}}catch(e){if(alive){setError(e.message+'；正在自动重新连接');timer=setTimeout(connect,Math.min(15000,1000*2**Math.min(failures++,4)));}}};connect();
   return()=>{alive=false;clearTimeout(timer)};
  },[attempt]);
  return h('section',{className:'dsh-gsnorna','aria-label':'gSnoRNA design'},
   h('header',{className:'gsnorna-bar'},h('strong',null,MODULE.label),h('details',{className:'gsnorna-shell-actions'},h('summary',null,'面板选项'),h('div',null,h('button',{onClick:()=>retry(n=>n+1)},'重新连接'),h('button',{onClick:()=>ctx.layout.selectPanel(null)},'返回对话')))),
   error?h('div',{className:'dsh-gsnorna-status',role:'alert'},'连接失败：'+error):ready?h('iframe',{key:'gsnorna-'+attempt,ref:frame,onLoad:pushTheme,src:MODULE.path,title:MODULE.label,sandbox:'allow-scripts allow-same-origin allow-forms allow-downloads',referrerPolicy:'no-referrer'}):h('div',{className:'dsh-gsnorna-status',role:'status'},'正在连接 gSnoRNA design 服务…'));
 }
 function apply(ctx){
  ctx.effect(()=>{const style=document.createElement('style');style.textContent=css;document.head.append(style);return()=>style.remove()},'gsnorna-design: styles');
  ctx.slots.inject('main',()=>ctx.slots.register({name:'main',key:'gsnorna-design',inject:()=>({ctx})},Workspace));
  ctx.slots.inject('sidebar.panellist',()=>ctx.slots.register({name:'sidebar.panellist',id:'gsnorna-design',order:6,label:'gSnoRNA design'},()=>h('svg',{width:18,height:18,viewBox:'0 0 24 24',fill:'none',stroke:'currentColor',strokeWidth:1.6,strokeLinecap:'round',strokeLinejoin:'round','aria-hidden':true},h('path',{d:'M10 2v5L7 9H5a3 3 0 0 0 0 6h3l2 3v1a2 2 0 0 0 4 0v-1l2-3h3a3 3 0 0 0 0-6h-2l-3-2V2M10 4h4M10 7h4M7 11v2M17 11v2M11 17h2'}))));
 }
 return {inject,apply};
}});
