"""Build a disconnected five-viewer study. No server, analytics or automatic grading."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import casebook


def add_arguments(ap):
    ap.add_argument("--bank", type=Path, help="盲测题目和人工评分参考 JSON")


def bank_for(spec):
    values = spec.get("data", {})
    kind = spec.get("cover", {}).get("kind")
    if kind == "members":
        a = values
        return dict(
            transfer="另一家店把两批新会员都观察满 21 天。甲批 80 人中有 20 人再次购买，乙批 120 人中有 24 人再次购买。乙批的复购人数和复购率分别怎么变？请说说理由。",
            opening=f"提到新会员的变化（{a['before']} 到 {a['now']}）和再次购买人数的变化（{a['return_before']} 到 {a['return_now']}）。能准确描述两者的关系即可。",
            mechanism=f"能用回来的人数除以对应批次人数，说明为什么不能只看人数。可用试算 {a['trial']} 人或达到上批复购率需要的 {a['target']} 人来举例。",
            application="复购人数从 20 增至 24，而复购率从 25% 降至 20%。说清人数上升、占比下降，以及乙批基数增长更快即可。")
    if kind == "launch":
        a = values
        return dict(
            transfer="另一家店每单一份。上周只卖一种饭，共 500 单。这周旧款卖了 400 份，新品卖了 120 份。全店比上周多了几单？能断定新品贡献了多少额外订单吗？为什么？",
            opening=f"指出新品售出 {a['fresh']} 份，但全店订单并没有随之增加。",
            mechanism=f"能说明总量与构成的差别。每单一份，{a['classic']} 份旧款加 {a['fresh']} 份新品仍为 {a['orders']} 单，不能据此断定顾客逐个换购。",
            application="本周共 520 单，环比多 20 单。无法仅凭前后对比确定新品净贡献，缺少不上新时的参照。")
    raise ValueError("此案例请用 --bank 指定迁移问题和评分参考，见 docs/blindtest.md")


def _json(obj):
    # User-supplied text must stay inside its script literal.
    return json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _clip(source, dest, start, count):
    if not source.is_file():
        raise FileNotFoundError(f"缺少 {source}，请先运行 pilot")
    subprocess.run([
        "ffmpeg","-v","error","-y","-ss",str(start),"-i",str(source),
        "-map","0:v:0","-an","-map_metadata","-1","-map_chapters","-1",
        "-frames:v",str(count),"-vf","fps=30","-c:v","libx264",
        "-preset","veryfast","-crf","17","-pix_fmt","yuv420p",
        "-movflags","+faststart",str(dest)], check=True)
    probe = json.loads(subprocess.check_output([
        "ffprobe","-v","error","-show_streams","-of","json",str(dest)]))["streams"]
    if (len(probe) != 1 or probe[0]["codec_type"] != "video" or
            int(probe[0]["nb_frames"]) != count or
            abs(float(probe[0]["duration"])-count/30)>.01):
        raise ValueError(f"试演长度不足，请重新生成 {source.name}")
    return base64.b64encode(dest.read_bytes()).decode("ascii")


def run(a, directory):
    directory = Path(directory)
    if a.hook not in (1, 2):
        raise ValueError("盲测请指定 --hook 1 或 2")
    raw = json.loads((directory/"episode.json").read_text(encoding="utf-8-sig"))
    if getattr(a,"updates",None):
        raise ValueError("请先用 revise --save 保存数据并重新生成试演，再制作盲测包")
    spec = casebook.resolve(raw)
    engine = getattr(a,"engine",None) or spec.get("voice_engine","voxcpm2")
    if engine != "voxcpm2":
        import backends
        directory = directory / backends.engine({"voice_engine":engine})
    if (getattr(a,"aspect",None) or spec.get("aspect")) == "9:16":
        directory = directory / "portrait"
    src = directory / "pilot"
    manifest = src / "pilot.json"
    if manifest.is_file():
        pilot = json.loads(manifest.read_text(encoding="utf-8-sig"))
        if pilot.get("source_digest") and pilot["source_digest"] != casebook.digest(raw):
            raise ValueError("分镜已变化，请重新运行 pilot")
        if "clips" in pilot and not any(c["file"] == f"opening-{a.hook}.mp4" for c in pilot["clips"]):
            raise ValueError("请先试演所选的开场方案")
        if (("data_digest" in pilot and pilot["data_digest"] != casebook.digest(spec.get("data",{})))
                or ("title" in pilot and pilot["title"] != spec["title"])):
            raise ValueError("数据或标题已变化，请重新运行 pilot")
    if a.bank:
        bank = json.loads(a.bank.read_text(encoding="utf-8-sig"))
    else:
        bank = bank_for(spec)
    keys = {"opening","mechanism","application","transfer"}
    if (not isinstance(bank, dict) or set(bank) != keys or
            any(not isinstance(s,str) or not s.strip() for s in bank.values())):
        raise ValueError("题库应提供 opening、mechanism、application、transfer 四项非空文字")
    out = directory / "blindtest" / f"hook-{a.hook}"
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        intro = _clip(src/f"opening-{a.hook}.mp4", Path(tmp)/"intro.mp4", 0, 90)
        core = _clip(src/"pilot.mp4", Path(tmp)/"core.mp4", 3, 360)
    batch = hashlib.sha256((str(a.hook)+intro+core+_json(bank)).encode()).hexdigest()[:16]
    study = HEAD + SURVEY + "<script>\nconst batch="+_json(batch)+", clips="+_json([intro,core])+", transfer="+_json(bank["transfer"])+";\n"+COMMON+FORM+END
    review = HEAD + DASH + "<script>\nconst batch="+_json(batch)+", guide="+_json(bank)+";\n"+COMMON+REVIEW+END
    (out/"答题.html").write_text(study,encoding="utf8")
    (out/"汇总.html").write_text(review,encoding="utf8")
    print(out)


HEAD = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; base-uri 'none'">
<title>看一段短片</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#f6f4ff;background:#0b0c19;font:17px/1.58 system-ui,"Microsoft YaHei",sans-serif}
main{width:min(800px,90vw);margin:7vh auto 12vh}h1{font-size:clamp(26px,5.5vw,38px);line-height:1.3;letter-spacing:-.025em;margin:12px 0 24px}
h2{font-size:22px;margin:30px 0 12px}p{margin:12px 0}small,.soft{color:#c3c2dc}small{letter-spacing:.06em}
button,.button,select,textarea{font:inherit;border:none;border-radius:12px;padding:13px 20px}
button,.button{display:inline-block;background:#76f1cf;color:#101423;cursor:pointer;font-weight:700;text-align:center}
select,textarea{background:#181b30;color:#fff;border:1px solid #62627e}textarea{width:100%;min-height:146px;margin:12px 0;resize:vertical}
select{padding:12px;max-width:100%}label{cursor:pointer}button:hover,.button:hover{background:#a9ffe3}
:focus-visible{outline:3px solid #ffce67;outline-offset:3px}input{accent-color:#9ee7d5}input[type=radio]{width:20px;height:20px;margin:0 8px;vertical-align:middle}
[hidden]{display:none!important}video{display:block;margin:auto;max-width:100%;max-height:85vh}
fieldset{margin:0 0 25px;padding:0;border:none}legend{margin:0 0 14px;padding:0}
#reason{min-height:80px;margin:6px 0 0}
.options{display:flex;gap:15px;flex-wrap:wrap;align-items:center;margin:16px 0 25px}.options label{padding:9px 12px 9px 2px;border:1px solid #51546e;border-radius:12px}
b,.accent{color:#76f1cf}article{border-top:1px solid #41425f;padding:12px 0 18px;overflow-wrap:anywhere}
article p{white-space:pre-wrap}#warn{color:#ffc075}#result{font-size:22px;font-weight:bold}
.score{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:15px}.score b{display:block;font-size:27px}
summary{cursor:pointer;color:#c4adff}#upload{width:1px;position:absolute;opacity:0}label:focus-within{outline:2px solid #ffce67}
</style><body><main>"""
END = "</script></body></html>"
COMMON = """
const $ = id => document.getElementById(id);
const why={yes:'你最想知道什么？',no:'是什么让你想划走？',unsure:'你在犹豫什么？'};
function download(data,name){
  const link=document.createElement('a');
  link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
  link.download=name+'.json';document.body.appendChild(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(link.href),3000);
}
"""
SURVEY = """
<section id="welcome">
<small>匿名试映</small>
<h1>你看到了什么？</h1>
<p>两段无声短片，各播放一次。看完按直觉回答，没看懂也可以直说。</p>
<p class="soft">无需姓名。请勿填写个人信息。答案只保存在你下载的文件里，刷新会清空进度。</p>
<div class="options">
<select id="seat" aria-label="场次编号" required>
<option value="">选择分到的编号</option><option>01</option><option>02</option><option>03</option><option>04</option><option>05</option>
</select>
<button id="start">播放 3 秒开场</button></div>
</section>
<video muted playsinline disablepictureinpicture disableremoteplayback preload="auto" id="film" hidden></video>
<section id="answer" hidden>
<small id="stage"></small>
<h1 id="prompt"></h1>
<textarea id="reply" maxlength="1000" placeholder="写下你的判断" aria-labelledby="prompt" required></textarea>
<fieldset id="intent">
<legend>刚看完开场，你愿意继续看吗？</legend>
<div class="options"><label><input type="radio" name="will" value="yes" required>愿意</label><label><input type="radio" name="will" value="no">不愿意</label><label><input type="radio" name="will" value="unsure">不确定</label></div>
<div id="followup" hidden>
<label for="reason"><span id="why"></span><small>（选填）</small></label>
<textarea id="reason" rows="2" maxlength="280"></textarea>
</div>
</fieldset>
<button id="next"></button>
</section>
<section id="finish" hidden><h1>谢谢，你已答完。</h1>
<p>请下载答卷，交给组织者。页面不会自动提交。</p>
<button id="save">下载答卷</button></section>
<p id="warn" role="alert"></p>
<button id="retry" hidden>重新尝试播放</button>
</main>
"""
FORM = """
const prompts=['刚才发生了什么？用自己的话讲给朋友听。','你会怎么解释刚才的结果？请说说原因。',transfer];
const labels=['确认并播放下一段','确认并看最后一题','完成答题'];
const response={batch,slot:'',answers:[],intent:''};
const vid=$('film');
const drafts=new Map();
let lastChoice='';
$('intent').onchange=e=>{
  if(e.target.name!=='will')return;
  if(lastChoice)drafts.set(lastChoice,$('reason').value);
  lastChoice=e.target.value;
  $('why').textContent=why[lastChoice];
  $('reason').value=drafts.get(lastChoice)||'';
  $('followup').hidden=false;
  $('warn').textContent='';
};
let step=0,playing=false;
function failed(){
  playing=false;vid.hidden=true;$('retry').hidden=false;
  $('warn').textContent='播放失败。请用支持 MP4 的浏览器打开本地文件。';
}
async function play(){
  if(playing)return;
  playing=true;$('warn').textContent='';$('retry').hidden=true;
  $('welcome').hidden=true;$('answer').hidden=true;
  vid.hidden=false;vid.muted=true;vid.src='data:video/mp4;base64,'+clips[step];
  window.scrollTo(0,0);
  try{await vid.play()}catch{failed()}
}
function question(){
  if(step>2)return;
  vid.hidden=true;$('stage').textContent=(step+1)+' / 3';
  $('answer').hidden=false;$('prompt').textContent=prompts[step];
  $('reply').value='';$('intent').hidden=step!==0;$('next').textContent=labels[step];
  window.scrollTo(0,0);
}
vid.onended=()=>{if(!playing)return;playing=false;question()};
vid.onerror=failed;
$('start').onclick=()=>{
  if(!$('seat').reportValidity())return;
  response.slot=$('seat').value;play();
};
$('retry').onclick=play;
$('next').onclick=()=>{
  if(playing||step>2||$('answer').hidden)return;
  const text=$('reply').value.trim();
  $('reply').setCustomValidity(text?'':'请先写下你的判断。');
  if(!$('reply').reportValidity())return;
  if(!step){
    const option=document.querySelector('input[name=will]:checked');
    if(!option){$('warn').textContent='请选择是否愿意继续观看。';return}
    response.intent=option.value;
    const reason=$('reason').value.trim();
    if(reason && lastChoice===response.intent)response.reason=reason;
  }
  $('warn').textContent='';response.answers.push(text);step++;
  if(step===1)play();
  else if(step===2)question();
  else{$('answer').hidden=true;$('finish').hidden=false}
};
$('save').onclick=()=>download(response,'答卷-'+batch.slice(0,5)+'-'+response.slot);
"""

