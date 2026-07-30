# SSH Agent (for MoneyTree)

Minimal, auditable SSH-based agent for secure instruction/state retrieval between the local machine and the Hetzner server.

## Server Details
- IP: 178.105.214.186
- Domain: ideaspawn.ai
- User: curt (recommended)

## Purpose
Allows the local Grok / Operator Agent to securely retrieve instructions or state that the server-side Organizer has published.

## Architecture (v1)
- Server Organizer writes machine-readable instructions to `/data/state/instructions/pending/`
- A restricted SSH key + forced command handler only allows safe read/list/ack operations on the instruction queue.
- Local fetch script pulls instructions over SSH.

## Server Setup (run on Hetzner)

1. Copy the handler script to the server:
   ```bash
   scp agents/ssh-agent/scripts/server-instruction-handler.sh curt@ideaspawn.ai:/home/curtlarson/moneytree-agents/ssh-agent/
   ssh curt@ideaspawn.ai 'chmod +x /home/curtlarson/moneytree-agents/ssh-agent/server-instruction-handler.sh'
   ```

2. Create the instruction directories on the server:
   ```bash
   ssh curt@ideaspawn.ai 'mkdir -p /data/state/instructions/{pending,archive}'
   ```

3. Create a dedicated restricted SSH key (on your local machine):
   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/moneytree_ssh_agent -C "moneytree-ssh-agent"
   ```

4. On the server, add the public key **with a forced command** (edit `~/.ssh/authorized_keys`):
   ```
   command="/home/curtlarson/moneytree-agents/ssh-agent/server-instruction-handler.sh",no-port-forwarding,no-X11-forwarding,no-agent-forwarding,no-pty ssh-ed25519 AAAAC3... moneytree-ssh-agent
   ```

5. (Optional but recommended) Set up the Organizer on the server to write instructions in the expected format to `/data/state/instructions/pending/`.

## Local Usage

```bash
cd agents/ssh-agent/scripts
chmod +x fetch-server-instructions.sh

# Fetch latest pending instructions (uses ideaspawn.ai by default)
./fetch-server-instructions.sh

# Or explicitly use IP
./fetch-server-instructions.sh curt@178.105.214.186
```

## Instruction Format (example)
```json
{
  "id": "2026-05-30T12-00-00-instruction-001",
  "timestamp": "2026-05-30T12:00:00Z",
  "source": "server-organizer",
  "priority": "high",
  "action": "research",
  "target": "peptides-china-supply-chain",
  "details": "...",
  "deadline": "2026-06-01"
}
```

## Security Notes
- The forced command severely limits what the key can do.
- No shell access, no port forwarding.
- Allowed commands: list-pending, fetch:<name>, ack:<name>, list-responses, publish-response:<name>, upload-artifact:<name>, ping.
- Binary uploads via upload-artifact: stream to stdin; server enforces 100MB limit, filename sanitization, atomic write + .meta sidecar (received_at, source_host, size, via).
- All actions are logged via the handler script.

## Artifact Upload (new in DR-073)
For screenshots, creative exports, videos etc. (replaces direct scp which is blocked by forced-command):

```bash
# Shell helper (recommended)
./upload-artifact.sh /path/to/screenshot.png
cat myvideo.mp4 | ./upload-artifact.sh - myvideo-20260531.mp4

# Or direct (Python client now supports --upload too)
python -m agents.ssh-agent.client.fetch_instructions --upload /path/to/file.png  # (adjust PYTHONPATH; or use the .py directly)
```

Server landing: /data/state/artifacts/<name> + <name>.meta

See also: server-instruction-handler.sh (upload-artifact case), observation_loop.py (send_screenshot now uses it).
