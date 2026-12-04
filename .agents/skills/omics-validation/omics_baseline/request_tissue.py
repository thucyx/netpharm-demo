"""Ground a conversation's tissue filter in the supplied original user message."""
import re

# The query engines use "skin" as the catalog value. Other user tissues may
# be absent from the catalog and must still be passed through to selection.
SKIN = ("皮肤", "皮损", "skin", "UBERON:0000014")
GINGIVA = ("牙龈", "gingiva", "gingival")


UNRESTRICTED = re.compile(
    r"(?:不限(?:定)?|不限制|不指定|不区分|不筛选|不限定)(?:具体)?组织|(?:任何|所有)组织(?:均可|都可以|都行)"
    r"|\b(?:any tissue|all tissues|no tissue (?:restriction|filter))\b", re.IGNORECASE)
NEGATED = re.compile(
    r"(?:不要|不想|不需要|不|排除)(?:只)?(?:按|查|看|选|限定|限制|筛选|指定)?(?:在|为|成)?[“‘\s]*$"
    r"|\b(?:exclude|excluding|except|without|not)(?:\s+the)?\s+$", re.IGNORECASE)


def literal_match(question, term):
    pattern = re.escape(term)
    if term.isascii():
        pattern = r"(?<![A-Za-z0-9_])" + pattern + r"(?![A-Za-z0-9_])"
    for match in re.finditer(pattern, question, re.IGNORECASE):
        if not NEGATED.search(question[:match.start()]):
            return match
    return None


def verify_tissue(question, query):
    """Validate the final merged input before consulting any study catalog."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("请用 --question 提供用户原话。")
    tissue = query.get("tissue")
    context = {"question": question, "tissue_quote": None, "effective_tissue": None}
    if tissue is None:
        return context
    if not isinstance(tissue, str) or not tissue.strip():
        raise ValueError("tissue 必须是非空组织名。")
    if UNRESTRICTED.search(question):
        raise ValueError("原话明确不限制组织，但输入附带了组织筛选。请确认条件，勿带入默认组织。")
    tissue = tissue.strip()
    aliases = (tissue,)
    normalized = tissue
    for terms, value in ((SKIN, "skin"), (GINGIVA, "gingiva")):
        if tissue.casefold() in {term.casefold() for term in terms}:
            aliases, normalized = terms, value
            break
    for term in aliases:
        match = literal_match(question, term)
        if match:
            context.update(tissue_quote=match.group(), effective_tissue=normalized)
            query["tissue"] = normalized
            return context
    raise ValueError(f"组织条件“{tissue}”在用户原话中没有可用的肯定表述，已停止查询。"
                     "请保留原话；未指定组织时去掉 tissue 后重试，已指定则使用原文组织名。")
