# How to invoke a sub-skill — qa-lifecycle

Read when a phase must call a `qa-<name>` sub-skill and you are unsure how your agent loads skills.

Wherever a phase says "call skill `qa-<name>`", agents differ in how they load skills, so apply the first option your environment supports:

1. **Skill loading or subagents available:** activate `qa-<name>` through the agent's own mechanism.
2. **Single-thread agent (no automatic switching):** read `../qa-<name>/SKILL.md` yourself and follow its process in the current conversation; read a file from that skill's `references/` folder only when its process reaches the step that names it, and skip any file already read in this conversation. If the path is not found, search the workspace and installed skill folders for a `qa-<name>` directory.
3. **Sub-skill not installed:** see "Handling situations" below.
