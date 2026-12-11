export interface TocHeading {
  id: string;
  text: string;
  level: number;
}

export interface MarkdownBlock {
  type: "text" | "code" | "callout";
  content: string;
  lang?: string;
  calloutType?: string;
}

type Alignment = "left" | "center" | "right" | null;

function escapeHtml(text: string): string {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function escapeAttr(text: string): string {
  return escapeHtml(text).replace(/"/g, "&quot;");
}

function sanitizeHref(rawHref: string, basePath: string): string {
  const trimmed = rawHref.trim();
  if (!trimmed || trimmed.startsWith("//")) return "#";
  if (trimmed.startsWith("/")) return `${basePath}${trimmed}`;
  if (trimmed.startsWith("#")) return trimmed;

  const lower = trimmed.toLowerCase();
  if (
    lower.startsWith("http://") ||
    lower.startsWith("https://") ||
    (lower.startsWith("mailto:") && trimmed.length > "mailto:".length)
  ) {
    return trimmed;
  }

  // Reject other explicit URI schemes (e.g. javascript:, data:) while keeping relative paths.
  const beforeDelimiter = trimmed.split(/[/?#]/, 1)[0];
  if (beforeDelimiter.includes(":")) {
    return "#";
  }
  return trimmed;
}

export function slugify(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^\w\s-]/g, "")
    .replace(/\s+/g, "-")
    .replace(/^-+|-+$/g, "");
}

export function parseBlocks(content: string): MarkdownBlock[] {
  const blocks: MarkdownBlock[] = [];
  const lines = content.split("\n");
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    const fenceMatch = line.match(/^```(\w*)$/);
    if (fenceMatch) {
      const lang = fenceMatch[1];
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      blocks.push({ type: "code", content: codeLines.join("\n"), lang });
      i++;
      continue;
    }

    const textLines: string[] = [];
    while (i < lines.length && !lines[i].match(/^```/)) {
      textLines.push(lines[i]);
      i++;
    }
    if (textLines.some((l) => l.trim())) {
      blocks.push({ type: "text", content: textLines.join("\n") });
    }
  }

  return blocks;
}

export function extractHeadings(content: string): TocHeading[] {
  const headings: TocHeading[] = [];
  for (const block of parseBlocks(content)) {
    if (block.type !== "text") continue;
    for (const line of block.content.split("\n")) {
      const m = line.match(/^(#{2,3})\s+(.+)$/);
      if (m) {
        const text = m[2].trim();
        headings.push({ id: slugify(text), text, level: m[1].length });
      }
    }
  }
  return headings;
}

function formatInline(text: string, basePath: string): string {
  const codeSpans: string[] = [];
  // Stash inline code spans first so *, links, and escaping stay isolated inside <code>.
  const withPlaceholders = text.replace(/`([^`]+)`/g, (_, code: string) => {
    const token = `\u0000CODE${codeSpans.length}\u0000`;
    codeSpans.push(`<code>${escapeHtml(code)}</code>`);
    return token;
  });

  let html = escapeHtml(withPlaceholders)
    .replace(/\[([^\]]+)\]\(((?:[^()\s]+|\([^()\s]*\))+)\)/g, (_, label: string, href: string) => {
      // href is already HTML-escaped above, so only double quotes need escaping for the attribute.
      const safeHref = sanitizeHref(href, basePath).replace(/"/g, "&quot;");
      return `<a href="${safeHref}">${label}</a>`;
    })
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>");

  codeSpans.forEach((snippet, idx) => {
    html = html.replace(`\u0000CODE${idx}\u0000`, () => snippet);
  });

  return html;
}

/** Split a Markdown pipe-table row into trimmed cell strings, respecting `\|` and backticks. */
function splitTableRow(line: string): string[] {
  let trimmed = line.trim();
  if (trimmed.startsWith("|")) trimmed = trimmed.slice(1);
  if (trimmed.endsWith("|") && !trimmed.endsWith("\\|")) trimmed = trimmed.slice(0, -1);

  const cells: string[] = [];
  let current = "";
  let inCode = false;

  for (let i = 0; i < trimmed.length; i++) {
    const ch = trimmed[i];
    if (ch === "\\" && i + 1 < trimmed.length && trimmed[i + 1] === "|") {
      current += "|";
      i++;
      continue;
    }
    if (ch === "`") {
      inCode = !inCode;
      current += ch;
      continue;
    }
    if (ch === "|" && !inCode) {
      cells.push(current.trim());
      current = "";
      continue;
    }
    current += ch;
  }
  cells.push(current.trim());
  return cells;
}

