"""Conservative source checks; findings are review hints, not conformance errors."""
from dataclasses import dataclass, replace
from html.parser import HTMLParser
import re


@dataclass(frozen=True)
class Finding:
    rule: str
    line: int
    message: str
    suggestion: str


# These replacements assume horizontal writing mode and intended inline direction.
PHYSICAL = {
    "left": "inset-inline-start",
    "right": "inset-inline-end",
    "margin-left": "margin-inline-start",
    "margin-right": "margin-inline-end",
    "padding-left": "padding-inline-start",
    "padding-right": "padding-inline-end",
    "border-left": "border-inline-start",
    "border-right": "border-inline-end",
    "border-top-left-radius": "border-start-start-radius",
    "border-top-right-radius": "border-start-end-radius",
    "border-bottom-left-radius": "border-end-start-radius",
    "border-bottom-right-radius": "border-end-end-radius",
    "scroll-margin-left": "scroll-margin-inline-start",
    "scroll-margin-right": "scroll-margin-inline-end",
    "scroll-padding-left": "scroll-padding-inline-start",
    "scroll-padding-right": "scroll-padding-inline-end",
}
for side, logical in (("left", "start"), ("right", "end")):
    for part in ("color", "style", "width"):
        PHYSICAL[f"border-{side}-{part}"] = f"border-inline-{logical}-{part}"


RTL_LANGS = {"ar", "fa", "he", "iw", "ur", "ps", "dv", "yi", "ug", "sd", "ckb"}
RTL_SCRIPTS = {"arab", "hebr", "thaa", "nkoo", "adlm", "syrc", "samr", "mand"}
LTR_SCRIPTS = {"latn", "cyrl", "grek", "deva"}


def _expected_rtl(lang: str) -> bool:
    parts = lang.lower().split("-")
    # An explicit script in the BCP 47 script position overrides the
    # language-level heuristic. Do not inspect extensions or private use.
    script_index = 1
    if 2 <= len(parts[0]) <= 3:
        while (script_index <= 3 and script_index < len(parts)
               and len(parts[script_index]) == 3 and parts[script_index].isalpha()):
            script_index += 1
    script = parts[script_index] if script_index < len(parts) else ""
    if script in RTL_SCRIPTS:
        return True
    if script in LTR_SCRIPTS:
        return False
    return parts[0] in RTL_LANGS


class _DocumentParser(HTMLParser):
    # Older HTMLParser versions treat tag examples in these text containers
    # as markup. Only the opening tag can carry an actual style attribute.
    if not hasattr(HTMLParser, "RCDATA_CONTENT_ELEMENTS"):
        CDATA_CONTENT_ELEMENTS = HTMLParser.CDATA_CONTENT_ELEMENTS + (
            "textarea", "title", "xmp", "iframe", "noembed", "noframes",
        )

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = None
        self.in_style = False
        self.style_findings = []

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        # HTML keeps the first occurrence, even when it has no value.
        attributes = {}
        for name, value in attrs:
            attributes.setdefault(name, value)
        if tag == "html" and self.root is None:
            self.root = (line, attributes)
        elif tag == "style":
            style_type = attributes.get("type")
            self.in_style = not style_type or (style_type.isascii() and style_type.lower() == "text/css")

        if inline := attributes.get("style"):
            # Treat the declaration list as a CSS block. HTMLParser decodes
            # character references, so anchor every hint to the opening tag.
            self.style_findings.extend(replace(f, line=line) for f in audit_css("{" + inline + "}"))

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False

    def handle_data(self, data):
        if self.in_style:
            # The CSS starts after the opening tag, which may itself span lines.
            offset = self.getpos()[0] - 1
            self.style_findings.extend(replace(f, line=f.line + offset) for f in audit_css(data))


def audit_html(source: str) -> list[Finding]:
    """Review the explicit root, style blocks and inline styles, including in HTML fragments."""
    parser = _DocumentParser()
    parser.feed(source)
    parser.close()
    if parser.root is None:
        return parser.style_findings
    line, attrs = parser.root
    lang = (attrs.get("lang") or "").strip()
    direction = (attrs.get("dir") or "").strip().lower()
    findings = []
    if "dir" in attrs and direction not in ("ltr", "rtl", "auto"):
        findings.append(Finding("html-invalid-dir", line, "Invalid or empty html dir attribute.",
                                'Use dir="rtl", dir="ltr", or dir="auto" as appropriate.'))
    elif lang and _expected_rtl(lang) and direction in ("", "ltr"):
        findings.append(Finding("html-rtl-dir", line,
                                f"Document language {lang!r} is likely RTL, but dir is not rtl/auto.",
                                'Review whether the root should use dir="rtl".'))
    return findings + parser.style_findings


