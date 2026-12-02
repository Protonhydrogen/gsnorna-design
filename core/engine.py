from __future__ import annotations

import math
import re
from typing import Any

# The common ACA19 application backbone carries the UUCU central-loop variant.
# Only {g1}..{g4} are the four annotated TARGET blocks; every literal scaffold base is fixed.
# Exact gACA19 wild type and engineered 5addCU remain reference-only, not design options.
SCAFFOLDS = {
    "ACA19": [
        "GUGCACAU{g1}GACCUGCUUUCUUCUAUGUGAGUAGUGUU{g2}AUGUG",
        "CUAUACAAAUAAUUGAAGG{g3}GCAGUAUAACUAUAAAUAGUAAU",
        "GCUGC{g4}CCUUCAGACAAAA",
    ],
    "ACA19-WT": [
        "GUGCACA{g1}GACCUGCUUUCUUUUAUGUGAGUAGUGUU{g2}AUGUG",
        "CUAUACAAAUAAUUGAAGGC{g3}GCAGUAUAACUAUAAAUAGUAAU",
        "GCUGC{g4}CCUUCAGACAAAA",
    ],
    "ACA19-5addCU": [
        "GUGCACAUCU{g1}GACCUGCUUUCUUUUAUGUGAGUAGUGUU{g2}AUGUG",
        "CUAUACAAAUAAUUGAAGGC{g3}GCAGUAUAACUAUAAAUAGUAAU",
        "GCUGC{g4}CCUUCAGACAAAA",
    ],
    "ACA36": [
        "UUCCAAA{g1}UCAGUCCAGGGCAGCUUCCCUGUUCUGA{g2}UUUG",
        "GGACAUUAAAAUGGGCUAAGGGAG{g3}GGGUAGAAAGUAUUAUUCUAUUC{g4}CCUCCCAGCCUACAAAA",
    ],
}
DESIGNABLE_SCAFFOLDS = {"ACA19", "ACA36"}

CODONS = {
    codon: aa for aa, group in {
        "F": "UUU UUC", "L": "UUA UUG CUU CUC CUA CUG", "I": "AUU AUC AUA", "M": "AUG",
        "V": "GUU GUC GUA GUG", "S": "UCU UCC UCA UCG AGU AGC", "P": "CCU CCC CCA CCG",
        "T": "ACU ACC ACA ACG", "A": "GCU GCC GCA GCG", "Y": "UAU UAC", "Stop": "UAA UAG UGA",
        "H": "CAU CAC", "Q": "CAA CAG", "N": "AAU AAC", "K": "AAA AAG", "D": "GAU GAC",
        "E": "GAA GAG", "C": "UGU UGC", "W": "UGG", "R": "CGU CGC CGA CGG AGA AGG",
        "G": "GGU GGC GGA GGG",
    }.items() for codon in group.split()
}
PAIR_WOBBLE = {"U": "G", "G": "U"}  # target base -> guide base for G:U


def normalize_sequence(text: str) -> str:
    body = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(">"))
    seq = re.sub(r"[^A-Za-z]", "", body).upper()
    invalid = sorted(set(seq) - set("ACGTU"))
    if invalid:
        raise ValueError(f"序列含不支持字符：{''.join(invalid)}（仅接受 A/C/G/T/U）")
    if not seq:
        raise ValueError("请粘贴 DNA 或 RNA 序列。")
    return seq


def fill_scaffold(name: str, guides: list[str]) -> tuple[str, list[tuple[int, int]]]:
    parts: list[str] = []
    spans: list[tuple[int, int]] = []
    offset = 0
    for part in SCAFFOLDS[name]:
        for token, literal in re.findall(r"\{(g[1-4])\}|([^{}]+)", part):
            value = guides[int(token[1]) - 1] if token else literal
            value = value.replace("T", "U")
            parts.append(value)
            if token:
                spans.append((offset, offset + len(value)))
            offset += len(value)
    return "".join(parts), spans


def load_vienna():
    try:
        import RNA  # type: ignore
    except ImportError as exc:
        raise RuntimeError("找不到 ViennaRNA Python bindings；请使用项目 README 指定的外部 Python 环境运行。") from exc
    return RNA


