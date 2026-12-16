# ANZICS research harnesses

Two dataset harnesses for ANZICS data. Each is its own skill, so an APD task loads only APD
knowledge and a CHRIS task only CHRIS knowledge.

| Folder | Skill | Dataset |
|---|---|---|
| `apd/` | `anzics-apd-research` | ANZICS CORE Adult Patient Database |
| `chris/` | `chris-research` | CHRIS ICU capacity data (with the ANZICS CCR survey) |

Neither holds privacy or workflow rules. Both need the general skill
**secure-ai-research** (repo `singchee/secure-ai-research`) and stop without it. Each follows
that repo's `references/harness_template.md`.

**Install:** copy `apd/` to `~/.claude/skills/anzics-apd-research/` and `chris/` to
`~/.claude/skills/chris-research/`, next to `secure-ai-research`.

**Status: draft, not yet public. Not affiliated with or endorsed by ANZICS.**