DASH = """
<small id="batch"></small>
<h1>五人试映</h1>
<p class="soft">每位观众分配一个不同编号。请逐份独立判读。未满五份或尚未评完时，不作达标判断。</p>
<div class="options"><label class="button">导入答卷<input type="file" multiple id="upload" accept=".json"></label>
<button id="export" hidden>下载汇总</button></div>
<p id="warn" role="alert"></p>
<div class="score" id="score"></div>
<p id="result" aria-live="polite"></p>
<p id="interest" class="soft" aria-live="polite"></p>
<details><summary>评分参考</summary><div id="rubric"></div></details>
<div id="rows"></div></main>
"""
REVIEW = """
const labels=['看懂开场','解释原理','换数判断','愿意继续'];
const intent={yes:'愿意继续',no:'不愿继续',unsure:'还不确定'};
const replies=new Map();
function accept(item){
  if(!item || item.batch!==batch)return '批次不符';
  if(typeof item.slot!=='string'||!/^0[1-5]$/.test(item.slot)||
    !['yes','no','unsure'].includes(item.intent)||
    (item.reason!==undefined&&(typeof item.reason!=='string'||item.reason.length>280))||
    !Array.isArray(item.answers)||item.answers.length!==3||
    !item.answers.every(s=>typeof s==='string'&&s.trim()&&s.length<=1000))return '答卷内容不完整';
  if(replies.has(item.slot))return item.slot+' 号重复，已保留先导入的答卷';
  const row={slot:item.slot,answers:item.answers.map(s=>s.trim()),intent:item.intent,marks:[null,null,null]};
  if(item.reason?.trim())row.reason=item.reason.trim();
  replies.set(item.slot,row);
  return '';
}
function summarize(){
  const rows=[...replies.values()].sort((a,b)=>a.slot.localeCompare(b.slot));
  const scores=labels.map((label,j)=>{
    const answers=rows.map(r=>j===3?r.intent==='yes':r.marks[j]);
    return {label,pass:answers.filter(v=>v===true).length,graded:answers.filter(v=>v!==null).length}
  });
  const ready=scores.every(s=>s.graded===5);
  const allCorrect=rows.filter(r=>r.marks.every(x=>x===true)).length;
  const status=!ready?'待完成':scores.every(s=>s.pass>=4)?'四项均达标':'仍有项目低于 4/5';
  const understood=rows.filter(r=>r.marks[0]===true);
  const intentAmongUnderstood={yes:0,no:0,unsure:0};
  for(const r of understood)intentAmongUnderstood[r.intent]++;
  return {batch,rows,scores,allCorrect,status,intentAmongUnderstood};
}
function node(parent,tag,text){
  const el=document.createElement(tag);el.textContent=text;parent.appendChild(el);return el
}
function update(){
  const r=summarize();$('score').replaceChildren();
  for(const s of r.scores){
    const col=node($('score'),'div',s.label);
    node(col,'b',s.pass+' / 5');
    node(col,'small',s.graded+' 份已判读');
  }
  $('result').textContent=r.status+' · 三题全对 '+r.allCorrect+' 人';
  const counts=r.intentAmongUnderstood;
  $('interest').textContent=r.scores[0].pass
    ? '已看懂开场的人中，'+counts.yes+' 人愿意继续，'+counts.no+' 人不愿继续，'+counts.unsure+' 人不确定。'
    : '';
  $('export').hidden=!replies.size
}
function render(){
  $('rows').replaceChildren();
  for(const item of summarize().rows){
    const section=node($('rows'),'article','');
    node(section,'h2',item.slot+' 号 · '+intent[item.intent]);
    item.answers.forEach((s,j)=>{
      node(section,'small',labels[j]);node(section,'p',s);
      const sel=node(section,'select','');
      sel.setAttribute('aria-label',item.slot+' 号 '+labels[j]);
      for(const label of ['待判读','符合','未符合'])node(sel,'option',label);
      sel.selectedIndex=item.marks[j]===null?0:item.marks[j]?1:2;
      sel.onchange=()=>{item.marks[j]=[null,true,false][sel.selectedIndex];update()};
    })
    if(item.reason){
      node(section,'small',why[item.intent]);
      node(section,'p',item.reason);
    }
    const remove=node(section,'p','');
    const btn=node(remove,'button','移除 '+item.slot+' 号');
    btn.onclick=()=>{if(confirm('移除这份答卷和判读结果？')){replies.delete(item.slot);render()}}
  }
  update();
}
$('batch').textContent='开场版本 · '+batch;
['opening','mechanism','application'].forEach((k,j)=>{
  node($('rubric'),'h2',labels[j]);
  if(j===2)node($('rubric'),'p',guide.transfer);
  node($('rubric'),'p',guide[k]);
});
node($('rubric'),'p','继续观看意愿只计“愿意”。四项分别至少 4/5 才显示达标。三题全对人数另列。');
$('upload').onchange=async()=>{
  const files=Array.from($('upload').files);$('upload').value='';
  const warnings=[];
  for(const f of files){
    if(f.size>65536){warnings.push('文件过大');continue}
    try{
      const error=accept(JSON.parse(await f.text()));
      if(error)warnings.push(error);
    }catch{warnings.push('请选择本轮导出的 JSON 答卷')}
  }
  $('warn').textContent=warnings.join('。');render()
};
$('export').onclick=()=>download(summarize(),'汇总-'+batch.slice(0,5));
render();
"""
