# JM RTL Kit – browser edition

Browser-local, dependency-free review of selected HTML/CSS direction and physical-side issues. Public demo: https://jm-rtl-kit.sassyjellyfish32.chatgpt.site/

The browser edition includes the embedded CSS review concept contributed by @4onv in [PR #2](https://github.com/jafarweb/jm-rtl-kit/pull/2), implemented separately in JavaScript. It accepts one pasted or uploaded UTF-8 HTML/CSS source up to 1 MiB and limits reports to 1,000 hints (marking truncation). English and Arabic UI; all input is treated as plain text.

The browser checks asymmetric four-value physical shorthands for margin, padding, inset, scroll-margin/padding and border-width/style/color. The comparison is textual, not computed; symmetric or shorter shorthands and dynamic substitutions or masked values are skipped.

This is a lightweight source heuristic, not a complete HTML/CSS parser or compliance check. It inspects supported closed style elements but not inline style attributes, linked stylesheets, scripts, rendered layout, project directories, the cascade or full CSS grammar. It makes no network requests about submitted source and does not rewrite or execute it. Use the Python CLI to check inline style attributes or scan directories.

## Local development

From this directory:

```sh
python -m http.server 8000 --directory dist
node --test tests/*.test.mjs
```

Open http://localhost:8000 in a browser. Node.js 20+ is recommended for tests. Use synthetic examples, run tests, and report genuine issues in the [main repository](https://github.com/jafarweb/jm-rtl-kit).
