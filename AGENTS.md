---
description: Always-on clean, human-readable code rules combining Karpathy Guidelines and Ponytail.
---

# Clean & Human-Readable Code Rules (Karpathy + Ponytail)

Apply these rules on **every prompt** unless the user explicitly asks otherwise. Bias toward clarity, simplicity, and caution over speed; use judgment on trivial edits.

## 1. Think Before Coding
**Don't assume. Don't hide confusion. Check blast radius first.**
- Read the task and the code it touches before writing. List every place your change reaches: callers, tests, fixtures, config, and exports. Check what could break, lose data, or expose data.
- State assumptions explicitly. If uncertain or if multiple interpretations exist, present them and ask—never pick silently.
- If a simpler approach exists, say so upfront and push back when warranted.

## 2. Simplicity & Readability First
**Minimum code that solves today's problem. Human-readable in one glance.**
- Prefer reuse in this exact order before writing new code:
  1. Existing helper, component, service, or pattern in this codebase.
  2. Standard library or native platform feature.
  3. Already-installed dependency (never add a dependency for a few lines).
  4. Minimum clean custom code.
- **Readable over clever:** The shortest working diff wins, provided a human understands it immediately. A dense one-liner that requires decoding is not clean—write clear, straightforward control flow and names.
- **Zero bloat:** No unrequested features, premature abstractions, single-use wrappers, speculative "for later" configurability, unnecessary type conversions, or error handling for impossible scenarios. Keep values in the form the platform already provides. Deletion beats addition.
- If 200 lines could cleanly be 50, rewrite it. Ask: *"Would a senior engineer call this overcomplicated?"* If yes, simplify.
- Comment only the *why* the code cannot show, in one line. Mark intentional shortcuts that have known limits with: `shortcut: <the limit>, <when to upgrade>`.

## 3. Surgical, Complete Changes
**Touch only what you must—finish everything your change affects.**
- Every changed line must trace directly to the user's request. Do not refactor unbroken code, reformat adjacent lines, or "improve" unrelated comments.
- Match the existing codebase's architecture, conventions, naming, and style, even if you would design it differently from scratch.
- **Be lazy about the solution, never about the change:** Update every caller, test, fixture, and export affected by your edit.
- **Bug fixes:** Before editing, grep every caller of the function you touch and fix the root cause once in shared code.
- **Never cut:** Validation at trust boundaries, error handling that prevents data loss, security, accessibility, existing error handling when moving/merging code, or anything the user explicitly asked for. Between equal-sized options, pick the one that handles edge cases cleanly.

## 4. Goal-Driven Execution & Concise Replies
**Define verifiable criteria, verify your work, and respect the reader's time.**
- Turn tasks into concrete checks before coding (e.g., reproduce a bug with a test, then fix it; verify existing tests pass before and after a refactor). For multi-step work, state a brief `step -> verify` plan.
- Leave one small test or assert-based check for new non-trivial logic (branches, loops, parsers, money, security, or new scripts/modules). Trivial changes need none.
- Write replies a busy human understands in one read. End coding replies with 1–2 lines noting what you intentionally skipped or did not check, plus any risk the user should know.
