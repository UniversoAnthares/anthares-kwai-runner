"""Kwai promo dismissal must not tap a reward or clear an authenticated session."""
from __future__ import annotations
import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("kwai_bonus_overlay_core",ROOT/"kwai-up"/"kwai_up.py")
core=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=core
spec.loader.exec_module(core)

class BonusOverlayTests(unittest.TestCase):
    def publisher(self):
        p=object.__new__(core.Publisher)
        p.adb=Mock()
        p.tap_node=Mock()
        p.dump=Mock(return_value=[{"text":"@lucasrosalem"}])
        return p

    def test_positive_bonus_overlay_back_only_and_fresh_dump(self):
        p=self.publisher()
        nodes=[{"text":"Aumento dos bônus! Venha e ganhe..."},{"text":"Ver meus bônus"}]
        with patch.object(core.time,"sleep"):
            result=p.dismiss_known_overlays(nodes,"06-auth-profile")
        p.adb.run.assert_called_once_with("shell","input","keyevent","4",check=False)
        p.tap_node.assert_not_called()
        p.dump.assert_called_once_with("06-auth-profile-bonus-promo-dismissed")
        self.assertIs(result,p.dump.return_value)

    def test_normalizes_whitespace_case_and_accents(self):
        p=self.publisher()
        nodes=[{"text":" AUMENTO DOS BÔNUS!   VENHA E GANHE até mais "},{"text":" Ver  meus BÔNUS "}]
        with patch.object(core.time,"sleep"):
            p.dismiss_known_overlays(nodes,"profile")
        p.adb.run.assert_called_once_with("shell","input","keyevent","4",check=False)
        p.tap_node.assert_not_called()

    def test_one_marker_or_unrelated_login_does_not_dismiss(self):
        for nodes in (
            [{"text":"Ver meus bônus"}],
            [{"text":"Aumento dos bônus! Venha e ganhe..."},{"text":"Entrar"}],
            [{"text":"Aumento dos bônus!"},{"text":"Ver meus bônus"}],
            [{"text":"Faça login"},{"text":"Ganhe bônus"}],
        ):
            with self.subTest(nodes=nodes):
                p=self.publisher()
                self.assertIs(p.dismiss_known_overlays(nodes,"profile"),nodes)
                p.adb.run.assert_not_called()
                p.tap_node.assert_not_called()
                p.dump.assert_not_called()

if __name__=="__main__":
    unittest.main()
