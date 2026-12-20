'use strict';
const $=id=>document.getElementById(id),clone=structuredClone;
const el=(tag,txt,cls)=>{let n=document.createElement(tag);if(txt!=null)n.textContent=txt;if(cls)n.className=cls;return n};
const button=(t,f,cls)=>{let n=el("button",t,cls);n.onclick=f;return n};
const panel=$("panel"),key=document.querySelector('meta[name=desk]').content;
async function api(op,more={}) {
 const r=await fetch('/desk',{method:'POST',headers:{'Content-Type':'application/json','X-Desk-Key':key},body:JSON.stringify({op,...more})});
 const result=await r.json();if(!r.ok)throw Error(result.error||'请求未成功');return result
}
const fail=e=>{$("error").textContent=e.message||e};
window.addEventListener('unhandledrejection',e=>fail(e.reason));
let defaults={},draftSource=false,saving=false;
let raw,original,rev,catalog,scene=0,tab='镜头',layer=0,timing,clean=false,playing=false;
let custom=false,movie=null,reference=null,showCut=false,failedMovie=false;
const film=$("film"),thumbs=new Map();
let undo=[],redo=[],pending=false,next=false,dragged=-1,gesture,seq=0,version=0,busy=false;
const current=()=>raw.scenes[scene],dirty=()=>JSON.stringify(raw)!==original;
const round=n=>Math.round(n*1000)/1000;
function persist(){
 const changed=dirty()||draftSource;$("saved").textContent=changed?'有改动':'已保存';
 $("saved").style.color=changed?'#ffe39d':'';$("save").disabled=!changed||busy||saving;
 $("undo").disabled=!undo.length;$("redo").disabled=!redo.length
}
function snapshot(){undo.push(clone(raw));if(undo.length>70)undo.shift();redo=[]}
function change(f,full=true){if(draftSource){fail("请先应用源码或放弃源码改动");return}snapshot();f();version++;if(full)refresh();else{persist();inspect()}}
function history(a,b){if(!a.length)return;b.push(clone(raw));raw=a.pop();scene=Math.min(scene,raw.scenes.length-1);version++;refresh()}
$("undo").onclick=()=>history(undo,redo);$("redo").onclick=()=>history(redo,undo);
async function save(validate=false){
 if(saving||busy)throw Error('请等待当前任务完成。');
 document.activeElement?.blur();
 if(draftSource){
  let parsed;
  try{parsed=JSON.parse($("source").value)}catch{throw Error("分镜源码格式有误，请修正后再保存。")}
  if(!parsed?.scenes?.length||!parsed.scenes.every(s=>s?.lines?.length))throw Error("缺少镜头或台词");
  draftSource=false;change(()=>raw=parsed)
 }
 if(!dirty()&&!validate)return;
 const serialized=JSON.stringify(raw);
 saving=true;persist();
 try{const result=await api('save',{raw,rev});rev=result.rev;original=serialized;
  if(native)native.postMessage(JSON.stringify({action:'saved',title:result.title}));inspect();
  if(dirty()||draftSource)throw Error('分镜有新改动，请再保存一次。')
 }
 finally{saving=false;persist()}
}
$("save").onclick=()=>save().catch(fail);
function pick(i){if(draftSource){fail("请先应用源码或撤销编辑");return}scene=i;layer=0;stop();$("pos").value=showCut?0:800;if(showCut)seek();refresh()}
function move(i,j){
 if(j<0||i===j||j>=raw.scenes.length)return;
 change(()=>{const v=raw.scenes.splice(i,1)[0];raw.scenes.splice(j,0,v);scene=j;if(!i||!j)delete raw.hook})
}
$("up").onclick=()=>move(scene,scene-1);$("down").onclick=()=>move(scene,scene+1);
$("remove").onclick=()=>{if(raw.scenes.length>1)change(()=>{raw.scenes.splice(scene,1);if(!scene)delete raw.hook;scene=Math.max(0,scene-1)})};
$("copy").onclick=()=>change(()=>{let copy=clone(current());for(let t of copy.lines)if(typeof t==='object')delete t.id;raw.scenes.splice(++scene,0,copy)});
$("add").onclick=()=>switchTo("模板");
function tabs(){let t=$("tabs");t.replaceChildren();
 for(const name of ['镜头','数据','配音','图层','模板','角色','栏目','源码'])t.append(button(name,()=>switchTo(name),tab===name?'on':''))}
