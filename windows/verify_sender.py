"""Test only. The Verify.exe harness uses a fake RPC endpoint; no external calls."""
from pathlib import Path
import argparse
import codex_bridge as b

TID='11111111-1111-4111-8111-111111111111'
class Fake:
    def connect(self):pass
    def candidates(self,ws,known):
        assert ws==sandbox
        return [dict(id=TID,cwd=str(ws))],False
    def begin(self,ws,chosen):
        assert ws==sandbox and chosen==TID
        return chosen
    def submit(self,message):
        assert '保留双女声' in message and 'episode.json' in message
        job=next((sandbox/'work').glob("director-*"))
        assert str(job) in message
        assert b.projects._json_file(job/'episode.json')['scenes'][0]['chapter']=='重开验证'
        if ctx.get('project_sha256'):
            assert '.director-changes.json' in message
            changes=b.projects._json_file(job/'.director-changes.json')['changes']
            assert changes['scenes[1].chapter'][1]=='重开验证'
        return 'test-turn'
    def wait(self,turn):return '模拟接收，已核对修改稿和请求。'
try:
    args=argparse.ArgumentParser()
    for key in ['state','library','edit']:args.add_argument('--'+key,type=Path,required=True)
    op=args.parse_known_args()[0]
    assert op.edit.resolve().is_relative_to(op.library.resolve())
    sandbox=op.state/'isolated'
    sandbox.mkdir(exist_ok=True)
    ctx=b.record(op.state/'links',op.edit)
    ctx['workspace']=str(sandbox)
    b.store_record(op.state/'links',op.edit,ctx)
    request=b.get_input()
    if request.get('locate'):b.locate(op.state,op.edit,Fake())
    else:b.dispatch(op.state,op.library,op.edit,request,Fake())
except Exception as e:
    b.emit(error=repr(e))
