import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { DOC_PAGES } from "./docs-data.ts";
import { extractHeadings } from "./docs-markdown.ts";
import { SEARCH_INDEX } from "./search-data.ts";

const here = dirname(fileURLToPath(import.meta.url));
const slugs = new Set(DOC_PAGES.map((page) => page.slug));

test("DOC_PAGES: slugs and orders are unique", () => {
  assert.equal(slugs.size, DOC_PAGES.length, "duplicate slug");
  const orders = DOC_PAGES.map((page) => page.order);
  assert.equal(new Set(orders).size, orders.length, "duplicate order");
});

test("DOC_PAGES: internal /docs links point to an existing page and heading", () => {
  const problems: string[] = [];
  for (const page of DOC_PAGES) {
    for (const match of page.content.matchAll(/\]\(\/docs\/([a-z0-9-]+)(?:#([a-z0-9-]+))?\)/g)) {
      const [, slug, anchor] = match;
      const target = DOC_PAGES.find((p) => p.slug === slug);
      if (!target) {
        problems.push(`${page.slug} links to missing page /docs/${slug}`);
      } else if (anchor && !extractHeadings(target.content).some((h) => h.id === anchor)) {
        problems.push(`${page.slug} links to missing heading /docs/${slug}#${anchor}`);
      }
    }
  }
  assert.deepEqual(problems, []);
});

test("search index has an entry for every documentation page", () => {
  const indexed = new Set(SEARCH_INDEX.filter((item) => item.type === "doc").map((item) => item.href));
  const missing = DOC_PAGES.filter((page) => !indexed.has(`/docs/${page.slug}`)).map((page) => page.slug);
  assert.deepEqual(missing, []);
});

test("sidebar navigation lists every documentation page and only existing pages", () => {
  const nav = readFileSync(join(here, "navigation.ts"), "utf8");
  const listed = [...nav.matchAll(/href: "\/docs\/([a-z0-9-]+)"/g)].map((m) => m[1]);
  assert.deepEqual(listed.filter((slug) => !slugs.has(slug)), [], "navigation links to a missing page");
  assert.deepEqual([...slugs].filter((slug) => !listed.includes(slug)), [], "page missing from the sidebar");
});
