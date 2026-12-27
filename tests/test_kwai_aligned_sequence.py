"""Regression: legacy SIFT threshold unchanged; strict aligned fallback only
after SIFT mismatch. Real codec fixture uses locally generated noise/scenes only.
"""
import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("kwai_aligned_proof_qa",ROOT/"tools"/"kwai_public_feed_proof.py")
proof=importlib.util.module_from_spec(spec);sys.modules[spec.name]=proof;spec.loader.exec_module(proof)
class AlignedFallbackTests(unittest.TestCase):
    def test_sift_unchanged_and_fallback_only_after_mismatch(self):
        a,b=Path("synthetic-source"),Path("synthetic-public")
        match={"kind":"aligned_temporal_frame_sequence_v1"}
        with patch.object(proof,"sampled_features",return_value=(28.4,[1,2,3,4,5,6])), \
             patch.object(proof,"feature_inliers",return_value=239), \
             patch.object(proof,"aligned_sequence_proof",return_value=match) as fallback:
            self.assertEqual(proof.compare_media(a,b),match);fallback.assert_called_once_with(a,b)
        with patch.object(proof,"sampled_features",return_value=(28.4,[1,2,3,4,5,6])), \
             patch.object(proof,"feature_inliers",return_value=240), \
             patch.object(proof,"aligned_sequence_proof") as fallback:
            self.assertEqual(proof.compare_media(a,b)["kind"],"sift_source_to_public_cdn_v1")
            fallback.assert_not_called()
    def test_aligned_failure_not_silently_promoted(self):
        with patch.object(proof,"sampled_features",return_value=(28.4,[1,2,3,4,5,6])), \
             patch.object(proof,"feature_inliers",return_value=100), \
             patch.object(proof,"aligned_sequence_proof",side_effect=proof.ProofError("aligned_sequence_scene_diversity_unproven")):
            with self.assertRaisesRegex(proof.ProofError,"scene_diversity"):
                proof.compare_media(Path("fixture-a"),Path("fixture-b"))
if __name__=="__main__":unittest.main()
