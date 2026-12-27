"""Synthetic selectors: no ADB or network/device access."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
import unicodedata

ROOT=Path(__file__).resolve().parents[1]
def center(bounds): return (1,1) if bounds=='[0,0][2,2]' else None
def extract(relative, cls_name, methods, env):
    tree=ast.parse((ROOT/relative).read_text(encoding='utf-8'))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==cls_name)
    selected=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in methods]
    fake=ast.ClassDef(name='Extracted',bases=[],keywords=[],body=selected,decorator_list=[])
    node=ast.fix_missing_locations(ast.Module(body=[fake],type_ignores=[]))
    exec(compile(node,str(relative),'exec'),env)
    return env['Extracted']
def node(rid='', text='', **fields):
    return {'resource-id':rid,'text':text,'clickable':'true','enabled':'true','bounds':'[0,0][2,2]',**fields}
BASE='com.kwai.video.basis_extension:id/'
FWD='com.kwai.video.basis:id/forward_button'
class Selectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.select=extract(Path('tools/kwai_memu_queue_safe.py'),'QueuePublisher',
            {'browse_history_tip_close','post_share_node'}, {'ku':SimpleNamespace(center=center)})
    def test_privacy_only_exact_unique(self):
        title=node(BASE+'browse_access_tip_dialog_title','Histórico de navegação')
        close=node(BASE+'browse_access_tip_dialog_close')
        other=node(BASE+'browse_access_tip_dialog_enable','Ativar')
        self.assertIs(self.select.browse_history_tip_close([title,close,other]),close)
        for nodes in ([close,other],[title,other],[title,close,close],
                      [title,{**close,'enabled':'false'}],
                      [{**title,'text':'Outro aviso'},close]):
            self.assertIsNone(self.select.browse_history_tip_close(nodes))
    def test_forward_only_exact_unique(self):
        forward=node(FWD)
        self.assertIs(self.select.post_share_node([forward]),forward)
        for nodes in ([forward,forward],[{**forward,'clickable':'false'}],
                      [node('different','forward_count')],[{**forward,'enabled':'false'}]):
            self.assertIsNone(self.select.post_share_node(nodes))
        label=node('legacy','Compartilhar')
        self.assertIs(self.select.post_share_node([label]),label)
        self.assertIsNone(self.select.post_share_node([label,label,forward]))
    def test_avatar_only_exact_unique_negative(self):
        method=extract(Path('kwai-up/kwai_up.py'),'Publisher',{'dismiss_known_overlays'},
            {'center':center,'unicodedata':unicodedata,
             'NOTIFICATION_CLOSE_ID':'unused-notice','CREATOR_GUIDE_CLOSE_ID':'unused-guide',
             'find_id':lambda nodes,rid:next((n for n in nodes if n.get('resource-id')==rid),None)})
        obj=method()
        taps=[]; dumps=[]
        obj.tap_node=lambda n,seconds:taps.append(n)
        obj.dump=lambda stage:dumps.append(stage) or ['fresh']
        obj.adb=SimpleNamespace(run=lambda *a,**k:self.fail('unexpected ADB'))
        title=node(BASE+'ai_avatar_title','Crie sua foto de perfil de IA')
        cancel=node(BASE+'ai_avatar_negative','Cancelar')
        positive=node(BASE+'ai_avatar_positive','Criar agora')
        self.assertEqual(obj.dismiss_known_overlays([title,positive,cancel],'qa'),['fresh'])
        self.assertEqual(taps,[cancel]);self.assertEqual(dumps,['qa-ai-avatar-cancelled'])
        for nodes in ([title,positive],[positive,cancel],[title,cancel,cancel],
                      [title,{**cancel,'enabled':'false'}],[title,{**cancel,'text':'Criar agora'}]):
            self.assertIs(obj.dismiss_known_overlays(nodes,'qa'),nodes)
        self.assertEqual(taps,[cancel]);self.assertEqual(dumps,['qa-ai-avatar-cancelled'])
if __name__=='__main__': unittest.main()
