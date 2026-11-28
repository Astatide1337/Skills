---
name: principle-own-the-invariant
description: Locates enforcement when callers share durable state, retries or validation.
disable-model-invocation: true
---

# Own the invariant

Find the owner that can enforce the rule across every caller and failure path. Trace ordinary success, a denied operation and a retry or partial failure where relevant. Put enforcement at the boundary that controls the state and keep caller inputs compatible. Check both the rejected operation and an allowed control so blanket denial cannot pass.