def _segments(source: str):
    """Yield top-level declaration candidates within braces.

    Skip comments, strings, escaped characters and parenthesized/bracketed
    content while identifying delimiters. Mask comments/strings for matching.
    This is not a full CSS grammar (e.g. custom-property blocks).
    """
    buf = []
    depth = groups = 0
    start_line = line = 1
    i = 0
    while i < len(source):
        ch = source[i]
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            end = len(source) if end == -1 else end + 2
            chunk = source[i:end]
            buf.append("".join("\n" if c == "\n" else " " for c in chunk))
            line += chunk.count("\n")
            i = end
            continue
        if ch in ('"', "'"):
            quote = ch
            end = i + 1
            while end < len(source):
                if source[end] == "\\":
                    end = min(len(source), end + 2)
                    continue
                if source[end] == quote:
                    end += 1
                    break
                end += 1
            chunk = source[i:end]
            # Keep a non-whitespace marker so a string value is not mistaken
            # for a bare directional keyword.
            buf.append("".join("\n" if c == "\n" else "~" for c in chunk))
            line += chunk.count("\n")
            i = end
            continue
        if ch == "\\":
            chunk = source[i:i+2]
            buf.append("".join("\n" if c == "\n" else "~" for c in chunk))
            line += chunk.count("\n")
            i += len(chunk)
            continue
        if ch in "([":
            groups += 1
        elif ch in ")]":
            groups = max(0, groups - 1)
        if groups == 0 and ch in "{};":
            if depth and ch != "{":
                yield start_line, "".join(buf)
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth = max(0, depth - 1)
            buf = []
            start_line = line
        else:
            buf.append(ch)
        if ch == "\n":
            line += 1
        i += 1


_DECL = re.compile(r"^\s*([a-zA-Z-]+)\s*:\s*(.*?)\s*$", re.S)
_VALUE = re.compile(r"^(left|right)\s*(?:!\s*important)?$", re.I)


# Four-value shorthands are ordered top, right, bottom, left.
SHORTHANDS = {name: f"{name}-block / {name}-inline"
              for name in ("margin", "padding", "inset", "scroll-margin", "scroll-padding")}
SHORTHANDS.update({f"border-{part}": f"border-block-{part} / border-inline-{part}"
                   for part in ("width", "style", "color")})
_CSS_SPACE = " \t\n\r\f"
_IMPORTANT = re.compile(r"[ \t\n\r\f]*![ \t\n\r\f]*important[ \t\n\r\f]*$", re.I)
_DYNAMIC = re.compile(r"\b(?:var|env|attr)[ \t\n\r\f]*\(", re.I)


def _asymmetric_shorthand(value: str) -> bool:
    """Compare explicit right/left tokens, without resolving CSS expressions."""
    value = _IMPORTANT.sub("", value).strip(_CSS_SPACE)
    # Masked strings/escapes and substitutions may obscure the token count.
    if "~" in value or _DYNAMIC.search(value):
        return False
    tokens = []
    stack = []
    start = 0
    for i, ch in enumerate(value):
        if ch in "([":
            stack.append(")" if ch == "(" else "]")
        elif ch in ")]":
            if not stack or stack.pop() != ch:
                return False
        elif not stack:
            if ch in ",/!":
                return False
            if ch in _CSS_SPACE:
                if start < i:
                    tokens.append(value[start:i])
                start = i + 1
                if len(tokens) >= 4:
                    return False
    if stack:
        return False
    if start < len(value):
        tokens.append(value[start:])
    return len(tokens) == 4 and tokens[1] != tokens[3]


def audit_css(source: str) -> list[Finding]:
    """Find physical CSS sides worth reviewing for horizontal RTL layouts."""
    findings = []
    for start, segment in _segments(source):
        match = _DECL.match(segment)
        if not match:
            continue
        prop = match[1].lower()
        value = match[2]
        line = start + segment[:match.start(1)].count("\n")
        if prop in PHYSICAL:
            findings.append(Finding("css-physical-property", line,
                                    f"{prop} uses a physical side.",
                                    f"If it follows reading direction, consider {PHYSICAL[prop]}."))
        elif prop in SHORTHANDS and _asymmetric_shorthand(value):
            findings.append(Finding("css-physical-shorthand", line,
                                    f"{prop} shorthand has different right and left values.",
                                    f"If it follows reading direction, consider {SHORTHANDS[prop]}."))
        elif prop in ("text-align", "float", "clear") and (m := _VALUE.fullmatch(value)):
            side = m[1].lower()
            logical = "start" if side == "left" else "end"
            if prop in ("float", "clear"):
                logical = "inline-" + logical
            findings.append(Finding("css-physical-value", line,
                                    f"{prop}: {side} uses a physical side.",
                                    f"If it follows reading direction, consider {prop}: {logical}."))
    return findings
