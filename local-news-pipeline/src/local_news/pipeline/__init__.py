# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Typed function per stage: ingest -> extract -> draft -> check -> store.

Each function takes a context and returns a typed result; no function calls
another stage directly. Orchestration lives in pipeline/run.py.
"""
