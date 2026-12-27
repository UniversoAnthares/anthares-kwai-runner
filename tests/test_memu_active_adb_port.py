"""Regression: a working MEmu on 5038 must not be restarted to reach 5037."""
import os
import pathlib
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
import android_device_adapters as a

class MemuPortTests(unittest.TestCase):
    def fake(self, active):
        calls=[]
        def run(cmd, **kwargs):
            calls.append(cmd)
            if cmd[-1]=='get-state':
                return SimpleNamespace(returncode=0 if cmd[2]==active else 1,
                                       stdout='device' if cmd[2]==active else '',stderr='')
            if cmd[-1]=='sys.boot_completed':
                return SimpleNamespace(returncode=0,stdout='1',stderr='')
            if 'pm' in cmd:
                return SimpleNamespace(returncode=0,stdout='package:/data/app/base.apk',stderr='')
            return SimpleNamespace(returncode=0,stdout='',stderr='')
        return calls,run
    def test_fallback_does_not_restart(self):
        with patch.dict(os.environ,{'ANTHARES_MEMU_ADB_PORT':'5037'}):
            calls,run=self.fake('5038')
            self.assertTrue(a.ensure_memu_transport('adb','127.0.0.1:21543',run))
            self.assertEqual(os.environ['ANTHARES_MEMU_ADB_PORT'],'5038')
            self.assertEqual([c[2] for c in calls],['5037','5038'])
            self.assertTrue(all(c[-1]=='get-state' for c in calls))
    def test_primary_remains_available(self):
        with patch.dict(os.environ,{'ANTHARES_MEMU_ADB_PORT':'5037'}):
            calls,run=self.fake('5037')
            self.assertTrue(a.ensure_memu_transport('adb','127.0.0.1:21543',run))
            self.assertEqual(os.environ['ANTHARES_MEMU_ADB_PORT'],'5037')
            self.assertEqual(len(calls),1)
    def test_adapter_probes_selected_port_without_assuming_auth(self):
        with patch.dict(os.environ,{'ANTHARES_MEMU_ADB_PORT':'5038','ANTHARES_MEMU_KWAI_AUTHENTICATED':'false'}):
            calls,run=self.fake('5038')
            health=a.MEmuAdapter('127.0.0.1:21543',run=run).probe()
            self.assertTrue(health.online and health.boot_completed and health.package_installed)
            self.assertFalse(health.authenticated)
            self.assertTrue(all(c[2]=='5038' for c in calls))
    def test_non_memu_serial_is_not_promoted(self):
        calls,run=self.fake('5038')
        self.assertIsNone(a.select_memu_adb_port('adb','physical-device',run))
        self.assertEqual(calls,[])

if __name__=='__main__':
    unittest.main()
