"""Project-scoped visual and voice defaults. No project search, global state or asset copying."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path, PureWindowsPath
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode=True
from prepare import PYTHON
if (__name__=="__main__" and not os.getenv("LIGHTPATH_USE_CURRENT") and PYTHON.is_file()
        and Path(sys.prefix).resolve()!=PYTHON.parent.parent.resolve()
        and Path(sys.executable).absolute()!=PYTHON.absolute()):
    raise SystemExit(subprocess.call([str(PYTHON),"-B","-X","utf8",str(Path(__file__).resolve()),*sys.argv[1:]]))

import backends
import branding
import characters
import identity
import projects
import themes
import voice

BASE=Path(__file__).resolve().parents[1]/"presets"/"series"/"lightpath.json"
VOICE={"voice_style","voice_seed","voice_steps","voice_engine","voice_options","speed"}
CHARACTER=characters.COLORS|{"model","haircut","glasses","position","parts","speaker","light"}
KINDS={"mark","host","members","launch","margin","training"}
REMINDERS={
    "logo":"上期使用外部角标，请在本期 identity.logo 指定已授权的工程内图片。",
    "actor":"上期使用外部角色图，请在本期 identity.actor 指定已授权的角色素材。",
    "music":"上期使用外部音乐，请在本期 identity.music 重新选取已授权的配乐。",
    "voice_ref":"上期使用声音参考，请在本期为对应主播或角色重新指定已授权的 voice_ref。",
    "character":"上期的角色文件不可用，请在本期重新选择角色。",
    "profile":"上期的自定义栏目档不可用，请在本期核对品牌设置。",
    "cover":"上期使用自绘封面，需在本期核对画面。",
    "art":"上期含自绘脚本，风格档只保留配置项。请核对自绘镜头和封面是否需要为本期重画。",
    "text":"有含变量、文件位置或非常规内容的风格文字未携带，请核对本期设置。",
}


def _read(path):
    return projects._json_file(path,projects.MAX_SPEC)


def _local_json(root,name):
    """Only static, relative project JSON. Do not follow links or include names in a profile."""
    if not isinstance(name,str) or not name or PureWindowsPath(name).anchor or ":" in name:
        raise ValueError("栏目或角色配置须为工程内 JSON")
    rel=Path(name.replace("\\","/"))
    if rel.suffix.lower()!=".json" or any(part.endswith((" ",".")) for part in rel.parts):
        raise ValueError("栏目或角色配置须为工程内 JSON")
    path=root
    for part in rel.parts:
        path=path/part
        if not projects._plain(path):raise FileNotFoundError("工程内配置缺失")
    return _read(path)


def _identity(raw,root,missing=None):
    value=raw.get("identity",{})
    if value is False or value is None:return {}
    config={"profile":value} if isinstance(value,str) else deepcopy(value)
    if not isinstance(config,dict):raise ValueError("identity 须为对象、预设名称或 false")
    name=config.pop("profile",None)
    if name is None:return config
    if root is None:raise ValueError("风格档不能引用其他配置文件")
    try:
        base=(_read(identity.PRESETS/(name+".json")) if name in ("business","training")
              else _local_json(root,name))
    except (OSError,ValueError):
        if missing is None:raise
        missing.add("profile")
        base={}
    return {**base,**config}


def _safe_text(text):
    return (isinstance(text,str) and len(text)<=300 and not re.search(
        r"[/\\\x00-\x1f]|\{\{|\}\}|[a-zA-Z]:|(?:file|data):|"
        r"\.(?:wav|png|gif|jpe?g|mp[34]|m4a|flac|ogg|opus|gguf|safetensors|pt|py|json|txt|csv)\b",text,re.I))


def _voice(raw,missing):
    if not isinstance(raw,dict):raise ValueError("角色声线需要对象")
    item={k:deepcopy(raw[k]) for k in sorted(VOICE) if k in raw}
    if raw.get("voice_ref"):missing.add("voice_ref")
    if "voice_style" in item and not _safe_text(item["voice_style"]):
        item.pop("voice_style")
        missing.add("text")
    if "voice_options" in item:
        opts=item["voice_options"]
        if not isinstance(opts,dict):raise ValueError("voice_options 格式不正确")
        item["voice_options"]={k:opts[k] for k in ("speaker","emotion_strength") if k in opts}
        if "speaker" in opts and not _safe_text(opts["speaker"]):
            item["voice_options"].pop("speaker")
            missing.add("text")
    return item


def _capture(raw,root):
    """Whitelist presentation fields before resolving any episode data bindings."""
    missing=set()
    cfg=_identity(raw,root,missing)
    view={**raw,**{k:cfg[k] for k in identity.ROOT_KEYS if k in cfg}}
    style={k:view[k] for k in ("theme","chime","burn") if k in view}
    if "accent" in raw and "theme" not in cfg:style["accent"]=raw["accent"]
    if "series" in view:
        if _safe_text(view["series"]):style["series"]=view["series"]
        else:missing.add("text")
    style.update(_voice(view,missing))
    if "follow" in raw:
        text=raw["follow"]
        if type(text) is bool or (_safe_text(text) and not re.search(r"\d",text)):
            style["follow"]=text
        else:missing.add("text")
    if "speakers" in raw:
        if not isinstance(raw["speakers"],dict):raise ValueError("speakers 需要对象")
        speakers={}
        for name,settings in raw["speakers"].items():
            if not _safe_text(name):
                missing.add("text")
                continue
            speakers[name]=_voice(settings,missing)
        if speakers:style["speakers"]=speakers
    if "brand" in raw:
        brand=raw["brand"]
        if isinstance(brand,dict):
            copy={}
            if "sound" in brand:copy["sound"]=brand["sound"]
            for k in ("name","closing"):
                if k not in brand:continue
                if _safe_text(brand[k]) and not (k=="closing" and re.search(r"\d",brand[k])):
                    copy[k]=brand[k]
                else:missing.add("text")
            brand=copy
        style["brand"]=brand
    ident={}
    if "logo" in cfg:
        if cfg["logo"] is False or cfg["logo"]=="spark":ident["logo"]=cfg["logo"]
        else:missing.add("logo")
    if "actor" in cfg:
        actor=cfg["actor"]
        if actor is False or actor=="spark":ident["actor"]=actor
        elif isinstance(actor,dict) and actor.get("idle")=="spark":
            ident["actor"]={"idle":"spark"}
            if _safe_text(actor.get("speaker")):ident["actor"]["speaker"]=actor["speaker"]
        else:missing.add("actor")
    if "music" in cfg:
        music=cfg["music"]
        if music is False:ident["music"]=False
        elif isinstance(music,str) and music in identity.STYLES:ident["music"]=music
        elif isinstance(music,dict) and "file" not in music and music.get("style") in identity.STYLES:
            ident["music"]={k:music[k] for k in ("style","gain","duck") if k in music}
        else:missing.add("music")
    if "sfx_gain" in cfg:ident["sfx_gain"]=cfg["sfx_gain"]
    if ident:style["identity"]=ident
    if "character" in raw:
        actor=raw["character"]
        if isinstance(actor,str):
            if root is None:raise ValueError("风格档不能引用角色文件")
            try:actor=_local_json(root,actor)
            except (ValueError,OSError):
                missing.add("character")
                actor=None
        if actor is False:style["character"]=False
        elif isinstance(actor,dict):
            rig={k:deepcopy(actor[k]) for k in sorted(CHARACTER) if k in actor}
            if "speaker" in rig and not _safe_text(rig["speaker"]):
                rig.pop("speaker")
                missing.add("text")
            style["character"]=rig
    cover={}
    for orient in ("","portrait","landscape"):
        options=raw.get("cover",{})
        if not isinstance(options,dict):raise ValueError("cover 需要对象")
        if orient:options=options.get(orient,{})
        if not isinstance(options,dict):raise ValueError("横竖封面配置需要对象")
        if "kind" not in options:continue
        if options["kind"] not in KINDS:missing.add("cover")
        elif orient:cover[orient]={"kind":options["kind"]}
        else:cover["kind"]=options["kind"]
    if cover:style["cover"]=cover
    return {"version":1,"style":style,"external":sorted(missing)}


def _validate(profile):
    if (not isinstance(profile,dict) or set(profile)-{"version","style","external"}
            or type(profile.get("version"))!=int or profile.get("version")!=1
            or not isinstance(profile.get("style"),dict)):
        raise ValueError("series.json 需要 version 1 和 style 对象")
    hints=profile.get("external",[])
    if not isinstance(hints,list) or any(not isinstance(k,str) or k not in REMINDERS for k in hints):
        raise ValueError("风格档的外部素材清单无效")
    style=profile["style"]
    try:
        if _capture(style,None)["style"]!=style:raise ValueError("风格档包含非风格字段、路径或台词")
        if "theme" in style:themes.get_theme(style["theme"])
        if "accent" in style and not re.fullmatch("#[0-9a-fA-F]{6}",style["accent"]):
            raise ValueError("请用 #RRGGBB 提供强调色")
        if "burn" in style and type(style["burn"])!=bool:raise ValueError("burn 需要布尔值")
        if "brand" in style:branding.options(style)
        if "follow" in style:branding.follow_text(style)
        identity.resolve({**style,"scenes":[]},Path("."))
        for item in voice.profiles(style).values():
            backends.engine(item)
            if "voice_seed" in item and type(item["voice_seed"])!=int:raise ValueError("voice_seed 需要整数")
            if "voice_steps" in item and type(item["voice_steps"])!=int:raise ValueError("voice_steps 需要整数")
            voice.voice_settings(item,Path("."))
            voice._number(item.get("speed",1.04),"speed",.75,1.4)
    except (KeyError,AttributeError,TypeError,ValueError) as err:
        raise ValueError("风格档包含无效设置、路径或非风格字段，请重新提取。") from err
    return profile


def _profile(root,fresh):
    local=root/"series.json"
    if projects._plain(local):return _validate(_read(local)),"series.json"
    if fresh:return _validate(_read(BASE)),"lightpath"
    return None,"none"


def _compatible_voice(defaults,explicit):
    # A rate change keeps the established timbre. A different voice starts clean.
    engine=defaults.get("voice_engine","voxcpm2")
    changed=explicit.get("voice_engine",engine)!=engine
    if changed or "voice_ref" in explicit or "voice_style" in explicit:
        keep={"speed"}
        if not changed and explicit.get("voice_ref") and engine=="indextts25":
            keep.update(("voice_engine","voice_options"))
        for key in VOICE-keep:defaults.pop(key,None)


def _merge(raw,root,profile):
    result=deepcopy(raw)
    if profile is None:return result
    defaults=deepcopy(profile["style"])
    original=_identity(raw,root)
    explicit={**raw,**original}
    # A theme selection comes with its palette. Never transplant a foreign accent.
    if "theme" in explicit and explicit["theme"]!=defaults.get("theme"):
        defaults.pop("accent",None)
    _compatible_voice(defaults,explicit)
    for key in ("speakers","brand","character","cover"):
        value=defaults.pop(key,None)
        if value is None:continue
        if key=="character" and original.get("actor"):continue
        if key=="brand" and "series" in explicit and explicit["series"]!=defaults.get("series"):continue
        if key not in raw:result[key]=value
        elif isinstance(value,dict) and isinstance(raw[key],dict):
            if key=="character" and "model" in raw[key] and raw[key]["model"]!=value.get("model","host"):continue
            if key=="brand" and "name" in raw[key] and raw[key]["name"]!=value.get("name"):
                value.pop("closing",None)
            if key=="cover" and "kind" in raw[key]:continue
            if key in ("speakers","cover"):
                for name,settings in raw[key].items():
                    if isinstance(settings,dict) and isinstance(value.get(name),dict):
                        if key=="speakers":_compatible_voice(value[name],settings)
                        result[key][name]={**value[name],**result[key][name]}
            result[key]={**value,**result[key]}
    additions={k:v for k,v in defaults.pop("identity",{}).items() if k not in original}
    if raw.get("character") is not None and raw["character"] is not False:additions.pop("actor",None)
    if additions and raw.get("identity",{}) not in (False,None):
        cfg=raw.get("identity",{})
        if isinstance(cfg,str):cfg={"profile":cfg}
        result["identity"]={**additions,**cfg}
    for key,value in defaults.items():
        if key not in explicit:result[key]=value
    return result


def apply(raw,directory,*,fresh=False):
    """Return an independent episode. Only explicit fresh cuts get the baseline."""
    root=Path(directory).resolve()
    profile,_=_profile(root,fresh)
    return _merge(raw,root,profile)


def report(raw,directory,*,fresh=False):
    root=Path(directory).resolve()
    profile,source=_profile(root,fresh)
    result=dict(active=bool(profile),source=source,drift=[],reminders=[])
    if profile is None:return result
    actual=_capture(_merge(raw,root,profile),root)["style"]
    def walk(expected,current,prefix=""):
        for name,value in expected.items():
            path=prefix+name
            if name in current and isinstance(value,dict) and isinstance(current[name],dict):
                walk(value,current[name],path+".")
            elif name not in current or current[name]!=value:result["drift"].append(path)
    walk(profile["style"],actual)
    if ("theme" in profile["style"] and "accent" not in profile["style"] and
            isinstance(actual.get("accent"),str) and
            actual["accent"].upper()!=themes.get_theme(profile["style"]["theme"]).accent):
        result["drift"].append("accent")
    result["reminders"]=[REMINDERS[k] for k in profile.get("external",[])]
    return result


def extract(source):
    """Read only a named saved project or import its data-only ZIP into temporary storage."""
    with tempfile.TemporaryDirectory(prefix="lightpath-series-") as work:
        root=projects.open_source(Path(source),Path(work))
        raw=_read(root/"episode.json")
        previous,_=_profile(root,False)
        if previous:raw=_merge(raw,root,previous)
        profile=_capture(raw,root)
        hints=set(profile["external"])
        if previous:hints.update(previous.get("external",[]))
        if projects.import_notice(root):hints.add("art")
        profile["external"]=sorted(hints)
        return _validate(profile)


def main(argv=None):
    ap=argparse.ArgumentParser(description="将上期栏目的风格单独带到下一期")
    sub=ap.add_subparsers(dest="action",required=True)
    export=sub.add_parser("extract",help="从上期工程提取风格档")
    export.add_argument("project",type=Path)
    export.add_argument("--out",type=Path,required=True)
    check=sub.add_parser("check",help="检查本期主动调整和外部素材提醒")
    check.add_argument("project",type=Path)
    check.add_argument("--fresh",action="store_true",help="无风格档时与光迹科普新片基线比较")
    a=ap.parse_args(argv)
    if a.action=="check":
        root=a.project.resolve()
        result=report(_read(root/"episode.json"),root,fresh=a.fresh)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return
    profile=extract(a.project)
    if a.out.suffix.lower()!=".json" or a.out.name.lower()=="episode.json":
        raise ValueError("请为风格档选择独立的 JSON 文件名")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    if a.out.exists():raise FileExistsError("风格档已存在，请另选新文件名。")
    with a.out.open("x",encoding="utf8") as file:
        json.dump(profile,file,ensure_ascii=False,indent=2)
        file.write("\n")
    print("已保存",a.out.name)
    for key in profile["external"]:print(REMINDERS[key])


if __name__=="__main__":
    try:main()
    except (OSError,ValueError,KeyError) as exc:raise SystemExit("风格档 · "+str(exc)) from exc
