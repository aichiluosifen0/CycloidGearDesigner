"""Streamlit-free catalog for dynamic messages, warnings, errors and study labels."""

import re


TEXT_TRANSLATIONS = {
    # Computation modes
    "Δ=1 标准包络": ("Δ=1 标准包络", "Δ=1 analytical envelope"),
    # Design warnings raised by the UI layer (Chinese source)
    "K1 ≥ 1，不满足常规短幅内侧支条件": (
        "K1 ≥ 1，不满足常规短幅内侧支条件",
        "K1 ≥ 1 violates the conventional short-amplitude inner-branch condition",
    ),
    "S/h 检查未通过，齿廓可能奇异": (
        "S/h 检查未通过，齿廓可能奇异",
        "S/h check failed; the profile may be singular",
    ),
    # general_profile warnings (English source)
    "phase-envelope density did not reach radial convergence": (
        "相位包络密度未达到径向收敛",
        "phase-envelope density did not reach radial convergence",
    ),
    # adaptive_case warnings (English source)
    "profile closure check failed": ("齿廓闭合检查未通过", "profile closure check failed"),
    "profile has self intersections": ("齿廓存在自交", "profile has self intersections"),
    "profile sampling did not converge": ("齿廓采样未收敛", "profile sampling did not converge"),
    "profile is not offset-regular": ("齿廓非移距正则", "profile is not offset-regular"),
    # Verification classifications
    "indeterminate_resolution": ("分辨率不足，结论不确定", "Indeterminate Resolution"),
    "invalid_profile": ("齿廓无效", "Invalid Profile"),
    "interference": ("干涉", "Interference"),
    "inconclusive": ("结论不确定", "Inconclusive"),
    "clear": ("无干涉", "Clear"),
    "contact": ("接触", "Contact"),
    # Reverse design result warnings (Chinese source)
    "反向设计是欠约束问题，结果不是唯一解。": (
        "反向设计是欠约束问题，结果不是唯一解。",
        "Reverse design is an underconstrained problem; the result is not unique.",
    ),
    "候选外径按 Rp+e-rp 的解析近似确定尺寸，再按实际轮廓筛选。": (
        "候选外径按 Rp+e-rp 的解析近似确定尺寸，再按实际轮廓筛选。",
        "Candidate outer diameter is sized with the Rp+e-rp analytical approximation and then filtered by the actual profile.",
    ),
    "额定转矩、接触强度、轴承寿命和制造公差未参与推荐。": (
        "额定转矩、接触强度、轴承寿命和制造公差未参与推荐。",
        "Rated torque, contact strength, bearing life and manufacturing tolerances do not participate in the recommendation.",
    ),
    "没有满足齿数范围、齿数差和传动比容差的候选。": (
        "没有满足齿数范围、齿数差和传动比容差的候选。",
        "No candidate satisfies the tooth count range, tooth count difference and ratio tolerance.",
    ),
    # Reverse design candidate warnings (Chinese source)
    "S/h 正则性初检未通过": ("S/h 正则性初检未通过", "S/h regularity pre-check failed"),
    "一般齿廓密度未收敛": ("一般齿廓密度未收敛", "General profile density did not converge"),
    "齿廓存在自交": ("齿廓存在自交", "Profile has self-intersections"),
    "实际外径超过约束": ("实际外径超过约束", "Actual outer diameter exceeds the constraint"),
    # Study report labels
    "Target chord error": ("目标弦高误差", "Target chord error"),
    "Poses": ("姿态数", "Poses"),
    "Contact tolerance": ("接触容差", "Contact tolerance"),
}