def _partition_function(RNA, sequence: str, unpaired: list[int] | None = None,
                        reference_mfe: float | None = None) -> float:
    fc = RNA.fold_compound(sequence)
    if reference_mfe is None:
        _, mfe = fc.mfe()
    else:
        mfe = reference_mfe
    fc.exp_params_rescale(mfe)
    if unpaired:
        for i in unpaired:
            fc.hc_add_up(i + 1)
    _, free_energy = fc.pf()
    return float(free_energy)


def unpaired_probabilities(RNA, sequence: str, position_sets: list[list[int]]) -> list[float]:
    """Joint unpaired probabilities for several 0-based position sets in one RNA ensemble."""
    normalized = [sorted(set(positions)) for positions in position_sets]
    if not normalized:
        return []
    fc = RNA.fold_compound(sequence)
    _, reference_mfe = fc.mfe()
    g_all = _partition_function(RNA, sequence, reference_mfe=reference_mfe)
    temperature = 310.15
    gas_constant = 0.00198720425864083
    probabilities = []
    for positions in normalized:
        if not positions:
            probabilities.append(1.0)
            continue
        g_open = _partition_function(RNA, sequence, positions, reference_mfe)
        probabilities.append(max(0.0, min(1.0, math.exp(
            (g_all - g_open) / (gas_constant * temperature)))))
    return probabilities


def unpaired_probability(RNA, sequence: str, positions: list[int]) -> float:
    """Exact constrained-ensemble probability that all listed 0-based bases are unpaired."""
    return unpaired_probabilities(RNA, sequence, [positions])[0]


def expected_paired_nucleotides(RNA, sequence: str, position_sets: list[list[int]]) -> list[float]:
    """Expected paired nucleotide count in each region from the base-pair ensemble."""
    fc = RNA.fold_compound(sequence)
    _, mfe = fc.mfe()
    fc.exp_params_rescale(mfe)
    fc.pf()
    bpp = fc.bpp()
    n = len(sequence)
    paired_probability = [0.0] * n
    # ViennaRNA's bpp matrix stores each pair once in its upper triangle.
    for i in range(n):
        paired_probability[i] = min(1.0, sum(float(bpp[min(i, j) + 1][max(i, j) + 1])
                                             for j in range(n) if j != i))
    return [sum(paired_probability[i] for i in sorted(set(positions))) for positions in position_sets]


def hairpin_loop_count(db: str) -> int:
    # A hairpin is a paired stem enclosing a terminal unpaired loop.
    return len(re.findall(r"\([^()]+\)", db))


def _base_pairs(db: str) -> set[tuple[int, int]]:
    """Return 0-based base-pair coordinates from a dot-bracket structure."""
    stack: list[int] = []
    pairs: set[tuple[int, int]] = set()
    for i, symbol in enumerate(db):
        if symbol == "(":
            stack.append(i)
        elif symbol == ")" and stack:
            pairs.add((stack.pop(), i))
    return pairs


def constrained_scaffold_fold(RNA, sno: str, spans: list[tuple[int, int]]) -> tuple[str, float, int]:
    fc = RNA.fold_compound(sno)
    for start, end in spans:
        for i in range(start, end):
            fc.hc_add_up(i + 1)
    db, mfe = fc.mfe()
    return db, float(mfe), hairpin_loop_count(db)


def _target_variants(sequence_rna: str, position: int):
    """Yield only the supplied target sequence; target molecules are immutable."""
    site = position - 1
    if not 0 <= site < len(sequence_rna):
        raise ValueError("目标位点坐标超出输入序列。")
    if sequence_rna[site] != "U":
        raise ValueError("输入靶序列保持不变；所选位点必须已经是 U（RNA）或 T（DNA），不会自动替换。")
    if site + 1 >= len(sequence_rna):
        raise ValueError("H/ACA 靶口袋需要 5′→3′ 的 UN 二核苷酸；所选 U/T 后还需至少一个相邻核苷酸 N。")
    yield sequence_rna