function switchTo(name){if(draftSource){fail("请先应用源码或撤销编辑");return}tab=name;tabs();fields();panel.parentElement.scrollTop=0}
function originalPanel(s){
 if(!reference)return;
 // After moves or edits, never assume that the nth shot is still the nth original.
 const ids=new Set(s.lines.map(x=>x?.id).filter(Boolean));
 const panels=reference.panels,byLine=panels.filter(p=>p.lines.some(c=>ids.has(c.id)));
 if(byLine.length===1)return byLine[0];
 const named=panels.filter(p=>p.chapter===s.chapter&&p.view===s.view);
 if(named.length===1)return named[0]
}
function cutTracks(draft){
 return {...reference,panels:raw.scenes.map((s,i)=>{
  const p=originalPanel(s);
  return p?{...p,chapter:s.chapter,matched:true}:draft.panels[i]
 })}
}
function thumb(pic,p){
 const src=thumbs.get(p?.start);pic.hidden=!src;
 if(src)pic.src=src
}
function prepareThumbnails(){
 if(!movie||!reference)return;
 // A single decoder for the whole list, regardless of how many shots there are.
 const reader=el('video'),canvas=el('canvas');reader.muted=true;reader.preload='metadata';
 let i=0;
 const advance=()=>{
  const p=reference.panels[i];
  if(!p||i>=100){reader.removeAttribute('src');reader.load();return}
  reader.currentTime=(p.start+Math.floor((p.end-p.start)*.76))/30
 };
 reader.onloadedmetadata=advance;
 reader.onseeked=()=>{
  if(!reader.videoWidth||!reader.videoHeight)return;
  canvas.width=360;canvas.height=Math.max(1,Math.min(640,Math.round(360*reader.videoHeight/reader.videoWidth)));
  canvas.getContext('2d').drawImage(reader,0,0,canvas.width,canvas.height);
  thumbs.set(reference.panels[i].start,canvas.toDataURL('image/jpeg',.84));
  if(showCut)Array.from($('scenes').children).forEach((b,j)=>thumb(b.querySelector('img'),originalPanel(raw.scenes[j])));
  i++;advance()
 };
 reader.src=movie
}
function aside(){
 const list=$("scenes");list.replaceChildren();const id=++seq;
 raw.scenes.forEach((s,i)=>{
  const item=button('',()=>pick(i),'scene'+(i===scene?' on':'')),pic=el("img"),row=el("span");
  pic.alt="";row.append(el("em",String(i+1).padStart(2,'0')),document.createTextNode(s.chapter),el("small",''));
  item.append(pic,row);list.append(item);item.draggable=true;item.ondragstart=()=>dragged=i;
  if(showCut){
   let p=originalPanel(s);thumb(pic,p);row.lastChild.textContent=p?secs(p).toFixed(1)+'s':''
  }
  item.ondragover=e=>e.preventDefault();item.ondrop=e=>{e.preventDefault();if(dragged>=0)move(dragged,i);dragged=-1}
 });
 if(showCut)return;
 (async()=>{for(let i=0;i<raw.scenes.length;i++){
  if(id!==seq)return;
  try{const v=await api("inspect",{raw,scene:i,at:.86,clean:true});if(id!==seq)return;
    list.children[i].querySelector("img").src=v.frame;list.children[i].querySelector("small").textContent=secs(v.time.panels[i]).toFixed(1)+'s'
  }catch{break}
 }})()
}
function secs(p){return p?(p.end-p.start)/30:4}
function seconds(){return secs(timing?.panels[scene])*$("pos").value/1000}
function clock(){
 const p=timing?.panels[scene];if(!p)return;
 const f=p.start+Math.min(p.end-p.start-1,Math.round(seconds()*30));
 $("current").textContent=(p.matched?f/30:seconds()).toFixed(2);
 $("total").textContent=(p.matched?p.end/30:secs(p)).toFixed(2)+'s';
 [...$("audio").children].forEach((b,i)=>{let c=p.lines[i];if(c)b.classList.toggle("active",f>=c.start&&f<c.end)});
 if(showCut&&!$('fallback').hidden){
  const cue=p.lines.find(c=>c.start<=f&&c.end>f);
  $('fallback').replaceChildren(el('div',cue?.text||p.chapter),el('small',p.matched?(failedMovie?'无法播放原片，已显示原字幕':'未找到原片，已显示原字幕'):'草稿 · 暂无对应原片'))
 }
}
function tracks(){
 let p=timing.panels[scene];if(!p)return;
 $("trackTitle").textContent=p.matched?'原片字幕':showCut?'草稿字幕':'时间线';
 $("duration").textContent=(p.matched?'原片共 ':'预计 ')+((p.matched?reference:defaults.time).frames/30).toFixed(1)+' 秒';
 $("visual").replaceChildren(...timing.panels.map((v,i)=>{let b=button((i+1)+'  '+v.chapter,()=>pick(i),i===scene?'on':'');b.style.flex=secs(v);b.title=v.chapter;return b}));
 $("audio").replaceChildren(...p.lines.map(c=>{
  let b=button(c.text,()=>{$("pos").value=1000*((p.matched?c.start:(c.hit??c.start))-p.start)/(p.end-p.start);scrub()});
  b.title=(c.start/30).toFixed(2)+' – '+(c.end/30).toFixed(2)+' 秒\n'+c.text;b.style.flex=c.end-c.start;
  if(c.hit!=null){let i=el('i');i.style.left=100*(c.hit-c.start)/(c.end-c.start)+'%';b.append(i)}return b
 }));displayCut();clock()
}
function displayCut(){
 const matched=timing?.panels[scene]?.matched;
 const free=showCut&&movie&&!failedMovie&&!reference;
 film.hidden=!(free||showCut&&movie&&matched&&!failedMovie);film.controls=!!free;
 $('frame').hidden=showCut;$('playback').hidden=!!free;
 $('fallback').hidden=!showCut||!film.hidden;
 $('clean').hidden=showCut;
 if(!film.hidden&&!free)seek()
}
function seek(){
 const p=timing?.panels[scene];
 if(p?.matched&&!film.hidden&&film.readyState>=1){
  film.currentTime=(p.start+Math.min(p.end-p.start-1,Math.round(seconds()*30)))/30
 }
}
function scrub(){stop();if(showCut){seek();clock()}else inspect()}
film.onloadedmetadata=seek;
film.onerror=()=>{failedMovie=true;stop();displayCut();clock()};
film.onended=()=>stop();
async function inspect(){
 if(pending){next=true;return}pending=true;
 const id=version,i=scene;
 try{
  let result=await api("inspect",{raw,scene,at:+$("pos").value/1000,clean});
  if(id!==version||i!==scene)return;
  defaults=result;
  for(let text of panel.querySelectorAll("[data-cue]"))text.textContent=result.time.panels[i]?.lines[text.dataset.cue]?.text||"";

  $("error").textContent=result.claims?.length?'原结论失效，需重新核对。'+result.claims.join(' '):'';
  if(result.frame)$("frame").src=result.frame;$("name").textContent=result.title;$("theme").value=result.theme;
  const track=showCut&&reference?cutTracks(result.time):result.time;
  if(JSON.stringify(timing)!==JSON.stringify(track)||$("visual").dataset.scene!==String(i)){
   timing=track;$("visual").dataset.scene=String(i);tracks()
  }
  clock();
  if($("calc")){
   $("calc").replaceChildren();for(let [k,v] of Object.entries(result.data))if(k in (raw.derive||{})&&(k!=="gap"||custom)){
    const row=el('div',null,'row');row.append(el("span",dataName(k)),el("b",typeof v==="number"?round(v):v));$("calc").append(row)
   }
   for(const note of result.report.review)$("calc").append(el("div",note,"warn"));
   let diff=Object.entries(result.report.changes).filter(([k])=>!k.includes(".values.")&&!k.startsWith("data."));
   if(diff.length)$("calc").append(el('h3','关联变化'));
   for(let [k,[o,v]] of diff.slice(0,16)){
    let row=el('div',o+' → '+v,'row minor');row.title=k;$("calc").append(row)
   }
  }
 }catch(e){if(id===version)fail(e)}
 finally{pending=false;if(next){next=false;inspect()}}
}
function refresh(){
 stop();scene=Math.max(0,Math.min(scene,raw.scenes.length-1));$("aspect").value=raw.aspect||"16:9";
 $("remove").disabled=raw.scenes.length<2;$("up").disabled=!scene;$("down").disabled=scene===raw.scenes.length-1;
 tabs();fields();persist();inspect();aside()
}
function stop(){playing=false;film.pause();$("play").textContent="▶"}
function play(){
 if(playing)return stop();playing=true;$("play").textContent="Ⅱ";
 const start=performance.now(),rate=secs(timing?.panels[scene]),initial=+$("pos").value>=980?0:+$("pos").value;
 if(!film.hidden&&timing?.panels[scene]?.matched){
  $('pos').value=initial;seek();
  const p=timing.panels[scene];
  function sync(){
   if(!playing)return;
   $('pos').value=(film.currentTime*30-p.start)*1000/(p.end-p.start);clock();
   if(film.currentTime*30>=p.end-1){stop();$('pos').value=1000;seek();clock()}else requestAnimationFrame(sync)
  }
  film.play().then(sync).catch(e=>{if(playing){stop();fail(e)}});return
 }
 function tick(){
  if(!playing)return;
  $("pos").value=initial+(performance.now()-start)/rate;
  if(showCut)clock();else if(!pending)inspect();
  if(+$("pos").value>=1000){stop();if(!showCut)inspect()}else setTimeout(tick,42)
 }tick()
}
$("play").onclick=play;$("pos").oninput=scrub;
$("clean").onclick=()=>{clean=!clean;$("clean").classList.toggle("on",clean);inspect()};
$("aspect").onchange=e=>change(()=>raw.aspect=e.target.value);
function brand(){let b=raw.identity;return raw.identity=typeof b==='string'?{profile:b}:(b||{})}
$("theme").onchange=e=>change(()=>{raw.theme=e.target.value;brand().theme=e.target.value;delete raw.accent});
const names={before:'上批入会',now:'本批入会',return_before:'上批复购',return_now:'本批复购',trial:'试算复购',period:'观察天数',gain:'新增差额',rate_before:'上批复购率 %',rate_now:'本批复购率 %',target:'追平所需',trial_rate:'试算复购率 %',gap:'交叉乘积差',orders:'总单量',fresh:'新品份数',classic:'原有菜品',comparison:'对照店',distance:'相差单量',difference:'变化差',minimum:'满减门槛',discount:'抵扣金额',paid:'实付金额',after:'今天进店',buyers:'成交人数',rate1:'昨日成交率 %',rate2:'今日成交率 %'};
function dataName(k){
 if('cups' in (raw.data||{})){
  const drinks={cups:'原销量 / 杯',extra:'新增销量 / 杯',off:'单杯降价 / 元',price:'单杯原价 / 元',cost:'单杯成本 / 元',trial:'试算新增 / 杯',sentences:'解说句数',net:'单杯贡献 / 元',loss:'让利 / 元',back:'补回 / 元',gap:'还差 / 元',again:'试算补回 / 元',remain:'试算差额 / 元'};
  if(drinks[k])return drinks[k]
 }
 return k==='before'&&raw.data?.buyers?'昨天进店':names[k]||k
}
function field(label,obj,k,def='',opts=null,root=panel,after=null){
 let n=el(opts&&typeof opts==='object'?'select':opts==='long'?'textarea':'input'),v=obj[k]??def;
 if(n.tagName==='SELECT')for(let [key,name] of Object.entries(opts))n.add(new Option(name,key));
 else if(opts==='color')n.type='color';
 else if(typeof v==='number'&&k!=="sync"){n.type='number';n.step='any'}
 n.value=String(v);n.setAttribute("aria-label",label);
 n.onchange=()=>change(()=>{
   let val=typeof v==='number'&&k!=='sync'?Number(n.value):typeof v==='boolean'?n.value==='true':n.value;
   if(k==="sync"&&typeof val==="string"&&/^\d+(\.\d+)?$/.test(val.trim()))val=Number(val);
   if(after)after(val);else if(val==='')delete obj[k];else obj[k]=val;
 },!!after);
 root.append(el('label',label),n);return n
}
function heading(text){panel.append(el('h3',text))}
function group(){let r=el("div",null,"line");panel.append(r);return r}
function two(a,b){let r=group();for(const args of [a,b]){let div=el("div");field(...args.slice(0,4),args[4],div);r.append(div)}}
const flags={true:"开",false:"关"},poses={idle:'站立',wave:'挥手',nod:'点头',point:'指向',open:'摊手',think:'思考'},expressions={smile:'微笑',neutral:'平静',surprise:'惊讶',focus:'专注'};
function fields(){
 if(draftSource&&$("source"))return;
 panel.replaceChildren();const s=current();
 $("frame").classList.toggle("editable",!showCut&&tab==='图层'&&!!s.layers?.length);
 if(tab==='镜头'){
  heading('镜头 '+String(scene+1).padStart(2,'0'));
  field("章节",s,"chapter");if(s.headline!=null)field("画面标题",s,"headline");
  for(let k of ["before","detail","unit"])if(s[k]!=null)field(({before:"起始值",detail:"显示内容",unit:"单位"})[k],s,k);
  if(!scene&&s.alternatives?.length){
   heading("开场方案");const row=group();
   s.alternatives.forEach((a,i)=>row.append(button("方案 "+(i+1),()=>change(()=>raw.hook=i+1),(raw.hook||1)===i+1?"on":"")))
  }
  if(s.view==="layout"){
   s.labels.forEach((l,i)=>two(["名称",s.labels,i],["数值",s.numbers,i]));
   for(let i=s.labels.length;i<s.numbers.length;i++)field("值 "+(i+1),s.numbers,i)
  }
  two(["镜前停留 / 秒",s,"lead",.25],["镜后停留 / 秒",s,"tail",.38]);
  heading("解说字幕");
  for(let [i,l] of s.lines.entries()){
   if(typeof l==='string')field("第 "+(i+1)+" 句",s.lines,i,'','long');
   else if(typeof l.text==="string"&&!l.text.includes("{{"))field("第 "+(i+1)+" 句",l,"text",'','long');
   else {let cue=el('p',defaults.time?.panels[scene]?.lines[i]?.text||'随数据自动切换','row');cue.dataset.cue=i;panel.append(cue)}
  }
  if(custom)panel.append(button('片尾关注动画',()=>{switchTo('栏目');panel.querySelector('[aria-label="片尾关注动画"]').focus()},'full'));
  if(raw.data)panel.append(button('修改案例数据',()=>switchTo('数据'),'full'));
  panel.append(button('调整读法与重音',()=>switchTo('配音'),'full'))
 }else if(tab==='数据'){
  heading('案例数据');
  for(let [k,v] of Object.entries(raw.data||{}))if(typeof v==='number')field(dataName(k),raw.data,k);
  if(!raw.data)panel.append(el('p','这个工程的图表值可在镜头或源码中修改。','hint'));
  heading("试算与复核");let calc=el("div");calc.id="calc";panel.append(calc);inspect()
 }else if(tab==='配音'){
  field("默认速度",raw,"speed",1.04);
  field("主播音色描述",raw,"voice_style","","long");
  field("参考音频（工程内 WAV）",raw,"voice_ref","");
  panel.append(el('small','使用经授权的参考音频。切换主播不会覆盖锁定的句子。'));
  let map=el('div');panel.append(map);
  for(let [i,line] of s.lines.entries()){
   let l=typeof line==='string'?{text:line}:line;
   const id=l.id||((scene+1)+'.'+(i+1));
   heading('第 '+(i+1)+' 句');
   const f=(name,k,def,opt)=>field(name,l,k,def,opt,panel,val=>{if(val==='')delete l[k];else l[k]=val;s.lines[i]=l});
   if(typeof l.text==='string')f('字幕','text','','long');else panel.append(el('p',defaults.time?.panels[scene]?.lines[i]?.text||'数据联动','muted'));
   if(typeof l.read!=='object')f("读法（空白沿用字幕）","read","",'long');
   if(!l.audio)f("语气","delivery","",{"":"默认",提问:"提问",铺垫:"铺垫",讲解:"讲解",转折:"转折",落点:"落点"});
   if(l.read!=null)panel.append(el('small','字幕和读法独立保存。改动后请核对两项。'));
   f('动作落点词或秒数','sync',l.sync??'');
   if(raw.speakers)f("说话人","speaker","",{"":"主播",...Object.fromEntries(Object.keys(raw.speakers).map(x=>[x,x]))});
   f('句后停顿 / 秒','pause',.15);
   if(raw.character)f("角色动作","gesture","",{"":"默认",...poses});
   if(!l.sfx||typeof l.sfx==='string')f('提示音','sfx','',{'':'无',ping:'提示',up:'上升',down:'下降',tap:'点按'});
   if(!custom){
    const r=group();r.append(button("原配留档",()=>job('takes',{line:id,op:'capture'})),button("试录两版",()=>job('takes',{line:id,op:'generate',value:2})));
    let slots=el('div');panel.append(slots);slots.dataset.line=id
   }
   if(s.lines.length>1)panel.append(button('移除此句',()=>change(()=>s.lines.splice(i,1)),'minor'));
   panel.append(el("hr"))
  }
  panel.append(button("添加一句",()=>change(()=>s.lines.push({text:"补充一句解说。"})),"full"));
  if(!custom)recordings()
 }else if(tab==='图层'){
  for(let types of [[['text','文字'],['circle','圆圈']],[['arrow','箭头'],['box','方框']]]){
   let r=group();
   for(let [t,label] of types)r.append(button("＋ "+label,()=>change(()=>{
     s.layers??=[];layer=s.layers.push({type:t,...(t==="text"?{text:"重点"}:{}),size:72,x:.5,y:.5,color:"#ffd572"})-1
   })))
  }
  if(!s.layers?.length)return;
  layer=Math.min(layer,s.layers.length-1);
  let row=group();s.layers.forEach((l,i)=>row.append(button(String(i+1),()=>{layer=i;fields()},i===layer?'on':'')));
  let l=s.layers[layer];if(!showCut)panel.append(el('p','拖动画面放置当前图层。坐标采用画面宽高的比例。','hint'));
  if(l.type==='text')field("文字",l,"text");
  two(["大小",l,"size",72],["颜色",l,"color","#ffffff","color"]);two(["横向",l,"x",.5],["纵向",l,"y",.5]);
  two(["角度",l,"angle",0],["缩放",l,"scale",1]);two(["出现 / 秒",l,"start",0],["消失 / 秒",l,"end",round(secs(timing?.panels[scene]))]);
  two(["淡入淡出",l,"fade",.14],["不透明度",l,"opacity",1]);
  panel.append(button("在当前时间添加关键帧",()=>change(()=>{
    const time=round(seconds());l.keys=(l.keys||[]).filter(k=>k.time!==time);
    l.keys.push({time,x:l.x,y:l.y,scale:l.scale??1,angle:l.angle??0});l.keys.sort((a,b)=>a.time-b.time)
  }),"full"));
  for(const [i,k] of (l.keys||[]).entries()){
   let row=group();row.append(button('◆  '+k.time+' s',()=>{$('pos').value=1000*k.time/secs(timing.panels[scene]);scrub()}),button('移除',()=>change(()=>l.keys.splice(i,1))));
   two(["横向",k,"x",.5],["纵向",k,"y",.5]);two(["角度",k,"angle",0],["缩放",k,"scale",1])
  }
  panel.append(button('删除图层',()=>change(()=>s.layers.splice(layer,1)),'full'))
 }else if(tab==='模板'){
  heading("点击插入下一个镜头");
  for(const g of new Set(Object.values(catalog).map(v=>v.group))){
   heading(g);let grid=el("div",null,"grid");panel.append(grid);
   for(let [k,item] of Object.entries(catalog)){
    if(item.group!==g)continue;
    let b=button(item.title,()=>change(()=>{let l=clone(item);l.chapter=item.title;l.lines=[{text:item.title+"，你发现了什么？"}];raw.scenes.splice(++scene,0,l);tab="镜头"}));
    let img=el('img');img.alt='';b.prepend(img);grid.append(b);
    api("thumb",{layout:k}).then(v=>img.src=v.src)
   }
  }
 }else if(tab==='角色'){
  let c=raw.character;const isHost=raw.scenes.some(v=>v.view==='host');
  let row=group();for(let [k,label] of [['host','讲解员'],['robot','机器人'],...(isHost?[]:[['','关闭']])])
   row.append(button(label,()=>change(()=>{
    if(k){brand().actor=false;raw.character={...(typeof c==='object'?c:{}),model:k,position:c?.position||(isHost?'stage':'badge')}}
    else delete raw.character
   }),(c?.model||'')===k?'on':''));
  if(c&&typeof c==='object'){
   field('位置',c,'position','stage',{stage:'舞台',left:'左侧',right:'右侧',badge:'角标'});
   two(['姿态',c,'pose','idle',poses],['表情',c,'expression','smile',expressions]);
   two(['头发',c,'haircut','crop',{crop:'短发',bun:'发髻',none:'无'}],['眼镜',c,'glasses',true,flags]);
   two(['转向',c,'yaw',-12],['俯仰',c,'pitch',2]);two(['灯光角度',c,'light',-38],['缩放',c,'zoom',1]);
   for(const [k,name,def] of [['shirt','上衣','#6856e7'],['hair','发色','#412e43'],['skin','肤色','#ffc69f'],['pants','裤装','#30315c'],['accent','配饰','#ffd463']])field(name,c,k,def,'color');
   panel.append(button("在此刻添加角色关键帧",()=>change(()=>{
    const time=round(seconds()+(timing?.panels[scene]?.start||0)/30);
    let k={time};for(let f of ["pose","expression","yaw","pitch","light","zoom"])if(c[f]!=null)k[f]=c[f];
    k.yaw??=-12;c.keyframes=(c.keyframes||[]).filter(v=>v.time!==time).concat(k).sort((u,v)=>u.time-v.time)
   }),"full"));
   (c.keyframes||[]).forEach((k,i)=>{let row=group();row.append(el('span','◆ '+k.time+' s'),button("移除",()=>change(()=>c.keyframes.splice(i,1))));two(['转向',k,'yaw',-12],['灯光',k,'light',-38])})
  }
 }else if(tab==='栏目'){
  field('视频标题',raw,'title');field("栏目名称",{series:defaults.series??raw.series},'series','',null,panel,v=>{raw.series=v;brand().series=v});field('角标说明',raw,'note');
  const c=typeof raw.identity==='string'?{profile:raw.identity}:raw.identity||{};
  field("风格",c,"profile","",{"":"自定义",business:"经营科普",training:"红金培训"},panel,val=>{let b=brand();if(val)b.profile=val;else delete b.profile;delete b.theme;delete raw.theme});
  field('配乐',{music:typeof c.music==='object'?c.music.style:c.music===false?'':c.music||defaults.music||''},'music','',{'':'关闭',...(defaults.music==='file'?{file:'已选本地音乐'}:{}),warm:'轻柔',bright:'轻快'},panel,val=>{if(val!=='file')brand().music=val||false});
  field('标志图片或 GIF',c,'logo','',null,panel,v=>brand().logo=v||false);
  field("烧录字幕",raw,"burn",true,flags);if(typeof raw.brand!=='object')field('独立片头片尾',raw,'brand',false,flags);
  const mode=typeof raw.follow==='string'?'text':raw.follow===false?'off':'auto';
  field('片尾关注动画',{mode},'mode','auto',{auto:'默认',text:'自定义文案',off:'关闭'},panel,v=>{
   raw.follow=v==='text'?(defaults.follow||'关注我，了解更多内容'):v==='auto'
  });
  if(mode==='text')field('片尾文案（1–20 字）',raw,'follow','',null,panel,v=>raw.follow=v).maxLength=20;
  else if(mode==='auto'&&defaults.follow)panel.append(el('small',defaults.follow));
  if(raw.cover?.lines){heading('封面');raw.cover.lines.forEach((v,i)=>field('第 '+(i+1)+' 行',raw.cover.lines,i))}
 }else{
  let n=el('textarea',null,'mono');n.id='source';n.oninput=()=>{draftSource=true;$('save').disabled=false;$('saved').textContent='源码未应用'};n.value=JSON.stringify(raw,null,2);panel.append(n);
  panel.append(button('应用分镜',()=>{try{let v=JSON.parse(n.value);if(!v.scenes?.length||!v.scenes.every(s=>s.lines?.length))throw Error('缺少镜头或台词');draftSource=false;change(()=>raw=v)}catch(e){fail(e)}},"full"));
  panel.append(button("放弃源码改动",()=>{draftSource=false;fields();persist()},"full"));
  panel.append(button('下载 episode.json',()=>{let a=el('a');a.download='episode.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(raw,null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)},"full"))
 }
}
async function recordings(){
 let {rows}=await api("recordings");
 for(let div of panel.querySelectorAll("[data-line]")){
  const line=div.dataset.line,r=rows[line];if(!r)continue;
  const act=(op,value)=>job("takes",{op,value,line});
  for(let v of r.versions){
   const bar=el('div',null,'line');bar.append(button('▶  '+v.number,async()=>{let a=el("audio");a.src=(await api("audio",{line,number:v.number})).src;a.controls=true;div.querySelector('audio')?.remove();div.append(a);a.play()}),
    button(r.selected===v.number?'已选用':'选用',()=>act("select",v.number),r.selected===v.number?'on':''));
   div.append(bar);if(v.warnings?.length)div.append(el("div",v.warnings.join(" · "),"warn"))
  }
  if(r.selected){let row=el('div',null,'line');row.append(button(r.locked?'解锁':'锁定',()=>act(r.locked?'unlock':'lock')),button('恢复',()=>act("restore")),button('剪尾',()=>{let v=prompt("另存新版，剪去末尾多少秒？","0.12");if(v&&+v>0)act('trim-tail',+v)}));div.append(row)}
 }
}
let drag;
$("frame").onpointerdown=e=>{
 if(tab!=='图层'||!current().layers?.[layer])return;
 const r=e.target.getBoundingClientRect(),ratio=raw.aspect==='9:16'?9/16:16/9;
 const w=Math.min(r.width,r.height*ratio),h=w/ratio;drag={w,h,x:r.left+(r.width-w)/2,y:r.top+(r.height-h)/2};snapshot();e.target.setPointerCapture(e.pointerId)
};
$("frame").onpointermove=e=>{if(!drag)return;let a=current().layers[layer];a.x=round(Math.max(0,Math.min(1,(e.clientX-drag.x)/drag.w)));a.y=round(Math.max(0,Math.min(1,(e.clientY-drag.y)/drag.h)));version++;inspect()};
$("frame").onlostpointercapture=()=>{if(drag){drag=null;persist();fields();inspect()}};
const jobs={pilot:'静音试演',preview:'粗剪预览',review:'配音与审片',covers:'横竖封面',deliver:'完整交付',render:'仅导出视频',blindtest:'制作盲测页',package:'打包已渲染工程'};
async function job(action,rest={}){
 if(busy||saving)return;
 if(dirty()||draftSource){fail('请先保存分镜，再开始制作。若改词后旧录音失效，请撤销改词、解锁并恢复原配，再重新修改。');$("sheet").close();return}
 if(!$("sheet").open)$("sheet").showModal();
 busy=true;persist();
 try{
  $('results')?.remove();
  let r=await api("run",{job:{action,...rest},rev});
  while(true){
   $("jobstate").textContent=({busy:'制作中',ok:'制作完成',error:'未能完成'})[r.state];
   $("status").textContent=r.text||'';
   if(r.state!=="busy"){
    if(r.links?.length){
      let results=el('div');results.id='results';
      let f=r.links[0];
      if(/\.(mp4|wav)$/.test(f.name)){
        let player=el(f.name.endsWith('.mp4')?'video':'audio');player.controls=true;player.preload='none';player.style.width='100%';player.style.maxHeight='34vh';player.src=f.url;results.append(player)
      }
      for(let file of r.links){
        let a=el('a','↓ '+file.name,'link');a.href=file.url;a.download=file.name;a.style.color='#cfb7ff';a.style.display='inline-block';results.append(a)
      }
      $('sheet').append(results)
    }
    break
   }
   await new Promise(done=>setTimeout(done,750));r=await api('status')
  }
 }catch(e){$("status").textContent=e.message}
 finally{busy=false;persist();fields();inspect()}
}
$("jobs").append(...Object.entries(jobs).map(([k,t])=>button(t,()=>job(k),k==='deliver'?'main':'')));
$("output").onclick=()=>$("sheet").showModal();$("trial").onclick=()=>job("pilot");$("close").onclick=()=>$("sheet").close();$("sheet").onclose=()=>$("sheet").querySelectorAll("audio,video").forEach(v=>v.pause());
document.onkeydown=e=>{
 if($('codex').open){
  if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();$('submit').click()}
  if((e.ctrlKey||e.metaKey)&&e.key==='s')e.preventDefault();
  return
 }
 const edit=/INPUT|TEXTAREA|SELECT/.test(e.target.tagName);
 if((e.ctrlKey||e.metaKey)&&e.key==='s'){e.preventDefault();save().catch(fail)}
 if(!edit&&(e.ctrlKey||e.metaKey)&&['z','y'].includes(e.key)){e.preventDefault();$(e.key==='y'?'redo':'undo').click()}
 if(!edit&&e.code==='Space'&&!$("sheet").open){e.preventDefault();play()}
};
const native=window.chrome?.webview;
if(native){
 const send=(action,data={})=>native.postMessage(JSON.stringify({action,...data}));
 const h=document.querySelector('header');
 const home=button("‹ 首页",()=>send("home")),folder=button("工程目录",()=>send("folder"));
 home.title="返回工程首页"; folder.title="查看工程文件和导出的成片";
 h.querySelector("strong").replaceWith(home);h.querySelector("svg").remove();
 $("name").after(folder);
 $("jobs").querySelector(".main").textContent="完整交付 · 视频和工程";
 const modal=$("codex"),request=$("request"),submit=$("submit");
 let phase='idle',submitting=false,sentRev=null;
 const active=()=>submitting||phase==='starting'||phase==='running';
 const submitted=()=>phase==='done'&&rev===sentRev&&!dirty()&&!draftSource&&!request.value.trim();
 const ask=button('让 Codex 修改',()=>{
  stop();
  const warning=defaults.claims?.length?'原结论已失效，需重算并核对文案。':'';
  const note=custom?(movie&&!failedMovie?'预览为原片。':'')+'自绘镜头交给 Codex 重绘。':'';
  $('codexNote').textContent=note+warning+'将使用本机 Codex 账号发送工程修改要求。';
  submit.disabled=active()||submitted();
  modal.showModal();if(!active())request.focus()
 },'main');
 ask.id='ask';ask.disabled=true;$('output').classList.remove('main');h.append(ask);
 function state(status,message,canJump){
  phase=status;
  const output=$("codexMessage");
  output.textContent=message||'';output.classList.toggle('error',phase==='error');
  if(typeof canJump==='boolean')$('jump').hidden=!canJump;
  submit.disabled=active()||submitted();request.disabled=active();
  submit.textContent=active()?'处理中…':'保存并交给 Codex';
  ask.textContent=active()?'Codex 修改中…':phase==='done'?'查看 Codex 结果':'让 Codex 修改'
 }
 native.addEventListener('message',event=>{
  let value=event.data;
  if(typeof value==='string'){try{value=JSON.parse(value)}catch{return}}
  if(!['idle','starting','running','done','error'].includes(value?.codexState)||submitting)return;
  if(value.codexState==='done')request.value='';
  state(value.codexState,value.codexMessage,value.canJump)
 });
 request.oninput=()=>submit.disabled=active()||submitted();
 submit.onclick=async()=>{
  if(active()||submitted())return;
  const text=request.value.trim();
  if(text.length>5000)return state('error','修改要求最多 5000 字。');
  submitting=true;state('starting','正在核对并保存分镜…');
  try{
   // Revalidate even a clean draft. Another editor may have changed it on disk.
   await save(true);
   submitting=false;state('starting','正在连接 Codex…');
   sentRev=rev;send('codex',{request:text,rev})
  }catch(e){submitting=false;state('error',e.message||String(e))}
 };
 $('jump').onclick=()=>send('jump');
 $('dismiss').onclick=()=>modal.close();
 window.desktopState=()=>{
   document.activeElement?.blur();
   return busy||saving||submitting?"busy":raw&&(dirty()||draftSource)?"dirty":"clean";
 };
 window.addEventListener("keydown",e=>{
   if(e.ctrlKey&&e.key.toLowerCase()==="o"){e.preventDefault();send("open")}
   if(e.key==="F1"){e.preventDefault();send("help")}
 });
}
window.addEventListener("beforeunload",e=>{if(!native&&raw&&(dirty()||draftSource)){e.preventDefault();e.returnValue=''}});
api('open').then(data=>{
 ({raw,rev,catalog,custom,movie,reference}=data);original=JSON.stringify(raw);
 showCut=custom||!!movie;
 if(showCut){
  const nav=document.querySelector('nav');
  if(custom){
   $('output').hidden=$('trial').hidden=true;
   const note=el('span',movie?'原片 · 修改后由 Codex 重绘':'自绘草稿 · 由 Codex 重绘');
   note.id='sourceNote';nav.append(note)
  }else{
   const toggle=button('原片',()=>{
    showCut=!showCut;toggle.textContent=showCut?'原片':'分镜';toggle.classList.toggle('on',showCut);
    timing=null;$('pos').value=showCut?0:800;refresh()
   },'on');
   toggle.title='切换原片和分镜预览';nav.querySelector('.space').after(toggle)
  }
  $('pos').value=0;
  if(movie){film.src=movie;prepareThumbnails()}
 }
 refresh();
 if(native){$('ask').disabled=false;native.postMessage(JSON.stringify({action:'codexStatus'}))}
});
