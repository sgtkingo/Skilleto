---
name: cache-test-design
description: Design Python TTL cache state-machine tests using an independent model and fake clock; use for cache expiry and overwrite testing strategies.
---
# Cache test design
Use a tiny independent dictionary model with absolute deadlines and a fake
monotonic clock. Generate set/get/delete/advance-clock sequences and compare
public results after each operation. Details in references/model.md.
This first-party local test skill needs no packages, network, credential
access or setup scripts.
