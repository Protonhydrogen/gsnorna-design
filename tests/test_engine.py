from __future__ import annotations
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.engine import (_evaluate_candidate, _guide_pair_for_arms,
                         _target_variants, design, fill_scaffold, load_vienna, normalize_sequence)

EXAMPLES = ROOT / "examples"

def read_fasta(path: Path) -> dict[str, str]:
    records: dict[str, list[str]] = {}
    current = None
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith(">"):
            current = line[1:].split()[0]
            records[current] = []
        elif current is not None:
            records[current].append(line)
    return {name: "".join(parts) for name, parts in records.items()}

class DesignEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.RNA = load_vienna()
        cls.constructs = read_fasta(EXAMPLES / "reference_constructs.fasta")

    def test_accepts_dna_and_rna(self):
        self.assertEqual(normalize_sequence(">x\nacgt u"), "ACGTU")
        self.assertEqual(normalize_sequence("augc"), "AUGC")

    def test_rejects_mixed_alphabets_and_invalid_cds_coordinates(self):
        base = {"position": 3, "region": "coding", "coding_start": 1,
                "min_arm": 4, "max_arm": 4, "scaffolds": ["ACA36"]}
        with self.assertRaisesRegex(ValueError, "不要混用 T 和 U"):
            design({**base, "sequence": "ATU" + "A" * 40})
        # The engine locks the U/T target site before it reads CDS coordinates, so
        # these fixtures carry a valid T site and an out-of-range CDS start.
        with self.assertRaisesRegex(ValueError, "CDS 起点需在"):
            design({**base, "sequence": "AAT" + "A" * 40, "coding_start": 44})
        with self.assertRaisesRegex(ValueError, "位于提供的 CDS 起点之前"):
            design({**base, "sequence": "AT" + "A" * 41, "position": 2, "coding_start": 3})

    def test_common_application_and_wildtype_scaffolds_match_fixed_motifs(self):
        application, _ = fill_scaffold("ACA19", ["", "", "", ""])
        wt, _ = fill_scaffold("ACA19-WT", ["", "", "", ""])
        engineered, _ = fill_scaffold("ACA19-5addCU", ["", "", "", ""])
        # The annotated ACA19 application scaffold fixes all eight bases before g1.
        self.assertTrue(application.startswith("GUGCACAU"))
        self.assertIn("GACCUGCUUUCUUCUAUGUGAGUAGUGUU", application)
        self.assertIn("AUGUGCUAUACAA", application)
        self.assertIn("GACCUGCUUUCUUUUAUGUGAGUAGUGUU", wt)
        self.assertTrue(engineered.startswith("GUGCACAUCU"))
        self.assertNotEqual(application, wt)
        self.assertNotEqual(application, engineered)
        guides_a = ["AAAAAA", "CCCCCC", "GGGGGG", "UUUUUU"]
        guides_b = ["UUUUUU", "GGGGGG", "CCCCCC", "AAAAAA"]
        design_a, spans_a = fill_scaffold("ACA19", guides_a)
        design_b, spans_b = fill_scaffold("ACA19", guides_b)
        self.assertEqual(len(spans_a), 4)
        self.assertEqual([design_a[a:b] for a, b in spans_a], guides_a)
        self.assertEqual([design_b[a:b] for a, b in spans_b], guides_b)

        def fixed_regions(sequence, spans):
            pieces, cursor = [], 0
            for start, end in spans:
                pieces.append(sequence[cursor:start])
                cursor = end
            pieces.append(sequence[cursor:])
            return "".join(pieces)

        self.assertEqual(fixed_regions(design_a, spans_a), fixed_regions(design_b, spans_b))
        # Published reference constructs (examples/reference_constructs.fasta).
        self.assertTrue(self.constructs["gACA19"].startswith("GUGCACA"))
        self.assertTrue(self.constructs["gACA19-5addCU"].startswith("GUGCACAUCU"))
        app_2025 = [seq for name, seq in self.constructs.items() if name.startswith("gsno-")]
        self.assertEqual(len(app_2025), 3)
        self.assertTrue(all(seq.startswith("GUGCACA") for seq in app_2025))
        self.assertEqual(sum("CUUUCUUCU" in seq for seq in app_2025), 3)
        self.assertTrue(all("AUGUGCUAUACAA" in seq for seq in app_2025))
        aca36, _ = fill_scaffold("ACA36", ["", "", "", ""])
        self.assertTrue(aca36.startswith("UUCCAAA"))
        self.assertIn("GGACAUUAAAAUGGGCUAAGGGAG", aca36)

    def test_only_target_slots_vary_in_both_scaffolds(self):
        guides_a = ["AAAAAA", "CCCCCC", "GGGGGG", "UUUUUU"]
        guides_b = ["UUUUUU", "GGGGGG", "CCCCCC", "AAAAAA"]
        for scaffold in ("ACA19", "ACA36"):
            with self.subTest(scaffold=scaffold):
                seq_a, spans_a = fill_scaffold(scaffold, guides_a)
                seq_b, spans_b = fill_scaffold(scaffold, guides_b)
                self.assertEqual(len(spans_a), 4)
                self.assertEqual([seq_a[a:b] for a, b in spans_a], guides_a)
                self.assertEqual([seq_b[a:b] for a, b in spans_b], guides_b)

                def fixed_regions(sequence, spans):
                    pieces, cursor = [], 0
                    for start, end in spans:
                        pieces.append(sequence[cursor:start])
                        cursor = end
                    pieces.append(sequence[cursor:])
                    return "".join(pieces)

                self.assertEqual(fixed_regions(seq_a, spans_a), fixed_regions(seq_b, spans_b))

    def test_aca19_comparator_scaffolds_cannot_be_used_for_design(self):
        base = {"sequence": "A" * 35 + "U" + "A" * 35, "position": 36,
                "region": "unknown", "min_arm": 4, "max_arm": 4}
        for scaffold in ("ACA19-WT", "ACA19-5addCU"):
            with self.subTest(scaffold=scaffold):
                with self.assertRaisesRegex(ValueError, "TARGET 插槽"):
                    design({**base, "scaffolds": [scaffold]})

    def test_open_context_can_pass_all_structure_gates(self):
        # A deliberately open target context exercises a genuine passing path.
        seq = "A" * 35 + "U" + "A" * 35
        result = design({"sequence": seq.replace("U", "T"), "position": 36, "region": "unknown",
                         "min_arm": 4, "max_arm": 4, "scaffolds": ["ACA19", "ACA36"], "top": 4})
        passing = [c for c in result["candidates"] if c["usable_by_screen"]]
        self.assertTrue(passing)
        self.assertTrue(all("U" in c["snoRNA_sequence"] and "T" not in c["snoRNA_sequence"] for c in passing))
        self.assertGreaterEqual(passing[0]["hairpin_loops_in_guide_open_fold"], 2)
        self.assertTrue(0.0 <= passing[0]["pocket_guide_edge_1_unpaired_probability"] <= 1.0)
        self.assertTrue(0.0 <= passing[0]["pocket_guide_edge_2_unpaired_probability"] <= 1.0)
        self.assertEqual(len(passing[0]["snoRNA_mfe_structure"]), len(passing[0]["snoRNA_sequence"]))
        self.assertEqual(len(passing[0]["guide_open_constrained_structure"]), len(passing[0]["snoRNA_sequence"]))
        self.assertEqual(len(passing[0]["target_mfe_structure"]), len(seq))

    def test_target_sequence_is_immutable_and_non_u_sites_are_rejected(self):
        target_dna = "A" * 35 + "T" + "A" * 35
        target_rna = target_dna.replace("T", "U")
        result = design({"sequence": target_dna, "position": 36, "region": "coding",
                         "coding_start": 1, "min_arm": 4, "max_arm": 4,
                         "scaffolds": ["ACA36"], "top": 1})
        self.assertEqual(result["target_sequence_rna_before"], target_rna)
        self.assertEqual(result["target_sequence_rna_unchanged"], target_rna)
        self.assertTrue(all(c["target_sequence_rna_unchanged"] == target_rna for c in result["candidates"]))
        self.assertTrue(all(not c["target_edits"] for c in result["candidates"]))
        self.assertEqual(result["target_variants_tested"], 1)
        self.assertTrue(all(c["target_guide_alignment"]["unpaired_target_motif_5to3"] == "UA"
                            and c["target_guide_alignment"]["unpaired_target_positions_1based"] == [36, 37]
                            for c in result["candidates"]))
        for region, cds in (("unknown", None), ("noncoding", None), ("coding", 1)):
            with self.subTest(region=region):
                with self.assertRaisesRegex(ValueError, "靶序列保持不变"):
                    design({"sequence": target_dna[:35] + "C" + target_dna[36:], "position": 36,
                            "region": region, "coding_start": cds, "min_arm": 4,
                            "max_arm": 4, "scaffolds": ["ACA36"]})

    def test_user_example_position_39_stays_c_and_pairs_g_without_target_edit(self):
        original = normalize_sequence("AAGCTGGAGTACAACTACAACAGCCACaacGTaTGAATCATGGCCGACAAGCAGAAGAACGGC").replace("T", "U")
        target = next(_target_variants(original, 34))
        self.assertEqual(target, original)
        self.assertEqual(target[38], "C")
        site = 33
        left, right = target[site - 6:site], target[site + 2:site + 8]
        guide_left, guide_right, _ = _guide_pair_for_arms(left, right)
        candidate = _evaluate_candidate(self.RNA, target, site, "ACA19", 6, guide_left, guide_right,
                                        0, "DNA")
        self.assertEqual(candidate["target_guide_alignment"]["unpaired_target_motif_5to3"], "UG")
        self.assertEqual(candidate["target_guide_alignment"]["unpaired_target_positions_1based"], [34, 35])
        self.assertEqual(candidate["target_guide_alignment"]["target_right_5to3"], "AAUCAU")
        self.assertEqual(candidate["target_guide_alignment"]["target_right_positions_1based"], [36, 41])
        self.assertEqual(candidate["target_guide_alignment"]["guide_right_3to5"], "UUAGUA")
        self.assertEqual(candidate["target_guide_alignment"]["pair_marks_right"], "||||||")
        self.assertEqual(candidate["target_guide_alignment"]["target_right_5to3"][3], "C")
        self.assertEqual(candidate["target_guide_alignment"]["guide_right_3to5"][3], "G")
        self.assertEqual(candidate["target_guide_alignment"]["pair_marks_right"][3], "|")
        with self.assertRaisesRegex(ValueError, "UN 二核苷酸"):
            next(_target_variants("A" * 35 + "U", 36))

    def test_reference_constructs_fold(self):
        self.assertEqual(len(self.constructs), 6)
        for name, item in self.constructs.items():
            with self.subTest(construct=name):
                seq = normalize_sequence(item)
                structure, mfe = self.RNA.fold(seq)
                self.assertEqual(len(structure), len(seq), name)
                self.assertTrue(float(mfe) < 0, name)

    def test_published_2025_target_contexts_run_through_designer(self):
        fixture = json.loads((EXAMPLES / "target_sites.json").read_text(encoding="utf-8"))
        self.assertEqual(len(fixture["targets"]), 3)
        for item in fixture["targets"]:
            pos = item["target_position_in_context_1based"]
            self.assertEqual(item["sequence_dna"][pos - 1], "T", item["name"])
            result = design({"sequence": item["sequence_dna"], "position": pos, "region": "unknown",
                             "min_arm": 4, "max_arm": 4, "scaffolds": ["ACA19", "ACA36"], "top": 2})
            self.assertGreaterEqual(result["candidate_count"], 2, item["name"])
            self.assertTrue(all(c["target_guide_window_rna_5to3"][4:6] == "U" + item["sequence_dna"].replace("T", "U")[pos]
                                for c in result["candidates"]), item["name"])
            self.assertTrue(all(c["target_sequence_rna_unchanged"] == item["sequence_dna"].replace("T", "U")
                                for c in result["candidates"]), item["name"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
