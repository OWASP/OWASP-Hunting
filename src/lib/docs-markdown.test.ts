import assert from "node:assert/strict";
import { test } from "node:test";

import { DOC_PAGES } from "./docs-data.ts";
import { extractHeadings, parseBlocks, renderMarkdown } from "./docs-markdown.ts";

test("renderMarkdown: converts GFM pipe tables into semantic HTML tables", () => {
  const md = [
    "| Resource | Description |",
    "|---|---|",
    "| [Payload Index](/payloads) | All categories |",
    "| `*-payloads.txt` | **Plain** text *list* |",
  ].join("\n");

  const html = renderMarkdown(md, "/OWASP-Hunting");

  assert.match(
    html,
    /^<div class="prose-table-wrap"><table><thead><tr><th>Resource<\/th><th>Description<\/th><\/tr><\/thead><tbody>/,
  );
  assert.ok(html.includes('<td><a href="/OWASP-Hunting/payloads">Payload Index</a></td>'));
  assert.ok(html.includes("<td><code>*-payloads.txt</code></td>"));
  assert.ok(html.includes("<td><strong>Plain</strong> text <em>list</em></td>"));
  assert.ok(!html.includes("<p><div"));
});

test("renderMarkdown: supports table column alignments, escaped pipes, and code pipes", () => {
  const md = [
    "| Left | Center | Right |",
    "|:---|:---:|---:|",
    "| a \\| b | `x | y` | 42 |",
    "| only-one |",
  ].join("\n");

  const html = renderMarkdown(md);

  assert.ok(html.includes('<th style="text-align:left">Left</th>'));
  assert.ok(html.includes('<th style="text-align:center">Center</th>'));
  assert.ok(html.includes('<th style="text-align:right">Right</th>'));
  assert.ok(html.includes('<td style="text-align:left">a | b</td>'));
  assert.ok(html.includes('<td style="text-align:center"><code>x | y</code></td>'));
  assert.ok(html.includes('<td style="text-align:right">42</td>'));
  assert.ok(html.includes('<tr><td style="text-align:left">only-one</td><td style="text-align:center"></td><td style="text-align:right"></td></tr>'));
});

test("renderMarkdown: keeps plain text with pipes when no separator row follows", () => {
  const html = renderMarkdown("Use a | b as an example.");
  assert.equal(html, "<p>Use a | b as an example.</p>");
});

test("renderMarkdown: neutralizes unsafe link schemes while preserving relative and mailto links", () => {
  assert.equal(renderMarkdown("[click](javascript:alert(1))"), '<p><a href="#">click</a></p>');
  assert.equal(renderMarkdown("[data](data:text/html,hi)"), '<p><a href="#">data</a></p>');
  assert.equal(renderMarkdown("[proto](//evil.example)"), '<p><a href="#">proto</a></p>');
  assert.equal(renderMarkdown("[x](docs/usage)"), '<p><a href="docs/usage">x</a></p>');
  assert.equal(renderMarkdown("[y](mailto:a@b.c)"), '<p><a href="mailto:a@b.c">y</a></p>');
});

test("renderMarkdown: preserves query ampersands in links without double-escaping", () => {
  assert.equal(renderMarkdown("[q](https://a.com/?x=1&y=2)"), '<p><a href="https://a.com/?x=1&amp;y=2">q</a></p>');
  assert.equal(
    renderMarkdown("[m](mailto:a@b.c?subject=a&body=b)"),
    '<p><a href="mailto:a@b.c?subject=a&amp;body=b">m</a></p>',
  );
});

test("renderMarkdown: preserves literal $ replacement sequences inside inline code spans", () => {
  const html = renderMarkdown("Match `$&`, `$$`, and `$'` literally.");
  assert.equal(html, "<p>Match <code>$&amp;</code>, <code>$$</code>, and <code>$'</code> literally.</p>");
});

test("extractHeadings and renderMarkdown: skip fenced code blocks and match IDs with &", () => {
  const md = [
    "## Scope & Rules",
    "",
    "```bash",
    "## comment inside code block",
    "```",
    "",
    "### `POST` Body",
  ].join("\n");

  const toc = extractHeadings(md);
  assert.deepEqual(toc, [
    { id: "scope-rules", text: "Scope & Rules", level: 2 },
    { id: "post-body", text: "`POST` Body", level: 3 },
  ]);

  const textHtml = parseBlocks(md)
    .filter((b) => b.type === "text")
    .map((b) => renderMarkdown(b.content))
    .join("");
  assert.ok(
    textHtml.includes(
      '<h2 id="scope-rules">Scope &amp; Rules<a href="#scope-rules" class="heading-anchor" aria-label="Link to section: Scope &amp; Rules">#</a></h2>',
    ),
  );
  assert.ok(
    textHtml.includes(
      '<h3 id="post-body"><code>POST</code> Body<a href="#post-body" class="heading-anchor" aria-label="Link to section: `POST` Body">#</a></h3>',
    ),
  );
});

test("DOC_PAGES: all documentation tables render as HTML tables without raw pipe rows", () => {
  for (const page of DOC_PAGES) {
    const rendered = parseBlocks(page.content.replace(/^# .+\n+/, ""))
      .filter((b) => b.type === "text")
      .map((b) => renderMarkdown(b.content, "/OWASP-Hunting"))
      .join("");
    assert.ok(!rendered.includes("|---|"), `${page.slug} still contains raw markdown table separator`);
    if (["getting-started", "installation", "methodology", "repository-structure"].includes(page.slug)) {
      assert.ok(rendered.includes("<table><thead>"), `${page.slug} should render an HTML table`);
    }
  }
});


test("renderMarkdown: keeps headings with pipes immediately after tables", () => {
  const md = [
    "| Step | Status |",
    "|---|---|",
    "| Build | Ready |",
    "## Build | deploy",
  ].join("\n");

  assert.equal(extractHeadings(md)[0]?.id, "build-deploy");
  assert.match(renderMarkdown(md), /<\/table><\/div><h2 id="build-deploy">Build \| deploy/);
});
