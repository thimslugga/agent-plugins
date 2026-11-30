# Author a Quick Overview

Run the commands from the installed skill directory using Python 3.10 or later.
Use one fresh working directory per resource set. Keep it outside the skill
and choose a new delivery directory or name for each published revision.

## Extract and read the resources

For the worked example below, set the shell variables once:

```sh
work=$(mktemp -d)
kb="$work/method-lab.learnkb"
python3 scripts/extract.py examples/method-lab-synthetic.pdf --output-dir "$kb"
```

For other material, substitute the user's actual paths. Multiple file
arguments may share one knowledge base. Run `python3 scripts/extract.py --check`
to see available parsers. A PDF text layer can be read by Poppler's
`pdftotext`, PyPDF2, or another supported parser. If Python has no PDF
parser, an isolated alternative for the example is
`uv run --no-project --with PyPDF2==3.0.1 python scripts/extract.py examples/method-lab-synthetic.pdf --output-dir "$kb"`.
First use may download the parser. Use available OCR or visual
inspection for scans and figures. If a parser skips a file or loses page
boundaries, record the affected scope. Surface a gap if those pages cannot be
verified. Preserve original files.

Compare the input inventory with `source_manifest.json`, extractor warnings,
and the physical page or slide count. Inspect `material-security-report.json`.
Use `source_map.json` to locate each block in `full_text.txt` by its character
offsets. A block with an ID may still be empty. Read the passages supporting
each conclusion, including qualifications and conflicting evidence.

## Author the four JSON inputs

The files below are complete, mutually consistent examples for the bundled
PDF. For a new resource, write the study content in English and use IDs from
its own extraction. Set the page's `meta.language` and both method files'
`language` fields to `en`.

| File | What to write |
| --- | --- |
| [page.json](../examples/method-lab/page.json) | Set schema `4.3`, mode `overview`, depth `quick`, and a stable page ID. Write the overview, units, glossary, supported relationships, application rules, and self-check topics. Give each conclusion a locator. Include meaningful gaps in `hero.lede` so both HTML and Markdown show them. |
| [methods.json](../examples/method-lab/methods.json) | Record reusable methods with their prerequisites, limits, and exact source excerpts. Each source ID must contain its cited passage. For descriptive material, use `status: none`, an empty `methods` array, and a reason. |
| [methodology.json](../examples/method-lab/methodology.json) | Describe how the methods fit together. Label a proposed order as synthesis unless the source specifies it. If no overall procedure is supported, use `status: not-applicable`, `structure: none`, empty graph arrays, and explain each unit's role in `coverage`. |
| [quick-audit.json](../examples/method-lab/quick-audit.json) | Cover each mapped block exactly once in `structure` as `scanned` or `unreadable`. For each distinct displayed locator in the bound page, record a short verbatim excerpt, verified source IDs, and `checked: true` after reading the passage. In `limitations`, also identify any input or range that produced no block. |

Keep `learn-from-materials/…` schema strings intact. For PDFs, distinguish the
physical PDF page from any printed page number. For instance, the worked
example uses `method-lab-synthetic.pdf · Heading: Evidence chain · PDF p. 2`.
Preserve source titles and verbatim evidence in their original language. Give
reader exercises and inferred applications clear labels. Select quiz topics
from the material and check for original questions when a quiz is requested.

## Bind, verify, and publish

For the bundled PDF only, stage its reviewed example inputs:

```sh
cp examples/method-lab/page.json "$work/page.json"
cp examples/method-lab/methods.json examples/method-lab/methodology.json \
  examples/method-lab/quick-audit.json "$kb/"
```

For your own material, save the authored files in those locations. Keep the
audit aligned with the final bound page. Run each command after the previous
one succeeds:

```sh
python3 scripts/methods.py bind --library "$kb/methods.json" \
  --page "$work/page.json" --knowledge-base "$kb" --output "$work/bound.json"
python3 scripts/methodology.py bind --model "$kb/methodology.json" \
  --page "$work/bound.json" --knowledge-base "$kb" --output "$work/ready.json"
python3 scripts/prepare_quick.py "$work/ready.json" --knowledge-base "$kb"
python3 scripts/finalize.py "$work/ready.json" --knowledge-base "$kb" \
  --output-dir "$work/delivery" --name study-guide
```

A failed quote check means the excerpt was absent from the declared block.
Reread the extraction and correct the locator, quote, or claim. Line wrapping
can differ between PDF parsers. For an unsupported claim, remove it or label
the inference and cite the observations it uses. A passing check verifies
file consistency. The author still has to decide whether the evidence supports
the claim.

The finalizer writes the HTML, Markdown, method summary, knowledge base,
delivery manifest, and ZIP. For the PDF example, open **Guided content**,
choose **Unit 2**, and expand **Original sources**. Compare its distinction
between observation and explanation with physical PDF page 2 and the same
unit in Markdown. The page's quiz and deeper-study controls prepare prompts
for an agent. The HTML itself runs offline.

## Upstream and updates

The extractor, publisher, templates, visual assets, and teaching PDF come from
[upstream 1.1.0](https://github.com/dmoshehun-prog/learn-from-materials/tree/f8849746d85c5ebe8556fdb8f388783ac7483c8b).
The English worked records are adapted from the upstream Method Lab text
example and anchored to the PDF. The upstream project credits
[book-to-skill](https://github.com/virgiliojr94/book-to-skill) for extraction
and knowledge-base design and
[book-to-webpage](https://github.com/crayon-ai/book-to-webpage) for the
interactive reader. The [license](../LICENSE.md) and [notice](../NOTICE.md)
accompany this distribution.

When changing the extractor, renderer, or validators, rerun the worked PDF and the unreadable-page
case. Check that a cited unreadable block fails validation and that previously
authored English Quick Overview records still bind and publish.