def _guide_pair_for_arms(left: str, right: str, wobble_indices: set[tuple[str, int]] | None = None):
    # Inputs are RNA target flanks (5'->3'); guides are antiparallel complements.
    wobble_indices = wobble_indices or set()
    left_guide = list(left.translate(str.maketrans("ACGU", "UGCA"))[::-1])
    right_guide = list(right.translate(str.maketrans("ACGU", "UGCA"))[::-1])
    wobble_count = 0
    for side, target_flank, guide in (("L", left, left_guide), ("R", right, right_guide)):
        for target_i, target_base in enumerate(target_flank):
            if (side, target_i) in wobble_indices:
                alt = PAIR_WOBBLE.get(target_base)
                if alt:
                    guide[len(guide) - 1 - target_i] = alt
                    wobble_count += 1
    return "".join(left_guide), "".join(right_guide), wobble_count


def _pair_marks(target_5to3: str, guide_3to5: str) -> str:
    marks = []
    for target_base, guide_base in zip(target_5to3, guide_3to5):
        if (target_base, guide_base) in {("A", "U"), ("U", "A"), ("G", "C"), ("C", "G")}:
            marks.append("|")
        elif (target_base, guide_base) in {("G", "U"), ("U", "G")}:
            marks.append(":")
        else:
            marks.append("x")
    return "".join(marks)


