"""Windows Kwai child processes must be invisible without affecting POSIX CI."""
from __future__ import annotations
import ast
import importlib.util
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("kwai_hidden_core",ROOT/"kwai-up"/"kwai_up.py")
core=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=core
spec.loader.exec_module(core)

PATHS=("kwai-up/kwai_up.py","tools/kwai_device_failover_worker.py","tools/android_device_adapters.py",
       "tools/kwai_native_cortes.py","tools/kwai_phone_share_clipboard.py","tools/kwai_physical_public_proof.py",
       "tools/kwai_physical_queue_daemon.py","tools/kwai_verify_public_post.py","tools/kwai_unproven_reconcile_policy.py",
       "ops/windows/cortes-kwai-autoheal.py","kwai-up/kwai_up_job.py")

class VisibilityTests(unittest.TestCase):
    def test_windows_preserves_flags_and_sets_hide(self):
        si=SimpleNamespace(dwFlags=32,wShowWindow=5)
        with patch.object(os,"name","nt"),patch.object(core.subprocess,"CREATE_NO_WINDOW",0x08000000,create=True), \
             patch.object(core.subprocess,"STARTF_USESHOWWINDOW",1,create=True),patch.object(core.subprocess,"SW_HIDE",0,create=True), \
             patch.object(core.subprocess,"STARTUPINFO",return_value=si,create=True):
            result=core._kwai_hidden_kwargs({"creationflags":8,"stdout":-1})
        self.assertEqual(result["creationflags"],0x08000008)
        self.assertEqual(si.dwFlags,33)
        self.assertEqual(si.wShowWindow,0)
        self.assertEqual(result["stdout"],-1)

    def test_posix_passes_original_options(self):
        options={"stdout":-1}
        with patch.object(os,"name","posix"):
            self.assertIs(core._kwai_hidden_kwargs(options),options)
        self.assertEqual(options,{"stdout":-1})

    def test_only_wrappers_invoke_raw_subprocess(self):
        for p in PATHS:
            with self.subTest(path=p):
                tree=ast.parse((ROOT/p).read_text(encoding="utf-8"))
                for node in ast.walk(tree):
                    if not isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):continue
                    if node.name in ("_kwai_hidden_run","_kwai_hidden_popen"):continue
                    for call in ast.walk(node):
                        if isinstance(call,ast.Call) and isinstance(call.func,ast.Attribute):
                            self.assertFalse(isinstance(call.func.value,ast.Name)
                                             and call.func.value.id=="subprocess"
                                             and call.func.attr in ("run","Popen"),(p,node.name))
        # Adapter test fakes remain injectable; defaults go through hidden wrapper.
        source=(ROOT/"tools/android_device_adapters.py").read_text(encoding="utf-8")
        self.assertNotIn("run=subprocess.run",source)
        self.assertNotIn("run: Callable = subprocess.run",source)

if __name__=="__main__":
    unittest.main()
