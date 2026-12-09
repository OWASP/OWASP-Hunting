# OWASP Hunting v1.0.3

Released 2026-12-09. This release covers everything merged since [v1.0.2](https://github.com/OWASP/OWASP-Hunting/releases/tag/v1.0.2) (2026-11-14) on both branches: the canonical payload collection on `main` and the documentation website on `website`.

For the short, versioned list of changes see [CHANGELOG.md](CHANGELOG.md).

## Highlights

- **An official Discord community.** OWASP Hunting now has an official server for questions, methodology discussion, contribution coordination, and announcements and releases: **[discord.gg/dgaDBJcWbG](https://discord.gg/dgaDBJcWbG)**. GitHub issues, pull requests, releases and merged pull requests are posted there automatically.
- **A cleaner collection.** Accidental same-file duplicate payloads were removed, GraphQL validation edge-case probes were added, and dead references in Timing Attacks were replaced. The collection has 65 categories, 85 payload and reference files and **10,751 payload entries**.
- **A faster, more usable website.** Search highlights matches, ranks exact acronyms first and keeps the URL in sync; headings have copyable anchor links; the Payloads index has category jump links; and there are print styles, a system theme option, better tablet and mobile navigation, and larger touch targets.
- **Safer, better-maintained automation.** An operator-only manual build check for pull requests, a pull request template gate shared by both branches, GitHub Actions pinned to commit SHAs, and weekly Dependabot updates for GitHub Actions and the website's npm packages.
- **Security update.** Next.js was upgraded from 16.4.1 to 16.4.6 for a security advisory and is now on the 16.5 line.
- **Five first-time contributors.** Welcome, and thank you!

## Payload collection

| Change | Pull request |
|---|---|
| Removed accidental same-file duplicate payloads; one VueJS constructor probe was kept as an intentional repeat | #124 |
| Added GraphQL validation edge-case probes | #128 |
| Timing Attacks: removed a broken OWASP reference and replaced the dead link with active references | #115, #97 |

Entries are counted the way the duplicate checker counts them: non-blank lines that are not comments. The count moved from 10,802 to 10,751, mainly because of the duplicate cleanup in #124.

## Community and documentation

- **Official Discord server** linked from the README with a badge, a Community section and a Resources link (#167).
- **Merged pull request notifications** to the Discord `#github-activity` channel through a least-privilege workflow that never runs pull request code (#156).
- **Issue forms, a code of conduct and a security scope** for reporting (#134).
- **CONTRIBUTING** updated for the Website label, maintenance paths and issue claiming (#109).

## Website changes

| Area | Change | Pull request |
|---|---|---|
| Search | Highlights matched text in results | #133 |
| Search | Ranks exact acronym aliases first and filters fuzzy noise for short queries | #121 |
| Search | Keeps the Payload Library in sync with the `?q=` URL parameter | #151 |
| Navigation | Category group jump links on the Payloads index | #132 |
| Navigation | Copyable anchor links on section headings | #130 |
| Navigation | Background scroll is locked while the mobile menu is open | #113 |
| Navigation | The sidebar highlights the active page with or without a trailing slash and scrolls it into view | #114 |
| Layout | The documentation sidebar collapses into the mobile menu on tablets | #131 |
| Theme and print | Follows the system color scheme on the first visit, with a System option; print styles for payload and docs pages | #123, #129 |
| Accessibility | Reference links meet the WCAG 2.2 minimum target size | #112 |
| Polish | Footer link targets, a one-character search hint, back to top, a `/` search shortcut and a mirror checksum | #140 |
| Catalog | Payload catalog synced from `main` by the sync workflow | automated |

### Dependencies

| Change | Pull request |
|---|---|
| **Security:** Next.js 16.4.1 to 16.4.6 | #152 |
| npm minor and patch group (Next.js 16.5, React 19.3 and others) | #162 |
| ESLint 9 to 10 | #165 |
| `@types/node` 20 to 26 | #164 |
| GitHub Actions used by website workflows | #161 |

TypeScript 7 (#163) was not merged: `typescript-eslint` does not support it yet.

## Repository automation

| Change | Pull request |
|---|---|
| Operator-only manual website build check for pull requests, requested with `/check-build`, with results posted in the pull request; operators are read from the trusted `main` revision | #116, #117, #118, #125, #126 |
| Policy tests for the manual build check run on pull requests | #149 |
| The pull request template gate loads its trusted policy from `main`, runs on the `website` branch too, and exempts Dependabot | #119, #120, #154, #166 |
| GitHub Actions pinned to full commit SHAs, with consistent pins | #122, #147 |
| Dependabot: weekly GitHub Actions updates on `main` and `website`, and weekly npm updates for the website | #147, #159 |
| Duplicate checker retries transient GitHub API errors | #148 |
| Issue assignment commands no longer assign twice and tolerate extra whitespace | #110 |
| Dependabot updates for GitHub Actions on `main` | #153, #160 |

## Compatibility and upgrade notes

- No payload file format changes. Existing tooling that reads the collection keeps working.
- Payload counts changed slightly (10,802 to 10,751). If you track entry counts, update your baseline.
- Contributors now verify in the Discord `#introductions` channel before posting in community channels. Security issues are still reported privately through [SECURITY.md](SECURITY.md), not on Discord.

## Maintainer notes

- GitHub now blocks `pull_request_target` on public repositories by default. A repository Actions policy (**Settings → Actions → Policies**) allows it only for `pr-template.yml` and `discord-activity.yml`. Both workflows read event data only and never check out or run pull request code.
- The `DISCORD_ACTIVITY_WEBHOOK` repository secret is used by `discord-activity.yml`. Issue, pull request and release events reach Discord through repository webhooks.

## Contributors

Thank you to everyone who contributed to this release.

| Contributor | Contribution |
|---|---|
| [@rajverrr](https://github.com/rajverrr) | **First contribution.** Website search, navigation, layout, theme, print and accessibility fixes (#112, #113, #114, #121, #123, #129, #130, #131, #151); the Next.js security upgrade (#152); Actions SHA pinning (#122); issue assignment fix (#110); Timing Attacks references (#97); CONTRIBUTING updates (#109). |
| [@rahulsjha](https://github.com/rahulsjha) | **First contribution.** Search result highlighting (#133), category group jump links (#132), and issue forms, a code of conduct and a security scope (#134). |
| [@anshurajbisoyi98-ctrl](https://github.com/anshurajbisoyi98-ctrl) | **First contribution.** Duplicate checker retries for transient API errors (#148) and manual build policy tests on pull requests (#149). |
| [@GandotraDiya](https://github.com/GandotraDiya) | **First contribution.** Removed accidental same-file duplicate payloads (#124). |
| [@Hamsiny-C](https://github.com/Hamsiny-C) | **First contribution.** Removed a broken OWASP Timing Attacks reference (#115). |
| [@0x5t4l1n](https://github.com/0x5t4l1n) | Maintainer. Manual build check (#116, #117, #118, #125, #126), template gate (#119, #120, #154, #166), Dependabot setup (#147, #159), GraphQL probes (#128), website polish (#140), Discord integration (#156, #167), reviews and this release. |
| Dependabot | Dependency updates (#153, #160, #161, #162, #164, #165), reviewed and merged by the maintainer. |

### AI assistance

Contributors disclosed AI assistance in their pull requests, as required by the [AI-assisted contribution policy](CONTRIBUTING.md#ai-assisted-contributions): Google Antigravity / Gemini, OpenAI Codex, ChatGPT, Cursor, Claude Code and IdeaboxAI Copilot. Each pull request lists the tool and how the work was validated. Claude Code (Claude Opus 5.5, Anthropic) also assisted with this release documentation, which the maintainer reviewed.

## Join the community

Questions, ideas or want to contribute? Join the official **[OWASP Hunting Discord](https://discord.gg/dgaDBJcWbG)**, introduce yourself in `#introductions`, and follow `#announcements` and `#releases` for updates.

## Responsible use

All payloads and techniques are for systems you own, authorized penetration tests, approved bug bounty programs and controlled educational environments. See [DISCLAIMER.md](DISCLAIMER.md).

**Full changelog:** [v1.0.2...v1.0.3](https://github.com/OWASP/OWASP-Hunting/compare/v1.0.2...v1.0.3)