def _evaluate_candidate(RNA, target: str, site: int, scaffold: str, arm: int | tuple[int, int],
                        left_guide: str, right_guide: str, wobble_count: int,
                        original_format: str,
                        target_fold: tuple[str, float] | None = None) -> dict:
    left_arm, right_arm = (arm, arm) if isinstance(arm, int) else arm
    # In the linear snoRNA 5′->3′ sequence, each pocket's first slot lies
    # before its loop and pairs with the target's 3′ flank. The second slot
    # lies after the loop and pairs with the target's 5′ flank. The display
    # alignment itself remains target 5′->3′ / guide 3′->5′.
    sno, spans = fill_scaffold(scaffold, [right_guide, left_guide, right_guide, left_guide])
    mfe_db, mfe = RNA.fold(sno)
    # Slots g1/g2 and g3/g4 are the two target-binding pockets, respectively.
    p1_positions = list(range(spans[0][0], spans[0][1])) + list(range(spans[1][0], spans[1][1]))
    p2_positions = list(range(spans[2][0], spans[2][1])) + list(range(spans[3][0], spans[3][1]))
    # For each pocket, score the two guide nucleotides flanking the catalytic
    # center: the last base of the pre-loop guide and the first base of the
    # post-loop guide. Both are variable guide bases; no scaffold base enters.
    p1_guide_edge_positions = [spans[0][1] - 1, spans[1][0]]
    p2_guide_edge_positions = [spans[2][1] - 1, spans[3][0]]
    p1_paired, p2_paired = expected_paired_nucleotides(RNA, sno, [p1_positions, p2_positions])
    p1_guide_edge_open, p2_guide_edge_open = unpaired_probabilities(
        RNA, sno, [p1_guide_edge_positions, p2_guide_edge_positions])
    constrained_db, constrained_mfe, hairpins = constrained_scaffold_fold(RNA, sno, spans)
    variable_positions = {i for start, end in spans for i in range(start, end)}
    fixed_positions = set(range(len(sno))) - variable_positions
    scaffold_reference_pairs = {
        pair for pair in _base_pairs(constrained_db)
        if pair[0] in fixed_positions and pair[1] in fixed_positions
    }
    native_fixed_pairs = {
        pair for pair in _base_pairs(mfe_db)
        if pair[0] in fixed_positions and pair[1] in fixed_positions
    }
    retained_scaffold_pairs = len(scaffold_reference_pairs & native_fixed_pairs)
    scaffold_pair_retention = retained_scaffold_pairs / max(len(scaffold_reference_pairs), 1)
    target_mfe_db, target_mfe = target_fold if target_fold is not None else RNA.fold(target)
    target_start = site - left_arm
    target_end = site + right_arm + 1
    target_guide_window = target[target_start:target_end + 1]
    target_left = target[site - left_arm:site]
    target_right = target[site + 2:site + right_arm + 2]
    guide_left_3to5 = left_guide[::-1]
    guide_right_3to5 = right_guide[::-1]
    target_guide_alignment = {
        "target_left_positions_1based": [site - left_arm + 1, site],
        "target_left_5to3": target_left,
        "guide_left_3to5": guide_left_3to5,
        "pair_marks_left": _pair_marks(target_left, guide_left_3to5),
        "target_site_position_1based": site + 1,
        "unpaired_target_site": target[site],
        "unpaired_target_neighbor_3prime": target[site + 1],
        "unpaired_target_motif_5to3": target[site:site + 2],
        "unpaired_target_positions_1based": [site + 1, site + 2],
        "target_right_positions_1based": [site + 3, site + right_arm + 2],
        "target_right_5to3": target_right,
        "guide_right_3to5": guide_right_3to5,
        "pair_marks_right": _pair_marks(target_right, guide_right_3to5),
    }
    # With same two guide arms repeated in both pockets, wobble count is per pocket.
    guide_open_energy_gap = max(0.0, constrained_mfe - mfe)
    p1_fraction_paired = p1_paired / max(len(p1_positions), 1)
    p2_fraction_paired = p2_paired / max(len(p2_positions), 1)
    paired_mean = (p1_paired + p2_paired) / 2
    mean_fraction_paired = (p1_fraction_paired + p2_fraction_paired) / 2
    gates = {
        "two_hairpins_form": hairpins >= 2,
        "pocket1_not_majority_paired": p1_fraction_paired <= 0.50,
        "pocket2_not_majority_paired": p2_fraction_paired <= 0.50,
        "scaffold_core_structure_retained": scaffold_pair_retention >= 0.90,
    }
    usable = all(gates.values())
    score = (
        10 * mean_fraction_paired
        + 0.75 * (1 - (p1_guide_edge_open + p2_guide_edge_open) / 2)
        + wobble_count * 1.6
        + max(0, 2 - hairpins) * 5.0
        + guide_open_energy_gap * 0.15
    )
    seq_out = sno
    return {
        "scaffold": scaffold,
        "arm_length_left": left_arm,
        "arm_length_right": right_arm,
        "arm_length_each_side": left_arm if left_arm == right_arm else None,
        "target_guide_window_rna_5to3": target_guide_window,
        "target_window_positions_1based": [target_start + 1, target_end + 1],
        "target_sequence_rna_unchanged": target,
        "target_mfe_structure": target_mfe_db,
        "target_mfe_kcal_mol": round(target_mfe, 2),
        "guide_left_rna_5to3": left_guide,
        "guide_right_rna_5to3": right_guide,
        "target_guide_alignment": target_guide_alignment,
        "g_u_wobble_pairs_per_pocket": wobble_count,
        "snoRNA_sequence": seq_out,
        "snoRNA_alphabet": "RNA",
        "snoRNA_mfe_structure": mfe_db,
        "snoRNA_mfe_kcal_mol": round(mfe, 2),
        "guide_pocket_1_expected_paired_bases": round(p1_paired, 2),
        "guide_pocket_2_expected_paired_bases": round(p2_paired, 2),
        "guide_pocket_mean_expected_paired_bases": round(paired_mean, 2),
        "guide_pocket_1_expected_paired_fraction": round(p1_fraction_paired, 4),
        "guide_pocket_2_expected_paired_fraction": round(p2_fraction_paired, 4),
        "guide_pocket_mean_expected_paired_fraction": round(mean_fraction_paired, 4),
        "pocket_guide_edge_1_sequence": "".join(sno[i] for i in p1_guide_edge_positions),
        "pocket_guide_edge_1_positions_1based": [i + 1 for i in p1_guide_edge_positions],
        "pocket_guide_edge_1_unpaired_probability": round(p1_guide_edge_open, 4),
        "pocket_guide_edge_2_sequence": "".join(sno[i] for i in p2_guide_edge_positions),
        "pocket_guide_edge_2_positions_1based": [i + 1 for i in p2_guide_edge_positions],
        "pocket_guide_edge_2_unpaired_probability": round(p2_guide_edge_open, 4),
        "guide_open_constrained_structure": constrained_db,
        "guide_open_constrained_mfe_kcal_mol": round(constrained_mfe, 2),
        "guide_open_energy_gap_kcal_mol": round(guide_open_energy_gap, 2),
        "hairpin_loops_in_guide_open_fold": hairpins,
        "scaffold_fixed_pair_retention": round(scaffold_pair_retention, 4),
        "scaffold_reference_fixed_pair_count": len(scaffold_reference_pairs),
        "scaffold_retained_fixed_pair_count": retained_scaffold_pairs,
        "gates": gates,
        "usable_by_screen": usable,
        "rank_score_lower_is_better": round(score, 5),
        "target_edits": [],
        "notes": [
            "guide 配对碱基数是 ViennaRNA 碱基对概率边际分布的期望值；它允许少数 guide 碱基折回配对，不要求整个口袋同时全开。",
            "催化中心两侧 guide 端同时未配对概率为次要软排序指标，不单独否决候选。",
            "‘可用’仅表示通过本项目二级结构筛选，不代表细胞内编辑效率或实验验证。",
        ],
    }