STUDY_COLUMN_LABELS = {
    "case": ("算例", "Case"),
    "Zp": ("Zp", "Zp"),
    "Zc": ("Zc", "Zc"),
    "delta": ("齿数差", "delta"),
    "ratio": ("传动比", "Ratio"),
    "Rp_mm": ("Rp / mm", "Rp / mm"),
    "rp_mm": ("rp / mm", "rp / mm"),
    "e_mm": ("e / mm", "e / mm"),
    "normal_offset_mm": ("等距修形量 / mm", "Normal Offset / mm"),
    "radial_shift_mm": ("径向移距 / mm", "Radial Shift / mm"),
    "outer_diameter_mm": ("外径 / mm", "Outer Diameter / mm"),
    "min_radius_mm": ("最小半径 / mm", "Minimum Radius / mm"),
    "K1": ("K1", "K1"),
    "points": ("点数", "Points"),
    "measured_chord_error_mm": ("实测弦高误差 / mm", "Measured Chord Error / mm"),
    "sampling_converged": ("采样收敛", "Sampling Converged"),
    "closure_passes": ("闭合通过", "Closure Passes"),
    "self_intersections": ("自交数", "Self-intersections"),
    "offset_regular": ("移距正则", "Offset Regular"),
    "min_gap_mm": ("最小间隙 / mm", "Minimum Gap / mm"),
    "max_gap_mm": ("最大间隙 / mm", "Maximum Gap / mm"),
    "detection_resolution_mm": ("检测分辨率 / mm", "Detection Resolution / mm"),
    "classification": ("分类", "Classification"),
    "error": ("错误", "Error"),
}

_NAME = r"(?P<name>[A-Za-z_][A-Za-z0-9_]*)"

_TEXT_PATTERNS = (
    (
        re.compile(r"^Δ=(?P<delta>\S+) 一般齿廓（实验）$"),
        "Δ={delta} 一般齿廓（实验）",
        "Δ={delta} general profile (experimental)",
    ),
    (
        re.compile(r"^offset singularity in branches: (?P<branches>.*)$"),
        "分支存在偏置奇异性：{branches}",
        "offset singularity in branches: {branches}",
    ),
    (
        re.compile(r"^(?P<count>\d+) 个区间达到最大递归深度$"),
        "{count} 个区间达到最大递归深度",
        "{count} intervals reached the maximum recursion depth",
    ),
    (
        re.compile(r"^(?P<count>\d+) 个区间达到最大段数限制$"),
        "{count} 个区间达到最大段数限制",
        "{count} intervals reached the maximum segment limit",
    ),
    (
        re.compile(r"^(?P<count>\d+) 个区间内 h 变号，齿廓可能非正则$"),
        "{count} 个区间内 h 变号，齿廓可能非正则",
        "{count} intervals have h sign changes; the profile may be non-regular",
    ),
)

_ERROR_TRANSLATIONS = {
    "Zp must be greater than Zc": "Zp 必须大于 Zc",
    "invalid project_id": "项目 ID 无效",
    "project name must be a non-empty string": "方案名称必须是非空字符串",
    "project name must not exceed 120 characters": "方案名称不能超过 120 个字符",
    "project_id must be a 32-character lowercase hex UUID": "project_id 必须是 32 位小写十六进制 UUID",
    "stored project id does not match filename": "存储的项目 ID 与文件名不一致",
    "project must be a DesignProject": "project 必须是 DesignProject",
    "tooth differences must be positive integers": "齿数差必须是正整数",
    "points must have a final dimension of 2": "points 的最后一维必须是 2",
    "points must have shape (N, 2)": "points 的形状必须是 (N, 2)",
    "points must be finite": "points 必须是有限数值",
    "profile points must have shape (N, 2)": "齿廓点形状必须是 (N, 2)",
    "profile points must be finite": "齿廓点必须是有限数值",
    "profile must contain matching phi and (N, 2) points": "齿廓必须包含匹配的 phi 与 (N, 2) 点",
    "profile phi values must be strictly increasing": "齿廓 phi 值必须严格递增",
    "pin_index is outside the pin range": "pin_index 超出针齿范围",
    "pin-center locus is singular: S must be positive": "针齿中心轨迹奇异：S 必须为正",
    "working-profile generation currently requires Zp - Zc == 1": "工作齿廓生成目前要求 Zp - Zc == 1",
    "parameters must be CycloidParameters": "parameters 必须是 CycloidParameters",
    "Delta=1 must use core.evaluate_profile": "Delta=1 必须使用 core.evaluate_profile",
    "phase-envelope reconstruction did not execute": "相位包络重建未执行",
    "candidate point budget exceeded; reduce bins_per_tooth/density": "候选点预算超限；请减小 bins_per_tooth 或采样密度",
}

