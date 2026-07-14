---
name: codex-task-watchdog
description: Use when local Codex tasks appear stuck, stalled, frozen, silent for many minutes, or need safe same-task pause-and-resume recovery without changing path or model.
---

# Codex Task Watchdog

Confirm inactivity with independent evidence, then recover the original task in place. Fail closed: missing or conflicting evidence means no nudge, pause, or resume.

## Timing and scope

| Rule | Value |
|---|---|
| Observe | 8 minutes without substantive progress |
| Nudge | 12 minutes without substantive progress |
| Pause | 20 minutes without substantive progress, after a nudge |
| Pause guard | at least 5 minutes after the nudge |
| Manual-pause renudge | every 5 minutes while still stalled and active |
| Run cap | three tasks per run |

There is no hourly nudge cap. Send only one nudge in a single confirmed-stall cycle; after that, wait for the 20-minute pause threshold. A later independent stall may start a new cycle.

## Evidence collection

1. Call `list_threads`; keep local tasks and exclude the calling watchdog task.
2. For candidates older than 8 minutes, call `read_thread` with recent turns and tightly truncated outputs. Determine the last substantive progress event. Ignore watchdog markers when calculating `age_minutes`.
3. A pending tool call without a result is a running tool. A known image generation, build, test, installation, download, or external operation that is still progressing is also a running tool. If its state is unclear, set `running_tool=true` and do not nudge or pause.
4. Locate the exact thread ID under `$CODEX_HOME/sessions` without reading large outputs. Record the matching session file's modification age and size. If session evidence is missing or conflicting with `read_thread`, set `evidence_consistent=false`.
5. Parse the newest `[codex-task-watchdog:nudge]`, `[codex-task-watchdog:pause]`, and `[codex-task-watchdog:resume]` ISO timestamps. Set `recovery_pending=true` only when the newest pause marker is later than the newest resume marker and there has been no substantive progress after that pause marker. Set `minutes_since_pause` from the newest pause marker.
6. Set `interrupt_available=true` only when the current runtime exposes a native interrupt control for that exact task. A migration, handoff, process kill, UI guess, or model switch is not a native interrupt.
7. Run `scripts/watchdog_policy.py` with the normalized facts and follow its `skip`, `observe`, `nudge`, `interrupt`, `manual_pause`, `renudge`, or `resume` action exactly. Process the oldest confirmed stalls first and stop after three tasks per run.

## Actions

For `nudge`, call `send_message_to_thread` for the original task with no model or reasoning override:

```text
[codex-task-watchdog:nudge] <ISO timestamp>
请立即发送一条简短、证据化的进度更新：最后完成的步骤、当前等待对象、具体阻塞和下一步。Do not expand scope. Do not rerun costly or side-effecting commands without checking their prior result. 从当前磁盘状态继续，不重复已完成工作；后续长步骤至少每5分钟汇报一次。
```

For `interrupt`, first record this marker, then use only the exposed native interrupt control on the exact original task:

```text
[codex-task-watchdog:pause] <ISO timestamp>
已确认催促后仍无实质进展，准备暂停当前回合。保持 same task、same path、same model；不要创建、迁移或切换任务。
```

For `manual_pause`, send the same pause marker plus this sentence and report it once to the user:

```text
当前运行环境没有可调用的 native interrupt；请在原任务点一次“停止”。看门狗检测到 interrupted/idle 后会在原任务自动继续。
```

Do not claim that a manual pause was automatic.

For `renudge`, send this message to the same original task with no model or reasoning override:

```text
[codex-task-watchdog:pause] <ISO timestamp>
仍未检测到停止或实质进展。请立即发送一条证据化进度，并从最后可确认检查点继续推进；用户也可以随时在原任务点一次“停止”，停止后看门狗会在原任务自动继续。Do not expand scope or rerun completed, costly, or side-effecting work.
```

Each renudge writes a new `[codex-task-watchdog:pause]` marker, which resets the 5-minute interval. Renudge only on the policy's `renudge` action. Stop renudging immediately when the task shows substantive progress, a running operation, `interrupted`, or `idle`.

For `resume`, call `send_message_to_thread` on the same task with no model or reasoning override:

```text
[codex-task-watchdog:resume] <ISO timestamp>
当前回合刚被中断。请在 same task、same path、same model 中继续。先 inspect the last tool or command result，并检查相关文件修改时间、磁盘产物和最后可确认检查点；不要重复已完成工作，也不要重跑可能产生重复副作用或费用的步骤。先发一条证据化进度，再继续推进。
```

If no task qualifies, finish silently. Report only nudged, renudged, pause-requested, interrupted, or resumed task IDs; evidence-conflicted skips; session files above 150 MB; or watchdog errors.

## Absolute prohibitions

- NEVER call `create_thread`, `fork_thread`, `handoff_thread`, `set_thread_archived`, or any task creation, migration, handoff, archival, or deletion tool.
- NEVER delete or compress sessions, rollouts, SQLite files, caches, attachments, or memory data.
- NEVER restart or kill Codex, its child processes, or networking tools.
- Never change another task's model, reasoning effort, goal, permissions, configuration, path, or business files.
- Never perform the other task's implementation, generation, publishing, paid calls, or cleanup.

## Common mistakes

- Treating `active` alone as proof of a stall: require `read_thread` and session evidence.
- Sending a message while a running tool or external operation is still progressing: skip instead.
- Counting watchdog messages as substantive progress: ignore their markers when measuring stall age.
- Repeating the ordinary nudge in one stall cycle: nudge once, then use only the timed `renudge` action while a manual pause remains unacknowledged.