def design(payload: dict[str, Any]) -> dict[str, Any]:
    RNA = load_vienna()
    original = normalize_sequence(str(payload.get("sequence", "")))
    if "T" in original and "U" in original:
        raise ValueError("请输入纯 DNA (A/C/G/T) 或 RNA (A/C/G/U) 序列，不要混用 T 和 U。")
    position = int(payload.get("position", 0))
    if not 1 <= position <= len(original):
        raise ValueError(f"目标位点需在 1 到 {len(original)} 之间（1-based）。")
    fmt = "DNA" if "T" in original and "U" not in original else "RNA" if "U" in original else "DNA"
    original_rna = original.replace("T", "U")
    site = position - 1
    if original_rna[site] != "U":
        raise ValueError("输入靶序列保持不变；所选位点必须已经是 U（RNA）或 T（DNA），不会自动替换。")
    region = str(payload.get("region", "unknown"))
    if region not in {"coding", "noncoding", "unknown"}:
        raise ValueError("区域类型只能是 coding / noncoding / unknown。")
    coding_start = payload.get("coding_start")
    coding_start = int(coding_start) if coding_start not in (None, "") else None
    if region == "coding" and coding_start is None:
        raise ValueError("编码区需提供 1-based CDS 起点以显示氨基酸；靶序列本身不会被修改。")
    if region == "coding" and coding_start is not None:
        if not 1 <= coding_start <= len(original):
            raise ValueError(f"CDS 起点需在 1 到 {len(original)} 之间。")
        if position < coding_start:
            raise ValueError("目标位点位于提供的 CDS 起点之前；请检查区域类型或 CDS 坐标。")
    if region != "coding" and coding_start is not None:
        raise ValueError("只有编码区需要填写 CDS 起点。")
    min_arm = int(payload.get("min_arm", 5))
    max_arm = int(payload.get("max_arm", 10))
    if not 4 <= min_arm <= max_arm <= 12:
        raise ValueError("左右 guide arm 长度范围需满足 4 ≤ 最短 ≤ 最长 ≤ 12。")
    search_mode = str(payload.get("search_mode", "balanced"))
    if search_mode not in {"balanced", "thorough"}:
        raise ValueError("搜索模式只能是 balanced 或 thorough。")
    wobble_seeds_per_scaffold = 4 if search_mode == "balanced" else 8
    scaffold_names = payload.get("scaffolds", ["ACA19", "ACA36"])
    if not scaffold_names or any(x not in DESIGNABLE_SCAFFOLDS for x in scaffold_names):
        raise ValueError("ACA19/ACA36 只允许图示 TARGET 插槽变化，其它骨架碱基固定；ACA19-WT/5addCU 仅供文献对照，不能用于生成。")
    variants = list(_target_variants(original_rna, position))
    target_unchanged = original_rna
    results: list[dict] = []
    exact_results: list[dict] = []
    target_fold = RNA.fold(target_unchanged)
    for target in variants:
        for left_arm in range(min_arm, max_arm + 1):
            for right_arm in range(min_arm, max_arm + 1):
                if site - left_arm < 0 or site + right_arm + 2 > len(target):
                    continue
                left = target[site - left_arm:site]
                right = target[site + 2:site + right_arm + 2]
                lg, rg, _ = _guide_pair_for_arms(left, right)
                for scaffold in scaffold_names:
                    result = _evaluate_candidate(RNA, target, site, scaffold, (left_arm, right_arm),
                                                 lg, rg, 0, fmt, target_fold)
                    exact_results.append(result)
                    results.append(result)

    # Test G:U even when an exact-pair candidate exists: on a small, diverse
    # shortlist only, a wobble may improve pocket exposure or restore a hairpin.
    # This bounds the expensive partition-function work without privileging one scaffold.
    wobble_seeds: list[dict] = []
    for scaffold in scaffold_names:
        ranked = sorted((c for c in exact_results if c["scaffold"] == scaffold),
                        key=lambda c: (not c["usable_by_screen"], c["rank_score_lower_is_better"]))
        selected: list[dict] = []
        sums = sorted({c["arm_length_left"] + c["arm_length_right"] for c in ranked})
        for total in (sums[0], sums[len(sums) // 2], sums[-1]):
            candidate = next((c for c in ranked if c["arm_length_left"] + c["arm_length_right"] == total), None)
            if candidate is not None and candidate not in selected:
                selected.append(candidate)
                if len(selected) >= wobble_seeds_per_scaffold:
                    break
        for candidate in ranked:
            if len(selected) >= wobble_seeds_per_scaffold:
                break
            if candidate not in selected:
                selected.append(candidate)
        wobble_seeds.extend(selected)

    wobble_seen: set[tuple[str, int, int, str, str]] = set()
    wobble_variants_evaluated = 0
    for seed in wobble_seeds:
        left_arm, right_arm = seed["arm_length_left"], seed["arm_length_right"]
        left = target_unchanged[site - left_arm:site]
        right = target_unchanged[site + 2:site + right_arm + 2]
        wobble_sites = [(side, i) for side, flank in (("L", left), ("R", right))
                        for i, base in enumerate(flank) if base in PAIR_WOBBLE]
        for wobble_site in wobble_sites:
            lg, rg, count = _guide_pair_for_arms(left, right, {wobble_site})
            key = (seed["scaffold"], left_arm, right_arm, lg, rg)
            if key in wobble_seen:
                continue
            wobble_seen.add(key)
            candidate = _evaluate_candidate(RNA, target_unchanged, site, seed["scaffold"],
                                            (left_arm, right_arm), lg, rg, count, fmt, target_fold)
            results.append(candidate)
            wobble_variants_evaluated += 1

    results.sort(key=lambda c: (not c["usable_by_screen"], c["rank_score_lower_is_better"],
                                c["scaffold"], c["arm_length_left"], c["arm_length_right"]))
    limit = int(payload.get("top", 30))
    return {
        "input_length": len(original),
        "input_alphabet": fmt,
        "target_position_1based": position,
        "coding_start_1based": coding_start,
        "sequence_region": region,
        "target_sequence_original": original,
        "target_sequence_rna_before": original_rna,
        "target_sequence_rna_unchanged": target_unchanged,
        "target_variants_tested": len(variants),
        "variant_policy": "靶 DNA/RNA 完全锁定，不自动进行位点替换、局部优化或同义突变；只改变 snoRNA 中图示 TARGET guide 插槽。",
        "usability_rule": {
            "hard_screen": "guide-open MFE 至少形成指定数量的发夹环；天然折叠中每个 guide pocket 的预期配对比例不超过上限；天然 MFE 保留至少 90% 的 guide-open 固定骨架配对",
            "hairpin_loops_min": 2,
            "guide_pocket_expected_paired_fraction_max": 0.50,
            "scaffold_fixed_pair_retention_min": 0.90,
            "guide_pocket_accessibility_metric": "ViennaRNA bpp marginal expected paired-base count; rank by mean paired fraction across pockets",
            "pocket_guide_edge_probability_role": "secondary soft ranking only; no hard cutoff",
            "wobble_search": f"{search_mode} 模式：每个骨架取 {wobble_seeds_per_scaffold} 个不同臂长组合做单个 G:U 结构补救比较；G:U 带惩罚而不作硬性末位排序。",
        },
        "search_summary": {
            "mode": search_mode,
            "asymmetric_exact_candidates_evaluated": len(exact_results),
            "wobble_seed_candidates": len(wobble_seeds),
            "wobble_variants_evaluated": wobble_variants_evaluated,
            "left_arm_lengths": [min_arm, max_arm],
            "right_arm_lengths": [min_arm, max_arm],
        },
        "candidate_count": len(results),
        "usable_candidate_count": sum(c["usable_by_screen"] for c in results),
        "candidates": results[:max(1, min(limit, 100))],
    }




