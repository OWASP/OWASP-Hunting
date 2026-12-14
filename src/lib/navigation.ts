import { SITE_VARIANT } from "@/lib/site-variant";

export const SITE_CONFIG = {
  name: "Hunting",
  fullName: "OWASP Hunting",
  description: "Security Testing Resources & Payload Reference",
  url: SITE_VARIANT.url,
  basePath: SITE_VARIANT.basePath,
  upstreamRepo: "https://github.com/owasp/owasp-hunting",
  license: "MIT",
};

export interface NavItem {
  title: string;
  href: string;
  description?: string;
  external?: boolean;
}

export interface NavSection {
  title: string;
  items: NavItem[];
}

export const DOCS_NAV: NavSection[] = [
  {
    title: "Introduction",
    items: [
      { title: "Getting Started", href: "/docs/getting-started" },
      { title: "Installation", href: "/docs/installation" },
      { title: "Usage", href: "/docs/usage" },
    ],
  },
  {
    title: "Reference",
    items: [
      { title: "Methodology", href: "/docs/methodology" },
      { title: "Repository Structure", href: "/docs/repository-structure" },
    ],
  },
  {
    title: "MCP Server",
    items: [
      { title: "Overview", href: "/docs/mcp" },
      { title: "Installation", href: "/docs/mcp-installation" },
      { title: "Connect an AI Agent", href: "/docs/mcp-clients" },
      { title: "Tools Reference", href: "/docs/mcp-tools" },
      { title: "Configuration", href: "/docs/mcp-configuration" },
      { title: "Security Model", href: "/docs/mcp-security" },
      { title: "Troubleshooting", href: "/docs/mcp-troubleshooting" },
    ],
  },
];

export const HEADER_NAV: NavItem[] = [
  { title: "Docs", href: "/docs" },
  { title: "Payloads", href: "/payloads" },
  { title: "Contributing", href: "/contributing" },
  { title: "About", href: "/about" },
  { title: "MCP", href: "/docs/mcp" },
];

/** The most specific header link for a path, so /docs/mcp and /docs/mcp-* highlight "MCP" and not "Docs". */
export function activeHeaderHref(pathname: string): string | undefined {
  const path = pathname.length > 1 ? pathname.replace(/\/$/, "") : pathname;
  return HEADER_NAV.filter((item) => path === item.href || path.startsWith(item.href + "/") || path.startsWith(item.href + "-"))
    .sort((a, b) => b.href.length - a.href.length)[0]?.href;
}
