const MODULE='/gsnorna-api/gsnorna';
const THEME=`<style id="rna-theme-style">
:root{color-scheme:light;--ink:var(--wb-text,#182625);--muted:var(--wb-text-secondary,#60706e);--line:var(--wb-border,#dce5e2);--paper:var(--wb-bg,#f5f8f6);--card:var(--wb-bg-raised,#fff);--teal:var(--wb-accent,#087c70);--deep:var(--wb-accent-strong,#07584f);--mint:var(--wb-accent-weak,#e7f5f1);--amber:var(--wb-warn,#a65b0a);--rose:var(--wb-danger,#9e3434);--shadow:0 12px 36px var(--wb-shadow,rgba(22,53,44,.08))}
:root[data-theme="dark"]{color-scheme:dark}
html,body{min-height:100%;background:var(--paper);color:var(--ink)}body{overflow:auto}.wrap{width:100%;max-width:none;min-height:100vh;margin:0;padding:clamp(16px,2vw,30px) clamp(16px,2.4vw,38px) 44px}.hero{align-items:center}.hero p{max-width:900px}.layout{grid-template-columns:minmax(280px,360px) minmax(0,1fr);gap:clamp(14px,1.5vw,24px);align-items:start}.layout>.card{min-width:0}.results{min-height:0}.card,.candidate{background:var(--card);color:var(--ink);border-color:var(--line);box-shadow:var(--shadow)}textarea,input,select{background:var(--wb-bg-raised,var(--card));color:var(--ink);border-color:var(--wb-border-strong,var(--line))}textarea::placeholder,input::placeholder{color:var(--wb-text-muted,var(--muted))}.hintbox,.stat,.metric,.seq,.rule,.alignment-panel{background:var(--wb-bg-sunken,var(--paper));color:var(--ink);border-color:var(--line)}.empty{border-color:var(--line);color:var(--muted)}.structure-scroll{background:var(--card);border-color:var(--line)}.structure-caption,.field small,.note{color:var(--muted)}.structure-title,.card h2,.field label,.legend,.candhead strong,.metric b,.stat b{color:var(--ink)}.fold{color:var(--wb-text-secondary,var(--muted))}.edit{background:var(--wb-notice-bg,var(--mint));color:var(--wb-warn,var(--amber))}.error{background:color-mix(in srgb,var(--wb-danger,#9e3434) 12%,var(--paper));color:var(--wb-danger,#9e3434)}.badge.pass{background:color-mix(in srgb,var(--wb-success,#16836e) 16%,var(--card));color:var(--wb-success,#146751)}.badge.fail{background:var(--wb-notice-bg,var(--mint));color:var(--wb-warn,var(--amber))}.candidate.pass{border-left-color:var(--wb-success,#16836e)}.candidate.fail{border-left-color:var(--wb-warn,#c98c35)}.btn{background:var(--teal);color:var(--wb-on-accent,#fff)}.btn:hover{background:var(--deep)}.copy{color:var(--wb-accent-text,var(--teal));border-color:var(--line)}.details summary,.eyebrow{color:var(--wb-accent-text,var(--teal))}.runtime{background:var(--mint);border-color:var(--line);color:var(--wb-accent-text,var(--teal))}textarea:focus,input:focus,select:focus{border-color:var(--teal);box-shadow:0 0 0 3px var(--wb-focus-ring,color-mix(in srgb,var(--teal) 18%,transparent))}
#rna-zoom{background:var(--wb-bg-raised,var(--card));color:var(--ink);border-color:var(--line)}#rna-zoom button{background:var(--wb-bg-sunken,var(--paper));color:var(--ink);border-color:var(--line)}
@media(max-width:850px){.wrap{padding:16px 14px 32px}.layout{grid-template-columns:minmax(0,1fr)}.hero{display:block}.runtime{display:inline-block;margin-top:14px}.summary{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:540px){.hero h1{font-size:28px}.card{padding:16px}.grid2{grid-template-columns:1fr}.summary{grid-template-columns:1fr}.candhead{align-items:flex-start;flex-wrap:wrap}.candidate-overview{grid-template-columns:1fr}.candidate-plot{grid-row:1}.metrics{grid-template-columns:1fr!important}.metric:last-child{grid-column:auto}}
</style>
<script id="rna-theme-code">(()=>{
 const channel='dsh-gsnorna-design',root=document.documentElement;let nonce='';
 window.addEventListener('message',event=>{
  const message=event.data;if(event.source!==parent||event.origin!==location.origin||!message||message.channel!==channel||message.type!=='theme')return;
  if(!nonce){if(typeof message.nonce!=='string'||message.nonce.length<24)return;nonce=message.nonce}else if(message.nonce!==nonce)return;
  if(!message.tokens||typeof message.tokens!=='object')return;
  for(const [name,value] of Object.entries(message.tokens))if(/^--wb-[a-z-]+$/.test(name)&&typeof value==='string'&&value.length<160&&!/[;{}<>]/.test(value))root.style.setProperty(name,value);
  root.dataset.theme=message.dark?'dark':'light';event.preventDefault();
 });
})();</script>`;
const ZOOM=`<style>dialog#rna-zoom{width:min(92vw,1500px);max-width:1500px;height:88vh;max-height:94vh;box-sizing:border-box;padding:14px;border:1px solid var(--wb-border,#ccd5d1);border-radius:12px;background:var(--wb-bg-raised,#fff);color:var(--wb-text,#243047)}#rna-zoom::backdrop{background:rgba(15,25,25,.55)}#rna-zoom header{display:flex;align-items:center;justify-content:space-between;height:34px;font:14px system-ui}#rna-zoom button{padding:6px 16px;border:1px solid var(--wb-border,#ccd5d1);border-radius:7px;background:var(--wb-bg-sunken,#fff);color:var(--wb-text,#243047);cursor:pointer}#rna-zoom img{display:block;width:100%;height:calc(100% - 40px);object-fit:contain}</style>
<dialog id="rna-zoom" aria-label="RNA 二级结构放大图"><header><strong>RNA 二级结构</strong><button type="button" aria-label="关闭结构图">关闭</button></header><img alt="当前候选的 RNA 二级结构放大图"></dialog>
<script id="rna-zoom-code">(()=>{
 const viewer=document.getElementById('rna-zoom'),image=viewer.querySelector('img');
 viewer.querySelector('button').addEventListener('click',()=>viewer.close());
 viewer.addEventListener('close',()=>{image.src=''});
 document.addEventListener('click',async event=>{
  const copy=event.target.closest('button[data-copy]');
  if(copy){
   event.preventDefault();event.stopImmediatePropagation();
   const sequence=copy.closest('article').querySelector('.seq');
   try{await parent.navigator.clipboard.writeText(sequence.textContent.trim());copy.textContent='已复制';setTimeout(()=>{copy.textContent='复制序列'},1500)}
   catch{const range=document.createRange();range.selectNodeContents(sequence);const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);copy.textContent='已选中，请按 Ctrl+C'}
   return;
  }
  const link=event.target.closest('a[href]');if(!link)return;
  const url=new URL(link.href,location.href);
  if(!url.pathname.startsWith('/gsnorna-api/gsnorna/api/structure/'))return;
  event.preventDefault();image.src=link.href;viewer.showModal();
 },true);
})();</script>`;
export function adaptDesignerHTML(html){
 return html.replace(/<title>[^<]*<\/title>/,'<title>gSnoRNA design</title>')
  .replace(/(['"])\/api\//g,'$1'+MODULE+'/api/')
  .replaceAll('单独打开大图','放大查看')
  .replace('</head>',THEME+'</head>')
  .replace('</body>',ZOOM+'</body>');
}
