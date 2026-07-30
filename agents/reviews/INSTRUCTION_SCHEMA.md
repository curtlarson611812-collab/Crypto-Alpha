# MoneyTree Instruction Schema (v0.1)

This is the canonical schema for all instructions exchanged between Local Grok, Server Grok, and sub-agents via the SSH Agent channel.

## File Location
Instructions live in:
- Server (pending): `/data/state/instructions/pending/`
- Server (responses from local): `/data/state/instructions/responses-from-local/`
- Local (when pulling): `~/.moneytree/instructions/incoming/`

Filenames should be sortable: `YYYY-MM-DDTHH-MM-SS-<slug>.json`

## Schema (Draft v0.1)

```json
{
  "id": "string (unique, sortable timestamp + slug)",
  "timestamp": "ISO 8601 string",
  "source": "string (e.g. 'server-organizer', 'local-grok', 'ssh-agent')",
  "priority": "low | medium | high | critical",
  "action": "string (e.g. 'research', 'implement', 'review', 'sync', 'operator-task')",
  "target": "string (what/who this is for)",
  "details": "string (full natural language instructions)",
  "deadline": "ISO 8601 string or null",
  "context": "string (optional extra context or references)",
  "requires_response": true | false,
  "response_format": "string (optional, e.g. 'json', 'markdown', 'structured-report')"
}
```

## Validation Rules (v0.1)
- `id`, `timestamp`, `source`, `priority`, `action`, `target`, `details` are required.
- `priority` must be one of the four allowed values.
- `timestamp` must be valid ISO 8601.
- Files must be valid JSON.

## Response Schema (v0.1)

```json
{
  "in_response_to": "id of the original instruction",
  "timestamp": "ISO 8601",
  "source": "string",
  "status": "success | partial | blocked | needs_clarification | error",
  "summary": "short natural language summary",
  "details": "full output, logs, artifacts, or explanation",
  "artifacts": ["array of file paths or references"],
  "next_recommended_actions": ["array of suggested follow-ups"]
}
```

## Enforcement
- Server handler should validate on `publish-response`.
- Local fetch scripts should validate on receipt.
- Invalid instructions should be moved to an `invalid/` folder with a reason.

## Next Version (v0.2 ideas)
- Cryptographic signatures for provenance
- Capability tags (what the receiving agent is allowed to do)
- Dependency graph between instructions
