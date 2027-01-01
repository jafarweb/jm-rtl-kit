# JM RTL Kit

[![Tests](https://github.com/jafarweb/jm-rtl-kit/actions/workflows/test.yml/badge.svg)](https://github.com/jafarweb/jm-rtl-kit/actions/workflows/test.yml) · [Versioned downloads](https://github.com/jafarweb/jm-rtl-kit/releases)

Local, dependency-free review hints for right-to-left (RTL) websites. Designed for developers building Arabic, Persian, Hebrew and other bidirectional interfaces. Audit editable HTML and CSS source before visual testing, with actionable line numbers. No website requests, rendered-page inspection, or automatic rewrites.

**Status:** experimental. The latest versioned Python release is v0.2.0; main also includes unreleased improvements. Findings are hints, not proof of a bug.

## Try in your browser

[Open the public JM RTL Kit demo](https://jm-rtl-kit.sassyjellyfish32.chatgpt.site/) to paste or load a single HTML/CSS file, review line numbers, and export JSON without uploading source. The browser edition is an independent JavaScript port, with an overview and local setup in [web/README.md](web/README.md). Directory scanning is Python-only.

## Quick start

Python 3.10+ is required. From the project directory:

```sh
python -m jm_rtl_kit examples/page.html examples/style.css
python -m jm_rtl_kit examples/page.html examples/style.css --json
python -m jm_rtl_kit examples/style.css --fail-on-findings
python -m jm_rtl_kit examples --recursive --json
```

Install locally (optional): `python -m pip install .` then run `jm-rtl-kit`.

The example intentionally reports four review hints: missing RTL direction for an Arabic root, two physical CSS properties, and a physical text alignment value.

## Scan a project directory

Use `--recursive` with one or more directories and/or explicit files. The scan discovers supported source files in deterministic order, skips hidden paths, symbolic links, and common dependency/build directories (`node_modules`, `dist`, `build`, `vendor`, `venv`, `__pycache__`), and deduplicates repeated paths. Explicit files must be regular files. The limits are 250 distinct files, 20,000 directory entries, 1 MiB per file, and 16 MiB total file bytes read and 10,000 reported findings per invocation. An empty directory or exceeded budget produces an error and exit status 2, even when some files were successfully checked. Files inside directories explicitly supplied by the user are scanned even when the root directory itself has a normally skipped name. Only scan trusted local project directories.

For continuous integration, see the [GitHub Actions example](examples/ci/README.md).

## Checks

- HTML: an explicit document root whose declared language/script is likely RTL, but whose direction is absent or explicitly LTR; invalid explicit root direction.
- CSS: selected physical-side properties (margin, padding, border, position, corner and scroll offsets) and left/right values of text-align, float and clear. Suggested alternatives assume horizontal writing mode and a layout intended to follow reading direction.
- CSS: asymmetric four-value shorthands such as `padding: 0 1rem 0 2rem` (margin, padding, inset, scroll-margin/padding, border-width/style/color). Review logical block/inline equivalents if the sides should follow reading direction. Symmetric and shorter shorthands are skipped; tokens are compared textually, not by computed equivalence. Dynamic substitutions (var/env/attr) and masked strings or escapes are skipped.
- The same checks apply to HTML `<style>` blocks with an omitted or empty `type` or with `type="text/css"` (ASCII case-insensitive). Findings use the HTML line numbers, including in fragments.
- Python also checks declarations in the first `style` attribute on each element. All hints for that attribute use the line where the opening tag starts, even if the tag or value spans several lines.
- Files: supports local UTF-8 HTML/HTM and CSS (up to 1 MiB each); JSON includes rule, line, explanation and suggestion. Paths and file content are not sent anywhere.

Default exit status is 0 even with hints. With `--fail-on-findings`, status 1 means hints were found. Status 2 means at least one input couldn't be processed (or CLI misuse). Errors do not hide results for other valid files already processed; a global scan limit stops discovery, reading, or reporting; any partial report is marked by an error.

## Limits

The browser edition skips inline `style` attributes. Both editions use source heuristics. They do not load linked CSS, compute cascades, evaluate script/templates, parse CSS escapes or custom-property brace blocks fully, determine whether physical sides are intentional, or validate complete BCP 47 language tags. HTML fragments have no root-level checks. Explicit `dir="auto"` is respected but not validated. Results can miss real issues or flag intentional physical positioning. Review in both RTL and LTR at mobile and desktop widths; use real assistive technology for accessibility checks.

## Development

```sh
python -m unittest discover -s tests -v
node --test web/tests/*.test.mjs
```

See [Arabic guide](README.ar.md) and [contribution guide](CONTRIBUTING.md). MIT license.
