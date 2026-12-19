# Delivery and testing

## Windows PowerShell 5.1

- One executable block per authorized module, including all files, integration changes, tests, exit checks, changed paths, fingerprints and report. Do not ask the user to assemble fragments. Use literal here-strings, explicit UTF-8 and deterministic paths. Avoid Bash, &&, || and PowerShell 7 features.
- Validate location, current Git HEAD, existing file hashes and unrelated changes before editing. Avoid blanket overwrites, global execution policy changes, git add ., hard resets, deletes of user work and unrequested staging.
- Use .venv/Scripts/python.exe and npm.cmd. Check native exit codes explicitly. Stop on prerequisite failures. Bound server startup and clean up only processes launched for verification.
- Save execution logs under ignored verification/ and copy the concise report with Set-Clipboard in a finally block. Show log location and clipboard status. M00 is an exception. Keep its report in memory and on screen, copy it to the clipboard and create no files.
- Include timestamps, environment, commands, results, diagnostics, hashes, tests, builds, Git status and skipped checks. Never print secrets, entire environment dumps or tokens.

## Acceptance

Record what was run, what remains untested and which criteria failed. Generated code alone is unverified. For fixes reproduce first where practical, add regression tests and rerun relevant checks. Preserve unrelated work. Commit only specifically approved files. In a committed state file record the preceding verified Git baseline. Include the new commit hash in the external handoff report to avoid a self-referencing commit.

## Switching models

Send the current docs, affected source files and sanitized repository evidence. A new model first summarizes the verified state and open blockers. Never rely on an earlier assistant's confidence as proof. Use the newest verified 07 instead of this initial copy.
