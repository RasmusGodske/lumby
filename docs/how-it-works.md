# How Lumby Works

## Overview

Lumby is a transparent wrapper. It runs your command exactly as you would, but adds smart diagnosis when things go wrong.

## The Flow

```
┌──────────────────────────────────────────────────────────────────┐
│  lumby -- your-command --with --flags                            │
└──────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│  1. EXECUTE                                                       │
│                                                                  │
│  Your command runs normally. Output streams to your terminal     │
│  in real-time - you see exactly what you'd see without lumby.   │
│                                                                  │
│  Meanwhile, lumby captures the output in the background.         │
└──────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│  2. CHECK                                                         │
│                                                                  │
│  Command finished. Did it succeed (exit code 0)?                 │
│                                                                  │
│  ✓ Success → Exit immediately with code 0                       │
│  ✗ Failure → Continue to diagnosis                              │
└──────────────────────────────────────────────────────────────────┘
                              │
                              ▼ (only on failure)
┌──────────────────────────────────────────────────────────────────┐
│  3. DIAGNOSE                                                      │
│                                                                  │
│  Lumby sends the captured output to Claude with a prompt:       │
│  "This command failed. What went wrong and how do I fix it?"    │
│                                                                  │
│  Claude analyzes the error and returns a concise diagnosis.     │
└──────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│  4. REPORT                                                        │
│                                                                  │
│  The diagnosis is displayed below the original output:          │
│                                                                  │
│  ════════════════════════════════════════════════════════════   │
│     Diagnosis                                                    │
│  ════════════════════════════════════════════════════════════   │
│                                                                  │
│  The test expects InvalidArgumentException but UserService      │
│  doesn't validate email format. Add validation at line 45.      │
│                                                                  │
│  ════════════════════════════════════════════════════════════   │
│                                                                  │
│  Lumby exits with the original exit code (so CI still fails).   │
└──────────────────────────────────────────────────────────────────┘
```

## Key Points

### Transparent

- Output streams in real-time (not buffered)
- Exit codes are preserved
- Works with any command

### Smart

- Only calls AI on failure (no overhead on success)
- Diagnosis is concise and actionable
- Can read source files for context if needed

### Configurable

- Control diagnosis verbosity
- Use custom prompt templates
- Configure via CLI flags, config file, or environment variables
