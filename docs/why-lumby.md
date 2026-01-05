# Why Lumby Exists

## The Problem

When commands fail, understanding *why* they failed takes time and mental effort:

1. **Reading through output** - Test failures, build errors, and stack traces are often verbose
2. **Finding the root cause** - The actual problem is buried in noise
3. **Context switching** - You were focused on your task, now you're debugging

This is especially painful when using AI coding assistants like Claude Code. When a command fails, the AI spends significant context window analyzing the failure - tokens that could be better spent on your actual task.

## The Solution

Lumby wraps any command and automatically diagnoses failures:

```
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│   You run:  lumby -- php artisan test                       │
│                                                             │
│   1. Command runs normally (you see output in real-time)    │
│   2. If it succeeds → done, exit 0                          │
│   3. If it fails → AI analyzes the output                   │
│                  → Shows you a concise diagnosis            │
│                  → Exits with original exit code            │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

## Benefits

### For Developers

- **Faster debugging** - Get a diagnosis instead of reading through logs
- **Less context switching** - Stay focused on your task
- **Works with any command** - Tests, builds, migrations, anything

### For AI Assistants

- **Saves context window** - Pre-analyzed failures mean fewer tokens spent debugging
- **Better responses** - AI can act on the diagnosis immediately
- **Longer sessions** - More context available for actual work

## The Name

**Lumby** is short for **Lumbridge** - the starting town in Old School RuneScape where players respawn after dying.

When your command "dies" (fails), you respawn at Lumby with knowledge of what killed you.
