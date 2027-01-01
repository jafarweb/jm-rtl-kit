import unittest
from jm_rtl_kit import audit_html, audit_css


class HtmlTests(unittest.TestCase):
    def test_arabic_missing_direction(self):
        f = audit_html('<!doctype html>\n<html lang="ar-IQ">')
        self.assertEqual([(x.rule, x.line) for x in f], [("html-rtl-dir", 2)])

    def test_other_rtl_languages(self):
        for lang in ["fa", "he", "ur", "ckb", "az-Arab"]:
            with self.subTest(lang=lang):
                self.assertEqual(len(audit_html(f'<html lang="{lang}" dir="ltr">')), 1)

    def test_explicit_direction(self):
        for direction in ["rtl", "auto", "RTL"]:
            self.assertEqual(audit_html(f'<html lang="ar" dir="{direction}">'), [])

    def test_invalid(self):
        self.assertEqual(audit_html('<html dir="nonsense">')[0].rule, "html-invalid-dir")
        self.assertEqual(audit_html('<html dir>')[0].rule, "html-invalid-dir")

    def test_duplicate_root_attributes_keep_first_occurrence(self):
        cases = [
            ('<html lang=ar dir=ltr DIR=rtl>', ["html-rtl-dir"]),
            ('<html lang=en LANG=ar>', []),
            ('<html LANG=ar lang=en>', ["html-rtl-dir"]),
            ('<html dir=rtl DIR=bad>', []),
            ('<html dir=bad DIR=rtl>', ["html-invalid-dir"]),
            ('<html lang=ar dir DIR=rtl>', ["html-invalid-dir"]),
            ('<html lang=ar dir="" DIR=rtl>', ["html-invalid-dir"]),
        ]
        for markup, expected in cases:
            with self.subTest(markup=markup):
                self.assertEqual([f.rule for f in audit_html(markup)], expected)

    def test_latin_script(self):
        self.assertEqual(audit_html('<html lang="ar-Latn">'), [])
        self.assertEqual(audit_html('<html lang="en">'), [])
        self.assertEqual(len(audit_html('<html lang="ar-x-Latn">')), 1)

    def test_fragment_comment_and_script(self):
        self.assertEqual(audit_html('<p lang="ar">x</p>'), [])
        self.assertEqual(audit_html('<!-- <html lang="ar"> --><script>const x="<html lang=ar>"</script>'), [])

    def test_style_findings_keep_document_lines_and_root_check(self):
        source = ('<html lang="ar">\n<style\n media="screen">.card {\n'
                  '  margin-left: 1rem;\n  text-align: right;\n}</style>\n</html>')
        findings = audit_html(source)
        self.assertEqual([(f.rule, f.line) for f in findings], [
            ("html-rtl-dir", 1),
            ("css-physical-property", 4),
            ("css-physical-value", 5),
        ])
        self.assertIn("margin-inline-start", findings[1].suggestion)
        self.assertIn("text-align: end", findings[2].suggestion)

    def test_multiple_style_blocks_in_a_fragment(self):
        source = ('<style>.one { right: 0 }</style>\n'
                  '<p>Example</p>\n'
                  '<STYLE>\n.two { /* left: 1px */ float: left }\n</STYLE>')
        self.assertEqual([(f.rule, f.line) for f in audit_html(source)], [
            ("css-physical-property", 1), ("css-physical-value", 4),
        ])

    def test_real_style_attributes_and_blocks_follow_source_order(self):
        source = ('<!-- <style>a { left: 0 }</style> -->\n'
                  '<script>const s = "<style>a { right: 0 }</style>";</script>\n'
                  '<p style="margin-left: 1px">Example</p>\n'
                  '<style>a { padding-right: 1rem }</style>')
        self.assertEqual([(f.rule, f.line) for f in audit_html(source)], [
            ("css-physical-property", 3), ("css-physical-property", 4),
        ])

    def test_inline_style_suggestions(self):
        findings = audit_html('<div style="margin-left:1rem; text-align:right">Example</div>')
        self.assertEqual([(f.rule, f.line) for f in findings], [
            ("css-physical-property", 1), ("css-physical-value", 1),
        ])
        self.assertIn("margin-inline-start", findings[0].suggestion)
        self.assertIn("text-align: end", findings[1].suggestion)

    def test_inline_styles_use_opening_element_lines(self):
        source = ('<html lang="ar" style="right:0">\n<div\n'
                  '  STYLE="text-align:left;\n margin:0 1px 0 2px">Example</div>\n'
                  '<br style="float:right" />\n<p style=left:1em>')
        self.assertEqual([(f.rule, f.line) for f in audit_html(source)], [
            ("html-rtl-dir", 1), ("css-physical-property", 1),
            ("css-physical-value", 2), ("css-physical-shorthand", 2),
            ("css-physical-value", 5), ("css-physical-property", 6),
        ])

    def test_first_inline_style_wins_even_if_empty(self):
        for first in ('style', 'STYLE=""', 'style="margin-inline-start:1px; text-align:end"'):
            with self.subTest(first=first):
                self.assertEqual(audit_html(f'<p {first} style="right:0">'), [])
        finding, = audit_html('<p STYLE="float:left" style="right:0">')
        self.assertIn("float: inline-start", finding.suggestion)

    def test_inline_css_delimiters_and_lookalikes(self):
        source = ('<p style="/* left:0 */ content:&quot;}; right:0; {&quot;; '
                  'background:url(data:image/png;base64,abc); text-align:&quot;right&quot;; '
                  'padding-left:calc(1em + 2px)">')
        finding, = audit_html(source)
        self.assertIn("padding-inline-start", finding.suggestion)

    def test_style_attribute_lookalikes_are_ignored(self):
        example = '<p style="left:0">'
        for tag in ("script", "textarea", "title", "xmp", "iframe", "noembed", "noframes"):
            with self.subTest(tag=tag):
                self.assertEqual(audit_html(f'<{tag}>{example}</{tag}>'), [])
        self.assertEqual(audit_html(f'<!-- {example} --><div data-style="left:0">'), [])
        self.assertEqual(audit_html('<code>&lt;p style="left:0"&gt;</code>'), [])

    def test_style_type_selects_css_only(self):
        for attribute in ('', ' type', ' type=""', ' type="text/css"', ' TYPE="Text/CsS"'):
            with self.subTest(attribute=attribute):
                findings = audit_html(f'<style{attribute}>.x {{ left: 0 }}</style>')
                self.assertEqual([(f.rule, f.line) for f in findings], [("css-physical-property", 1)])

        for value in ("text/plain", "text/css; charset=utf-8", "text/cſs"):
            with self.subTest(value=value):
                source = (f'<style type="{value}">.x {{ left: 0 }}</style>\n'
                          '<style>.y { float: right }</style>')
                self.assertEqual([(f.rule, f.line) for f in audit_html(source)], [("css-physical-value", 2)])

    def test_style_with_logical_css(self):
        for direction in ("rtl", "ltr"):
            with self.subTest(direction=direction):
                self.assertEqual(audit_html(
                    f'<html dir="{direction}"><style>a {{ margin-inline-start: 1em; '
                    'text-align: end }</style></html>'), [])


