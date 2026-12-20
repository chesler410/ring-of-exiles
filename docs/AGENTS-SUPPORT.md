# Which AI agents can use the skill

Checked 2026-12-19 from each vendor's docs. Nothing here was tested by installing it. `OWNER/REPO` stands for the GitHub repo, which does not exist yet.

## Short answer
- One folder with a `SKILL.md` works across agents. The format is an open standard: https://agentskills.io/specification
- Two install folders cover every agent in the first table: `.claude/skills/` for Claude Code, and `.agents/skills/` for the rest.
- The skill must run a program on the same PC as Path of Building. Coding agents on that PC can. Chat apps in a browser cannot, so do not promise those.

## Agents on your PC

| Agent | Your folder, all projects | Project folder | Docs |
|---|---|---|---|
| Claude Code | `~/.claude/skills/` | `.claude/skills/` | https://code.claude.com/docs/en/skills |
| OpenAI Codex | `~/.agents/skills/` | `.agents/skills/` | https://learn.chatgpt.com/docs/build-skills |
| Gemini CLI | `~/.gemini/skills/` or `~/.agents/skills/` | `.gemini/skills/` or `.agents/skills/` | https://geminicli.com/docs/cli/skills/ |
| Google Antigravity | `~/.gemini/config/skills/`; app and CLI also `~/.agents/skills/` | `.agents/skills/` | https://antigravity.google/docs/skills |
| Cursor (see note) | `~/.cursor/skills/` or `~/.agents/skills/` | `.cursor/skills/` or `.agents/skills/` | https://cursor.com/docs/context/skills |
| GitHub Copilot | `~/.copilot/skills/` or `~/.agents/skills/` | `.github/skills/`, `.claude/skills/` or `.agents/skills/` | https://docs.github.com/en/copilot/concepts/agents/about-agent-skills |
| OpenCode | `~/.config/opencode/skills/`, `~/.claude/skills/` or `~/.agents/skills/` | `.opencode/skills/`, `.claude/skills/` or `.agents/skills/` | https://opencode.ai/docs/skills/ |

- Claude Code's skills page does not mention `.agents/skills/`, so do not rely on it there.
- Gemini CLI: its docs say that for unpaid and Google One users it "was replaced by Antigravity CLI on June 18th, 2026".
- Cursor: its docs address now redirects to https://docs.grok.com/build/agents-window/skills, which talks about "Grok Build" but still uses `.cursor/skills/`.
  The folders come from that page. Whether they hold for every Cursor version is unverified. It also lists `.claude/skills/` as a compatibility folder.
- Copilot: "Supported locations depend on the surface." It covers Copilot CLI, the Copilot app, and agent mode in VS Code, Visual Studio and JetBrains.
- Others listed as supporting the format, not checked one by one: Junie, Goose, Amp, Roo Code, Kiro, OpenHands, Factory, Mistral Vibe, TRAE, Letta, and more.
  Full list: https://agentskills.io/clients

## Claude apps (claude.ai)
- They read the same format. Turn on code execution, zip the skill folder, then Plugins, Add, Upload plugin. Older screens: Customize, Skills, "+", Upload a skill.
  https://support.claude.com/en/articles/12512180-use-skills-in-claude
- Skills there run in Claude's own container, so the skill would not find Path of Building or the local page. Whether Cowork can is unverified.
- Uploaded skills that are turned on also sync to Claude Code v2.1.273 or later on the same account.

## Install from a GitHub link

1. **GitHub's own command**, for any agent. Needs GitHub CLI with `gh skill`, which is in preview and "subject to change without notice".
   https://cli.github.com/manual/gh_skill_install

       gh skill install OWNER/REPO ring-of-exiles --agent claude-code --scope user

   Swap the agent for `codex`, `gemini-cli`, `antigravity`, `cursor`, `github-copilot` or `opencode`. Without `--scope user` it installs into the current project only.
2. **Gemini CLI:** `gemini skills install https://github.com/OWNER/REPO.git --path <skill folder>`. It asks before installing. Leave out `--consent`, which skips that.
3. **Codex:** ask `$skill-installer` to install it from the repo link. Documented for "other repositories". Restart Codex if it does not appear.
4. **Antigravity CLI:** `agy plugin install https://github.com/OWNER/REPO`. The repo layout it needs is unverified.
5. **Claude Code:** its skills page gives no direct install from a plain GitHub link. Use step 1, copy the folder, or publish a plugin marketplace in the repo.
   "Hey Claude, add the ring-of-exiles skill from this GitHub link" asks Claude to do the copying. Likely to work, not tested.
6. **By hand, any agent:** download the repo and copy the `ring-of-exiles` skill folder into the folder from the table.

`npx skills add OWNER/REPO` also exists (https://github.com/vercel-labs/skills). It needs Node and sends anonymous usage data unless `DISABLE_TELEMETRY=1` is set, so it is not our first suggestion.

## Rules for our skill folder
From https://agentskills.io/specification
- The folder name must equal `name` in `SKILL.md`: `ring-of-exiles`. Lowercase letters, numbers and single hyphens, 64 characters at most.
- `description` is required, up to 1024 characters, and should say what it does and when to use it.
- Optional `compatibility`, up to 500 characters. Ours should say: needs Python, and Path of Building 2 for item checks.
- Keep `SKILL.md` under 500 lines. Stick to the standard fields, because extra ones may only work in one agent.
- An installer may copy only the skill folder and leave the tool behind. The skill has to find the tool or say how to get it. Test this from an empty folder.

## Agents without skills: AGENTS.md
- `AGENTS.md` in the repo root is "a simple, open format for guiding coding agents". Its site lists Codex, Cursor, Copilot's coding agent, Windsurf, Zed,
  Warp, Aider, Devin, Jules, Junie, Roo Code, goose and more: https://agents.md/
- It works only when the agent is opened in this folder. It gives no `/ring-of-exiles` command and does not follow the user to other projects.
- Claude Code v2.1.277 or later reads it when there is no `CLAUDE.md` in the folder or above it. Otherwise put `@AGENTS.md` in a `CLAUDE.md`.
  https://code.claude.com/docs/en/memory
- Gemini CLI needs `"context": {"fileName": ["AGENTS.md", "GEMINI.md"]}` in its `settings.json`. https://geminicli.com/docs/cli/gemini-md/
- Suggested `AGENTS.md`: a few lines that say what the tool is, how to run it, the safety rules, and "read the skill's `SKILL.md` for the rest".

## Safe wording for the README
"Works with AI agents that run on your PC and read Agent Skills, such as Claude Code, Codex, Gemini CLI, Copilot and Cursor." Until each is tested, add "Tested with:" and list only those that were.