_ERROR_PATTERNS = (
    (re.compile(rf"^{_NAME} must be an integer or None$"), "{name} 必须是整数或 None"),
    (re.compile(rf"^{_NAME} must be an integer$"), "{name} 必须是整数"),
    (re.compile(rf"^{_NAME} must be a real number or None$"), "{name} 必须是实数或 None"),
    (re.compile(rf"^{_NAME} must be a real number$"), "{name} 必须是实数"),
    (re.compile(rf"^{_NAME} must be a number$"), "{name} 必须是数字"),
    (re.compile(rf"^{_NAME} must be a JSON object$"), "{name} 必须是 JSON 对象"),
    (re.compile(rf"^{_NAME} must be a string or None$"), "{name} 必须是字符串或 None"),
    (re.compile(rf"^{_NAME} must be a string$"), "{name} 必须是字符串"),
    (re.compile(rf"^{_NAME} must be a non-empty tuple$"), "{name} 必须是非空元组"),
    (re.compile(rf"^{_NAME} must be an ISO-8601 timestamp$"), "{name} 必须是 ISO-8601 时间戳"),
    (
        re.compile(rf"^{_NAME} must be a timezone-aware UTC timestamp$"),
        "{name} 必须是带时区的 UTC 时间戳",
    ),
    (re.compile(rf"^{_NAME} must be finite and positive$"), "{name} 必须是有限正数"),
    (re.compile(rf"^{_NAME} must be finite and non-negative$"), "{name} 必须有限且非负"),
    (re.compile(rf"^{_NAME} must be finite$"), "{name} 必须是有限数值"),
    (re.compile(rf"^{_NAME} must be positive$"), "{name} 必须为正数"),
    (re.compile(rf"^{_NAME} must be non-negative$"), "{name} 不能为负数"),
    (re.compile(rf"^{_NAME} must be at least (?P<value>.+)$"), "{name} 至少为 {value}"),
    (
        re.compile(rf"^{_NAME} must be between (?P<low>.+?) and (?P<high>.+)$"),
        "{name} 必须在 {low} 与 {high} 之间",
    ),
    (
        re.compile(rf"^{_NAME} must be in \((?P<low>[^,]+), (?P<high>[^\]]+)\]$"),
        "{name} 必须落在区间 ({low}, {high}] 内",
    ),
    (re.compile(rf"^{_NAME} must exceed (?P<other>[A-Za-z_][A-Za-z0-9_]*)$"), "{name} 必须大于 {other}"),
    (re.compile(r"^at least (?P<count>\d+) profile points are required$"), "至少需要 {count} 个齿廓点"),
    (
        re.compile(r"^at least (?P<count>\d+) distinct consecutive points are required$"),
        "至少需要 {count} 个互不相同的相邻点",
    ),
    (re.compile(r"^at least (?P<count>\d+) points are required$"), "至少需要 {count} 个点"),
    (re.compile(r"^branch (?P<index>\d+) has a singular generating curve$"), "分支 {index} 的生成曲线奇异"),
    (re.compile(r"^branch (?P<index>\d+) produces a non-positive radius$"), "分支 {index} 产生了非正半径"),
    (
        re.compile(r"^(?P<count>\d+) angular phase bins are empty; increase density/bins$"),
        "{count} 个角度相位区间为空；请提高采样密度或区间数",
    ),
    (re.compile(r"^invalid JSON: (?P<name>.+)$"), "JSON 无效：{name}"),
    (re.compile(r"^unsupported schema_version: (?P<version>.+)$"), "不支持的 schema_version：{version}"),
)


def _localize_error_message(message, english: bool):
    if english:
        return None
    exact = _ERROR_TRANSLATIONS.get(message)
    if exact is not None:
        return exact
    for pattern, chinese in _ERROR_PATTERNS:
        match = pattern.match(message)
        if match:
            return chinese.format(**match.groupdict())
    return None


def localize_text(text, english: bool):
    if not isinstance(text, str) or not text:
        return text
    entry = TEXT_TRANSLATIONS.get(text)
    if entry is not None:
        return entry[1] if english else entry[0]
    for pattern, chinese, english_template in _TEXT_PATTERNS:
        match = pattern.match(text)
        if match:
            return (english_template if english else chinese).format(**match.groupdict())
    translated = _localize_error_message(text, english)
    return text if translated is None else translated


def localize_error(message, english: bool):
    return localize_text(message, english)


def study_column_label(column: str, english: bool):
    entry = STUDY_COLUMN_LABELS.get(column)
    if entry is None:
        return column
    return entry[1] if english else entry[0]
