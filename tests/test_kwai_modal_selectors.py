"""Synthetic selectors: no ADB or network/device access."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
import re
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
            {'browse_history_tip_close','post_share_node','direct_share_menu_node','share_receiver_node','chooser_resumed','fresh_share_receipt'}, {'ku':SimpleNamespace(center=center,KwaiUpError=ValueError),'re':re})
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
    def test_direct_share_selectors(self):
        more=node('com.kwai.video.basis:id/share_to_text','Mais')
        self.assertIs(self.select.direct_share_menu_node([more]),more)
        for nodes in ([more,more],[{**more,'enabled':'false'}],[node('different','Mais')]):
            self.assertIsNone(self.select.direct_share_menu_node(nodes))
        target=node('android:id/text1','Anthares Kwai Share Proof',clickable='false')
        self.assertIs(self.select.share_receiver_node([node('other','Chrome'),target]),target)
        self.assertIsNone(self.select.share_receiver_node([target,target]))
        self.assertIsNone(self.select.share_receiver_node([{**target,'enabled':'false'}]))
        self.assertTrue(self.select.chooser_resumed('mResumedActivity: ActivityRecord{abc u0 android/com.android.internal.app.ChooserActivity t123}'))
        self.assertFalse(self.select.chooser_resumed('mResumedActivity: ActivityRecord{abc u0 com.android.chrome/com.google.android.apps.chrome.Main t123}'))
        self.assertFalse(self.select.chooser_resumed('history android/com.android.internal.app.ChooserActivity'))
        self.assertFalse(self.select.chooser_resumed('mResumedActivity: ActivityRecord{abc u0 android/com.android.internal.app.ChooserActivity t123}\\ntopResumedActivity=ActivityRecord{def u0 com.android.chrome/com.google.android.apps.chrome.Main t123}'))
    def test_direct_share_fresh_receipts(self):
        start=1800000000000
        now=start+500
        url='https://k.kwai.com/p/abc_DEF-123'
        old=f'I/AntharesKwaiShare: DIRECT_SHARE_RECEIPT at_ms={start-1} url={url}'
        fresh=f'I/AntharesKwaiShare: DIRECT_SHARE_RECEIPT at_ms={start+1} url={url}'
        future=f'I/AntharesKwaiShare: DIRECT_SHARE_RECEIPT at_ms={now+10001} url={url}'
        bad=f'I/AntharesKwaiShare: DIRECT_SHARE_RECEIPT at_ms={start+1} url=https://evil.example/p/abc'
        self.assertIsNone(self.select.fresh_share_receipt('\\n'.join([old,future,bad]),start,now))
        self.assertEqual(self.select.fresh_share_receipt('\\n'.join([old,fresh,fresh]),start,now),url)
        self.assertIsNone(self.select.fresh_share_receipt(fresh+'?extra=1',start,now))
        other=f'I/AntharesKwaiShare: DIRECT_SHARE_RECEIPT at_ms={start+2} url=https://k.kwai.com/p/different'
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            self.select.fresh_share_receipt('\\n'.join([fresh,other]),start,now)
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
