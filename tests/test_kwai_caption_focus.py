"""Kwai caption control requires real focus and exact text before readiness."""
from __future__ import annotations
import importlib.util
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("kwai_caption_focus_core",ROOT/"kwai-up"/"kwai_up.py")
core=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=core
spec.loader.exec_module(core)
CAPTION="Dorian caption for exact UI readback"

def editor(text="",focused="true"):
    return {"resource-id":core.EDITOR_ID,"text":text,"focused":focused,
            "class":"android.widget.EditText","bounds":"[10,20][200,80]"}

class CaptionFocusTests(unittest.TestCase):
    def publisher(self):
        p=object.__new__(core.Publisher)
        p.cfg=SimpleNamespace(caption=CAPTION)
        p.adb=Mock()
        p.tap_node=Mock()
        p.dump=Mock()
        def run(*a,**kw):
            if a[:4]==("shell","settings","get","secure"):return "com.android.adbkeyboard/.AdbIME"
            if "dumpsys" in a:return "mInputShown=false"
            if "runtest" in a:return "ANTHARES_UI_OK action=setFirstEditText\nOK (1 test)"
            return ""
        p.adb.run.side_effect=run
        return p

    def test_real_xml_parse_preserves_focus_gate(self):
        def parsed(text,focused):
            import xml.sax.saxutils as sx
            value=sx.escape(text,{'"':'&quot;'})
            xml=(f'<hierarchy><node resource-id="{core.EDITOR_ID}" class="android.widget.EditText" '
                 f'text="{value}" focused="{focused}" focusable="true" clickable="true" enabled="true" bounds="[10,20][200,80]"/></hierarchy>')
            return core.parse_nodes(xml.encode('utf-8'))
        initial=parsed('placeholder','false')
        actual=parsed('placeholder','true')
        self.assertEqual(actual[0]['focused'],'true')
        self.assertEqual(actual[0]['focusable'],'true')
        p=self.publisher()
        p.dump.side_effect=[actual,parsed(CAPTION,'true')]
        with patch.dict(core.os.environ,{"KWAI_UP_CAPTION_INPUT_METHOD":"adbkeyboard"},clear=False),patch.object(core.time,"sleep"):
            p.fill_caption(initial)
        self.assertIn(("shell","am","broadcast","-a","ADB_CLEAR_TEXT"),[x.args for x in p.adb.run.call_args_list])
        p=self.publisher()
        p.dump.return_value=initial
        with patch.dict(core.os.environ,{"KWAI_UP_CAPTION_INPUT_METHOD":"adbkeyboard"},clear=False),patch.object(core.time,"sleep"):
            with self.assertRaisesRegex(core.KwaiUpError,"caption-editor-not-focused"):
                p.fill_caption(initial)
        self.assertFalse(any('broadcast' in x.args for x in p.adb.run.call_args_list))

    def test_blank_default_accepts_only_exact_hint_or_empty_actual_xml(self):
        def parsed(text):
            import xml.sax.saxutils as sx
            value=sx.escape(text,{'"':'&quot;'})
            return core.parse_nodes((f'<hierarchy><node resource-id="{core.EDITOR_ID}" class="android.widget.EditText" '
                f'text="{value}" focused="true" focusable="true" clickable="true" enabled="true" bounds="[10,20][200,80]"/></hierarchy>').encode())
        hint="Descreva sua publicação, adicione hashtags ou @amigos"
        p=self.publisher();p.cfg.caption=""
        self.assertTrue(p.caption_editor_blank(parsed(hint)))
        self.assertTrue(p.caption_editor_blank(parsed("")))
        self.assertFalse(p.caption_editor_blank(parsed("legenda anterior")))
        self.assertFalse(p.caption_editor_blank(parsed(hint)+parsed("")))
        with patch.dict(core.os.environ,{"KWAI_UP_CAPTION_OPTIONAL":"1"},clear=False):
            p.fill_caption(parsed(hint))
        p.adb.run.assert_not_called();p.tap_node.assert_not_called()
        p.dump.side_effect=[parsed("legenda anterior"),parsed(hint)]
        with patch.dict(core.os.environ,{"KWAI_UP_CAPTION_OPTIONAL":"1"},clear=False),patch.object(core.time,"sleep"):
            p.fill_caption(parsed("legenda anterior"))
        self.assertIn(("shell","am","broadcast","-a","ADB_CLEAR_TEXT"),[x.args for x in p.adb.run.call_args_list])
        self.assertFalse(any("ADB_INPUT_B64" in x.args for x in p.adb.run.call_args_list))

    def test_blank_commit_revalidates_public_privacy_and_unique_post_before_any_tap(self):
        p=self.publisher();p.cfg.caption="";p.cfg.job_id="fixture"
        p.load_ready=Mock(return_value={"profile_before":[]});p.current_activity=Mock(return_value="com.kwai.video/ShareActivity")
        p.emit=Mock();p.verify_after_post=Mock()
        field={"resource-id":core.EDITOR_ID,"class":"android.widget.EditText","text":"",
               "enabled":"true","clickable":"true","focusable":"true","bounds":"[1,1][90,90]"}
        pub={"resource-id":core.FINAL_POST_ID,"enabled":"true","clickable":"true","bounds":"[1,100][90,190]"}
        privacy={"resource-id":core.PRIVACY_ID,"text":"Privado","bounds":"[1,200][90,290]"}
        with patch.dict(core.os.environ,{"KWAI_UP_CAPTION_OPTIONAL":"1"},clear=False):
            p.dump.return_value=[field,pub,privacy]
            with self.assertRaisesRegex(core.KwaiUpError,"caption-blank-public-boundary-mismatch"):p.commit()
            p.dump.return_value=[field,pub,pub,{**privacy,"text":"Público"}]
            with self.assertRaisesRegex(core.KwaiUpError,"caption-blank-public-boundary-mismatch"):p.commit()
        p.tap_node.assert_not_called();p.emit.assert_not_called();p.verify_after_post.assert_not_called()

    def test_hidden_ime_no_back_and_exact_caption(self):
        p=self.publisher()
        p.dump.side_effect=[[editor("placeholder")],[editor(CAPTION)]]
        with patch.dict(core.os.environ,{"KWAI_UP_CAPTION_INPUT_METHOD":"adbkeyboard"},clear=False), patch.object(core.time,"sleep"):
            p.fill_caption([editor("placeholder","false")])
        calls=[x.args for x in p.adb.run.call_args_list]
        self.assertIn(("shell","am","broadcast","-a","ADB_CLEAR_TEXT"),calls)
        self.assertFalse(any("KEYCODE_BACK" in c for c in calls))
        self.assertEqual(p.dump.call_count,2)

    def test_unfocused_editor_no_broadcast(self):
        p=self.publisher()
        p.dump.return_value=[editor("placeholder","false")]
        with patch.dict(core.os.environ,{"KWAI_UP_CAPTION_INPUT_METHOD":"adbkeyboard"},clear=False),patch.object(core.time,"sleep"):
            with self.assertRaisesRegex(core.KwaiUpError,"caption-editor-not-focused"):
                p.fill_caption([editor("placeholder","false")])
        self.assertFalse(any("broadcast" in c.args for c in p.adb.run.call_args_list))

    def test_return_dialog_cancel_only(self):
        p=self.publisher()
        cancel={"text":"Cancelar","bounds":"[10,20][120,80]"}
        nodes=[{"resource-id":"com.kwai.video:id/dialog_content"},
               {"text":"Voltar para editar o vídeo?"},{"text":"Editar vídeo"},{"text":"Salvar como rascunho"},cancel]
        p.dump.return_value=[editor("placeholder","false")]
        self.assertIs(p.dismiss_caption_return_dialog(nodes,"caption-focus"),p.dump.return_value)
        p.tap_node.assert_called_once_with(cancel,1)
        p.adb.run.assert_not_called()

    def test_unrelated_cancel_untouched(self):
        p=self.publisher()
        nodes=[{"text":"Cancelar"},{"text":"Voltar para editar o vídeo?"}]
        self.assertIs(p.dismiss_caption_return_dialog(nodes,"caption-focus"),nodes)
        p.tap_node.assert_not_called()

    def test_fallback_jars_only_unique_focused_editor_and_exact_readback(self):
        p=self.publisher()
        p.dump.side_effect=[[editor("placeholder")],[editor("placeholder")],[editor(CAPTION)]]
        with patch.dict(core.os.environ,{"KWAI_UP_CAPTION_INPUT_METHOD":"adbkeyboard","KWAI_UP_UIAUTOMATOR_JAR":"synthetic.jar"},clear=False),patch.object(core.Path,"is_file",return_value=True),patch.object(core.time,"sleep"):
            p.fill_caption([editor("placeholder","false")])
        self.assertEqual(sum("setFirstEditText" in c.args for c in p.adb.run.call_args_list),1)
        self.assertFalse(any("KEYCODE_BACK" in c.args for c in p.adb.run.call_args_list))

    def test_ambiguous_fallback_fails_closed(self):
        p=self.publisher()
        p.dump.side_effect=[[editor("placeholder")],[editor("placeholder"),{"class":"android.widget.EditText","resource-id":"other"}]]
        with patch.dict(core.os.environ,{"KWAI_UP_CAPTION_INPUT_METHOD":"adbkeyboard","KWAI_UP_UIAUTOMATOR_JAR":"synthetic.jar"},clear=False),patch.object(core.time,"sleep"):
            with self.assertRaisesRegex(core.KwaiUpError,"caption-adbkeyboard-readback-mismatch"):
                p.fill_caption([editor("placeholder","false")])
        self.assertFalse(any("runtest" in c.args for c in p.adb.run.call_args_list))

if __name__=="__main__":
    unittest.main()
