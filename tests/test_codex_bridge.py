"""Offline editor handoff tests. Never launch Codex or read the user's sessions."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import casebook
import codex_bridge as bridge


def thread(workspace,status="idle"):
    return dict(id=str(uuid4()),cwd=str(workspace),status=dict(type=status),source="vscode")


class FakeServer(bridge.RPC):
    """Keep the real workspace, thread and turn validation, replace the transport."""
    def __init__(self):
        self.rows=[]
        self.tid=""
        self.turn=str(uuid4())
        self.pending=[]
        self.cursor=None
        self.resumed=None
        self.started="inProgress"
        self.finished="completed"
        self.send=Mock()
        self.call=Mock(side_effect=self.route)
        self.receive=Mock(side_effect=AssertionError("unexpected wait for an external event"))

    def route(self,method,params):
        if method=="initialize":return {}
        if method=="thread/read":
            return dict(thread=next((r for r in self.rows if r["id"]==params["threadId"]),{}))
        if method=="thread/list":
            # Deliberately return other workspaces too. The client must filter them.
            return dict(data=self.rows,nextCursor=self.cursor)
        if method=="thread/resume":
            return dict(thread=self.resumed or next(r for r in self.rows if r["id"]==params["threadId"]))
        if method=="thread/start":return dict(thread=thread(params["cwd"]))
        if method=="turn/start":
            self.pending.append(dict(method="turn/completed",params=dict(
                threadId=self.tid,turn=dict(id=self.turn,status=self.finished))))
            return dict(turn=dict(id=self.turn,status=self.started))
        raise AssertionError(method)

    def calls(self,method):
        return [params for (name,params),kw in self.call.call_args_list if name==method]


class EditorHandoff(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        self.workspace=base/"工作区 A"
        self.other=base/"工作区 B"
        self.project=base/"导演台副本"
        self.library=base/"工程库"
        self.state=base/"状态"
        for folder in (self.workspace,self.other,self.project):folder.mkdir()
        self.raw=dict(title="新版",follow="关注我，看新片",data=dict(extra=21),
            scenes=[dict(view="custom",chapter="开头",lines=[dict(text="改好的第一句",audio="声音/甲.wav")])])
        casebook.save(self.project/"episode.json",self.raw)
        self.msg=dict(request="保留两位女声",rev=casebook.digest(self.raw))
        self.rpc=FakeServer()
        self.a=thread(self.workspace)
        self.b=thread(self.workspace)
        self.foreign=thread(self.other)
        self.rpc.rows=[self.a]
        self.select=Mock(side_effect=AssertionError("unexpected selection"))
        self.events=[]
        self.bind()

    def bind(self,tid=""):
        bridge.store_record(self.state/"links",self.project,dict(workspace=str(self.workspace),thread=tid))

    def dispatch(self,new=False):
        bridge.dispatch(self.state,self.library,None if new else self.project,self.msg,self.rpc,
                        select=self.select,send=lambda **row:self.events.append(row))

    def rejected(self):
        with self.assertRaises(ValueError):self.dispatch()
        self.assertFalse(self.rpc.calls("turn/start"))
        self.assertEqual(self.events,[])

    def test_select_only_within_workspace_and_remember_binding(self):
        self.rpc.rows=[self.foreign,self.a,self.b,dict(thread(self.workspace),id="bad")]
        self.bind(self.foreign["id"])
        self.select=Mock(return_value=self.b["id"])
        self.dispatch()
        self.select.assert_called_once_with([self.a,self.b],False)
        self.assertEqual(self.rpc.calls("thread/resume")[0]["threadId"],self.b["id"])
        self.assertEqual(bridge.record(self.state/"links",self.project)["thread"],self.b["id"])
        self.assertEqual([e["event"] for e in self.events],["accepted","done"])
        self.assertTrue(all(e["thread"]==self.b["id"] for e in self.events))
        self.assertIn(self.msg["request"],self.rpc.calls("turn/start")[0]["input"][0]["text"])

    def test_locate_without_send_never_starts_turn_or_creates_copy(self):
        self.rpc.rows=[self.foreign,self.a,self.b]
        bridge.locate(self.state,self.project,self.rpc,select=lambda rows,more:self.b['id'],
                      send=lambda **e:self.events.append(e))
        self.assertEqual(bridge.record(self.state/"links",self.project)['thread'],self.b['id'])
        self.assertEqual([e['event'] for e in self.events],['located'])
        self.assertFalse(self.rpc.calls("thread/resume"))
        self.assertFalse(self.rpc.calls("turn/start"))
        self.assertEqual(list(self.workspace.rglob('director-*')),[])

    def test_locate_no_thread_cannot_create_one(self):
        self.rpc.rows=[]
        with self.assertRaises(ValueError):
            bridge.locate(self.state,self.project,self.rpc,self.select)
        self.assertFalse(self.rpc.calls("thread/start"))
        self.assertFalse(self.rpc.calls("turn/start"))
        self.select.assert_not_called()

    def test_compare_export_and_new_take_and_abort_on_replacement(self):
        import zipfile,hashlib,json
        package=self.workspace/'original.lightpath'
        story={'title':'title','scenes':[{'chapter':'open','lines':['first']}]}
        with zipfile.ZipFile(package,'w') as z:
            z.writestr('film/episode.json',json.dumps(story))
        info=dict(project=str(package),project_sha256=hashlib.sha256(package.read_bytes()).hexdigest())
        story['scenes'][0]['lines'][0]='second'
        bridge.compare_cut(self.project,info,story)
        changes=bridge.projects._json_file(self.project/'.director-changes.json')
        self.assertEqual(changes['changes']['scenes[1].lines[1]'],['first','second'])
        package.write_bytes(b'bad export')
        with self.assertRaises(ValueError):bridge.compare_cut(self.project,info,story)

    def test_bound_thread_and_blank_request_pass_only_saved_editable_inputs(self):
        self.rpc.rows=[self.b,self.a]
        self.bind(self.a["id"])
        self.msg["request"]=""
        for name in ("声音/甲.wav","art.py","tools/custom.py","scripts/private.json",
                     "render/episode.mp4",".history/old.json",".env","test.cmd"):
            item=self.project/name
            item.parent.mkdir(exist_ok=True)
            item.write_bytes(b"sample")
        self.dispatch()
        self.select.assert_not_called()
        self.assertFalse(self.rpc.calls("thread/list"))
        call,=self.rpc.calls("turn/start")
        self.assertEqual(call["threadId"],self.a["id"])
        saved,=self.workspace.rglob("episode.json")
        self.assertIn(str(saved.parent),call["input"][0]["text"])
        self.assertEqual(bridge.projects._json_file(saved),self.raw)
        self.assertEqual((saved.parent/"声音/甲.wav").read_bytes(),b"sample")
        self.assertEqual({p.relative_to(saved.parent).as_posix() for p in saved.parent.rglob("*") if p.is_file()},
                         {"episode.json","声音/甲.wav"})
        self.assertEqual(bridge.record(self.state/"jobs",saved.parent)["thread"],self.a["id"])
        self.assertEqual((self.project/"art.py").read_bytes(),b"sample")

    def test_cancel_paged_choice_does_not_resume_or_send(self):
        self.rpc.cursor="another page"
        self.select=bridge.ask
        with patch.object(bridge,"get_input",return_value={"choice":-1}),patch.object(bridge,"emit") as emit:
            self.rejected()
            self.assertTrue(emit.call_args.kwargs["more"])
        self.assertFalse(self.rpc.calls("thread/resume") or self.rpc.calls("thread/start"))

    def test_foreign_choice_and_active_candidate_rejected(self):
        self.rpc.rows=[self.a,self.b,self.foreign]
        self.select=Mock(return_value=self.foreign["id"])
        self.rejected()
        self.rpc.rows=[thread(self.workspace,"active")]
        self.rejected()
        self.assertFalse(self.rpc.calls("thread/resume"))

    def test_wrong_thread_workspace_or_busy_after_resume(self):
        for changed in (self.b,dict(self.a,cwd=str(self.other)),dict(self.a,status=dict(type="active"))):
            with self.subTest(changed=changed):
                self.rpc.resumed=changed
                self.rejected()

    def test_stale_saved_revision_never_starts_turn(self):
        casebook.save(self.project/"episode.json",dict(self.raw,title="另一窗口已更新"))
        self.rejected()
        self.assertFalse(self.rpc.calls("thread/resume"))
        self.assertFalse(list(self.workspace.rglob("episode.json")))

    def test_choose_new_conversation_for_existing_project(self):
        self.rpc.rows=[]
        self.select=Mock(return_value=bridge.NEW)
        self.dispatch()
        self.select.assert_called_once_with([],False)
        self.assertEqual(Path(self.rpc.calls("thread/start")[0]["cwd"]),self.workspace)
        self.assertFalse(self.rpc.calls("thread/resume"))
        self.assertEqual(self.rpc.calls("turn/start")[0]["threadId"],self.rpc.tid)

    def test_new_video_starts_one_turn_in_its_own_workspace(self):
        self.msg={"request":"咖啡为什么降价？"}
        self.dispatch(new=True)
        opts,=self.rpc.calls("thread/start")
        self.assertTrue(Path(opts["cwd"]).is_relative_to(self.library))
        self.assertEqual(opts["sandbox"],"workspace-write")
        self.assertFalse(self.rpc.calls("thread/list") or self.rpc.calls("thread/resume"))
        turn,=self.rpc.calls("turn/start")
        self.assertEqual(turn["threadId"],self.rpc.tid)
        self.assertIn(self.msg["request"],turn["input"][0]["text"])

    def test_failed_start_does_not_bind_or_report_accepted(self):
        self.rpc.started="failed"
        with self.assertRaises(ValueError):self.dispatch()
        self.assertFalse(self.events)
        self.assertFalse(bridge.record(self.state/"links",self.project).get("thread"))

    def test_interrupted_after_acceptance_does_not_report_done(self):
        self.rpc.finished="interrupted"
        with self.assertRaises(ValueError):self.dispatch()
        self.assertEqual([e["event"] for e in self.events],["accepted"])

    def test_wait_ignores_other_threads_and_turns(self):
        self.rpc.tid=self.a["id"]
        for tid,turn,text in ((self.a["id"],self.rpc.turn,"本次结果"),(self.foreign["id"],self.rpc.turn,"其他工作区"),
                              (self.a["id"],str(uuid4()),"先前结果")):
            self.rpc.pending.append(dict(method="item/completed",params=dict(
                threadId=tid,turnId=turn,item=dict(type="agentMessage",text=text))))
            if text!="本次结果":
                self.rpc.pending.append(dict(method="turn/completed",params=dict(
                    threadId=tid,turn=dict(id=turn,status="failed"))))
        self.rpc.pending.append(dict(method="turn/completed",params=dict(
            threadId=self.rpc.tid,turn=dict(id=self.rpc.turn,status="completed"))))
        self.assertEqual(self.rpc.wait(self.rpc.turn),"本次结果")


if __name__=="__main__":
    unittest.main()
