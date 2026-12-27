"""Captionless Kwai public-proof semantics; no browser, network, or media I/O."""
import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import nullcontext
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("kwai_captionless_public_qa",ROOT/"tools"/"kwai_public_feed_proof.py")
proof=importlib.util.module_from_spec(spec);sys.modules[spec.name]=proof;spec.loader.exec_module(proof)
T=1800000000000
BASE="2"*19
NEW="3"*19
OTHER="4"*19
SHA="a"*64
def row(photo,stamp,caption="",account="lucasrosalem"):
    return dict(photo_id=photo,created_ms=stamp,caption=caption,account=account,author="Lucas Rosalem",media_url="https://fixture.test/"+photo)
def prove(rows,compare=None,**kw):
    if compare is None:compare=lambda *args:{"source_best_inliers":[250,260,270,280],"qualifying_distinct_frames":4}
    args=dict(job_id="emergency-kwai-fixture",caption="",expected_sha=SHA,source_file="fixture.mp4",
              baseline_ids=[BASE],started_ms=T,caption_optional=True)
    args.update(kw)
    with patch.object(proof,"get_feed",return_value=rows),patch.object(proof.time,"time",return_value=(T+1000)/1000), \
         patch.object(proof.tempfile,"TemporaryDirectory",return_value=nullcontext("/virtual")), \
         patch.object(proof.pathlib.Path,"is_file",return_value=True),patch.object(proof,"sha256_file",return_value=SHA), \
         patch.object(proof,"download_public_media"),patch.object(proof,"compare_media",side_effect=compare):
        return proof.prove(**args)
class CaptionlessProofTests(unittest.TestCase):
    def test_unique_blank_source_with_exact_baseline(self):
        result=prove([row(NEW,T+100),row(BASE,T-1000000)])
        self.assertEqual(result["photo_id"],NEW)
        self.assertTrue(result["captionless_unique_media_match"])
        self.assertFalse(result["title_match"])
        self.assertEqual(result["baseline_photo_ids"],[BASE])
    def test_blank_is_not_wildcard(self):
        with self.assertRaises(proof.ProofError):
            prove([row(NEW,T+100,"text from a different publication"),row(BASE,T-1000000)])
    def test_unavailable_or_duplicate_candidate_is_not_unique(self):
        rows=[row(NEW,T+100),row(OTHER,T+50),row(BASE,T-1000000)]
        with self.assertRaisesRegex(proof.ProofError,"no_unique"):prove(rows)
        def unavailable(source,published):
            if OTHER in str(published):raise proof.ProofError("media_download_failed")
            return {"source_best_inliers":[250,260,270,280],"qualifying_distinct_frames":4}
        with self.assertRaisesRegex(proof.ProofError,"captionless_candidate_not_decidable"):prove(rows,unavailable)
    def test_baseline_time_identity_required(self):
        for rows in ([row(NEW,T+100)],[row(NEW,T+100),row(BASE,T-1)],
                     [row(NEW,T+100,"","other"),row(BASE,T-1000000)]):
            with self.assertRaises(proof.ProofError):prove(rows)
        with self.assertRaises(proof.ProofError):
            prove([row(NEW,T+100),row(BASE,T-1000000)],baseline_ids=[])
if __name__=="__main__":unittest.main()