function parseSeparatorRow(line: string): Alignment[] | null {
  if (!line.includes("|")) return null;
  const rawCells = splitTableRow(line);
  if (rawCells.length === 0) return null;

  const alignments: Alignment[] = [];
  for (const cell of rawCells) {
    if (!/^:?-{1,}:?$/.test(cell)) return null;
    const left = cell.startsWith(":");
    const right = cell.endsWith(":");
    if (left && right) alignments.push("center");
    else if (right) alignments.push("right");
    else if (left) alignments.push("left");
    else alignments.push(null);
  }
  return alignments;
}

function isTableStart(lines: string[], index: number): Alignment[] | null {
  if (index + 1 >= lines.length) return null;
  const headerLine = lines[index];
  const sepLine = lines[index + 1];
  if (!headerLine.includes("|")) return null;

  const alignments = parseSeparatorRow(sepLine);
  if (!alignments) return null;

  const headers = splitTableRow(headerLine);
  if (headers.length !== alignments.length) return null;

  return alignments;
}

function alignAttr(align: Alignment): string {
  return align ? ` style="text-align:${align}"` : "";
}

function renderTable(
  headerLine: string,
  alignments: Alignment[],
  bodyLines: string[],
  basePath: string,
): string {
  const headers = splitTableRow(headerLine);
  const headCells = headers
    .map((cell, idx) => `<th${alignAttr(alignments[idx] ?? null)}>${formatInline(cell, basePath)}</th>`)
    .join("");

  const bodyRows = bodyLines
    .map((rowLine) => {
      const parsed = splitTableRow(rowLine);
      const cells = alignments
        .map((align, idx) => `<td${alignAttr(align)}>${formatInline(parsed[idx] ?? "", basePath)}</td>`)
        .join("");
      return `<tr>${cells}</tr>`;
    })
    .join("");

  const tbody = bodyRows ? `<tbody>${bodyRows}</tbody>` : "";
  return `<div class="prose-table-wrap"><table><thead><tr>${headCells}</tr></thead>${tbody}</table></div>`;
}

export function renderMarkdown(md: string, basePath = ""): string {
  const lines = md.split("\n");
  const blocks: string[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      i++;
      continue;
    }

    const headingMatch = line.match(/^(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const rawText = headingMatch[2].trim();
      const id = escapeAttr(slugify(rawText));
      const anchor =
        level === 2 || level === 3
          ? `<a href="#${id}" class="heading-anchor" aria-label="Link to section: ${escapeAttr(rawText)}">#</a>`
          : "";
      blocks.push(`<h${level} id="${id}">${formatInline(rawText, basePath)}${anchor}</h${level}>`);
      i++;
      continue;
    }

    if (/^(?:-{3,}|\*{3,}|_{3,})$/.test(line.trim())) {
      blocks.push("<hr/>");
      i++;
      continue;
    }

    const tableAlignments = isTableStart(lines, i);
    if (tableAlignments) {
      const headerLine = lines[i];
      i += 2;
      const bodyLines: string[] = [];
      while (i < lines.length && lines[i].trim() && lines[i].includes("|")) {
        if (/^(?:#{1,4}\s+|- |\d+\. |>)/.test(lines[i])) break;
        bodyLines.push(lines[i]);
        i++;
      }
      blocks.push(renderTable(headerLine, tableAlignments, bodyLines, basePath));
      continue;
    }

    if (/^- /.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^- /.test(lines[i])) {
        items.push(`<li>${formatInline(lines[i].slice(2), basePath)}</li>`);
        i++;
      }
      blocks.push(`<ul>${items.join("")}</ul>`);
      continue;
    }

    if (/^\d+\. /.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\. /.test(lines[i])) {
        items.push(`<li>${formatInline(lines[i].replace(/^\d+\. /, ""), basePath)}</li>`);
        i++;
      }
      blocks.push(`<ol>${items.join("")}</ol>`);
      continue;
    }

    if (/^>\s?/.test(line)) {
      const quoteLines: string[] = [];
      while (i < lines.length && /^>\s?/.test(lines[i])) {
        quoteLines.push(formatInline(lines[i].replace(/^>\s?/, ""), basePath));
        i++;
      }
      blocks.push(`<blockquote>${quoteLines.join("<br/>")}</blockquote>`);
      continue;
    }

    const paraLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !/^(#{1,4})\s+/.test(lines[i]) &&
      !/^(?:-{3,}|\*{3,}|_{3,})$/.test(lines[i].trim()) &&
      !isTableStart(lines, i) &&
      !/^- /.test(lines[i]) &&
      !/^\d+\. /.test(lines[i]) &&
      !/^>\s?/.test(lines[i])
    ) {
      paraLines.push(formatInline(lines[i], basePath));
      i++;
    }
    if (paraLines.length > 0) {
      blocks.push(`<p>${paraLines.join("<br/>")}</p>`);
    }
  }

  return blocks.join("");
}