class CssTests(unittest.TestCase):
    def test_properties_and_lines(self):
        findings = audit_css('a {\n margin-left: 1rem;\n padding-right: 1rem;\n border-top-right-radius: 4px }')
        self.assertEqual([f.line for f in findings], [2, 3, 4])
        self.assertIn("margin-inline-start", findings[0].suggestion)
        self.assertIn("border-start-end-radius", findings[2].suggestion)

    def test_values(self):
        findings = audit_css('a {text-align: LEFT !important; float:right; clear:left}')
        self.assertEqual([f.rule for f in findings], ["css-physical-value"] * 3)
        self.assertIn("float: inline-end", findings[1].suggestion)

    def test_logical_properties(self):
        self.assertEqual(audit_css('a {margin-inline-start: 0; text-align: start; inset-inline-end: 0}'), [])

    def test_comments_and_strings(self):
        css = 'a { /* margin-left: 5px; */ content: "left:0; right:0}"; text-align: "left"; margin-right:1px}'
        self.assertEqual(len(audit_css(css)), 1)

    def test_nested_at_rule_and_values_with_delimiters(self):
        css = '@media (width > 500px) { a { background: url("x;{}.png"); margin-left: calc(2px + 1%); } }'
        self.assertEqual(len(audit_css(css)), 1)

    def test_supports_and_pseudo_selectors(self):
        css = '@supports (left: 0) { a { left:hover {color:red;} inset-inline-start: 0; } }'
        self.assertEqual(audit_css(css), [])

    def test_case_and_comment_spacing(self):
        findings = audit_css('a {\n /* note */\n MARGIN-LEFT /* c */ : 0; }')
        self.assertEqual(findings[0].line, 3)

    def test_escaped_delimiters(self):
        self.assertEqual(len(audit_css(r'a { content: "escaped \"; left:1"; right: 0; }')), 1)

    def test_asymmetric_shorthands(self):
        cases = {
            "margin": "margin-block / margin-inline",
            "padding": "padding-block / padding-inline",
            "inset": "inset-block / inset-inline",
            "scroll-margin": "scroll-margin-block / scroll-margin-inline",
            "scroll-padding": "scroll-padding-block / scroll-padding-inline",
            "border-width": "border-block-width / border-inline-width",
            "border-style": "border-block-style / border-inline-style",
            "border-color": "border-block-color / border-inline-color",
        }
        for prop, suggestion in cases.items():
            with self.subTest(prop=prop):
                values = {"border-style": "solid dashed none dotted",
                          "border-color": "red blue green purple"}.get(prop, "1px 2px 3px 4px")
                f, = audit_css(f"a {{\n {prop}: {values}; }}")
                self.assertEqual((f.rule, f.line), ("css-physical-shorthand", 2))
                self.assertIn(suggestion, f.suggestion)

    def test_shorthand_functions_comments_and_important(self):
        f, = audit_css("a {\n MARGIN: 0 calc(1px + 2%) /* note */ 0 min(3px, 4%) ! IMPORTANT;}")
        self.assertEqual((f.rule, f.line), ("css-physical-shorthand", 2))
        f, = audit_css("a {border-color: red rgb(1, 2, 3) red rgb(4, 5, 6)}")
        self.assertEqual(f.rule, "css-physical-shorthand")

    def test_shorthand_symmetric_or_ambiguous_values(self):
        for value in ("0", "0 1px", "0 1px 2px", "0 1px 2px 1px",
                      "0 calc(1px + 2%) 0 calc(1px + 2%)",
                      "0 1px 2px 3px 4px", "var(--values) 1px 2px 3px",
                      "0 env(foo) 2px 3px", "0 attr(data-x px) 2px 3px",
                      "0 1px 2px 3px / 4px", '0 "1px" 2px 3px',
                      r"0 1px 2px \33px", "0 calc(1px] 2px 3px"):
            with self.subTest(value=value):
                self.assertEqual(audit_css(f"a {{margin: {value};}}"), [])
        self.assertEqual(audit_css("a { margin-inline: 1px 2px; border-radius: 0 1px 2px 3px }"), [])

    def test_shorthand_embedded_line(self):
        f, = audit_html("<style>\n a {\n padding: 1px 2px 3px 4px;\n }\n</style>")
        self.assertEqual((f.rule, f.line), ("css-physical-shorthand", 3))

    def test_separate_files(self):
        self.assertEqual(audit_css('left:1; right:2'), [])
        self.assertEqual(audit_css('/* no closing comment'), [])


if __name__ == "__main__":
    unittest.main()
