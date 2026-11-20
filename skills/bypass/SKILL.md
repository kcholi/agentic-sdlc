---
name: bypass
description: Open the sdlc gate for this session, with a recorded reason. Only the author runs this, by typing /sdlc:bypass <reason>.
disable-model-invocation: true
argument-hint: <reason>
allowed-tools: Bash(sdlc bypass:*)
---

# Bypass the gate for this session

The author has asked to edit source files before this ticket's design is accepted. The reason they gave:

> $ARGUMENTS

1. If no reason is given above, ask the author for one and stop. A bypass with no reason is refused.
2. Run this exactly, with the reason quoted as one argument:

   ```sh
   sdlc bypass --session ${CLAUDE_SESSION_ID} --reason "<the reason>"
   ```

3. Tell the author what the command printed. If it failed, show its message and stop.

The command writes a marker that the gate hook reads for this session only, and appends the date, stage and reason to `bypasses` in the ticket's `status.yaml`. That change to `status.yaml` is part of the audit trail: leave it in the working tree so that it goes into the next commit. Don't revert it. On a branch with no ticket (in a project that requires one) there is no `status.yaml`: the command writes the marker only, and there is no change to keep.

A bypass opens the gate. It doesn't change the tier or the stage, and it doesn't accept anything. When the work that needed it is done, carry on with `/sdlc:next`.
