# Notes on RCU

## History
RCU entered the Linux mainline in 2.5.x to improve performance in read-mostly workloads.

## When to use it
RCU suits read-mostly workloads. As a rough estimate, think of workloads where writes account for under 10% of operations.

## How it works at a high level
RCU stands for Read-Copy-Update, though the name takes some unpacking.

Think of read-copy as **the possibility of reading from a copy of the data**.

Think of copy-update as **making a copy before updating the data**.

**Readers and writers can proceed without waiting for each other.**

That allows more concurrency in the critical section and improves performance.

A reader can start reading right away. It may get the new data or the old data, where **data means the memory the pointer refers to**.

To update the data, a writer makes a copy, modifies it, and **publishes** the copy so readers can pick it up.

After publishing the new data, the writer can reclaim the old data when it is safe.

The two roles do different amounts of work.

The `reader` just reads.

The `writer` goes through these stages.
* copy
* update
* publish

The writer can reclaim the old data itself or delegate that work to a `reclaimer`.

This last stage is **reclamation**.

The concurrency rules are as follows.
1. Readers can run concurrently with other readers.
2. Readers and writers can run concurrently.
3. Writers need locking to synchronize with other writers.
4. Writers and reclaimers can run concurrently.

## Roles and terminology
There are three roles.

* Reader. Reads the data.
* Updater. Updates the data.
* Reclaimer (remover). Reclaims the old data after an update.

Two more concepts matter.

* Grace period (GP). The interval between publishing new data and being able to reclaim the old data safely.
* Quiescent state (QS). A point at which a CPU is known to be outside a read-side critical section. In Linux, a scheduling event or a tick that finds the CPU in userspace typically indicates that the CPU has passed through a quiescent state.

![34c29a647d5abcb10a1f518ccdeb3cc](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/23df6db6-9e9d-4f92-83cf-e47bcac1dbdd)

The diagram shows how RCU works at a high level.

* Four readers carry out read operations over time, and the operations vary in length.
* An updater runs concurrently, so readers may get either the old value (gray) or the new one (white). The gray boxes all read the same old value regardless of border thickness.
* `rcu_assign_pointer` is the turning point in the removal phase. In this diagram, a `rcu_dereference` before the assignment sees the old data and one after it sees the new data.
* Before deleting the old data, call `synchronize_rcu`. It waits for readers already in their critical sections to leave. `waiting_readers_to_leave` would be a more descriptive name. This wait is the grace period.
* Once the grace period ends, no thread still holds a reference to the old data, so it can be freed safely. Look at the thick-bordered gray boxes in the diagram. Readers care when `rcu_assign_pointer` runs. The timing of reclamation can vary.

The behavior of **an ideal RCU implementation** would look like this.
* Readers get the old or new data **depending on whether the read happens before or after the updater publishes the new value**.
* Once the new data is published, new reads see it. **Free the old data as soon as all readers of it finish.**

That is the idealized model.

The kernel implementation is more involved.

The complete RCU mechanism is subtle and takes work to reason through.

The hardest part is reclamation. Finding a grace period that is both safe and as short as possible matters for reclamation efficiency.

A slight delay in reclamation is usually fine.

If every CPU passes through a quiescent state after a grace period starts, can we conclude that all earlier readers have finished?

What purpose do rcu_read_lock/unlock serve if scheduling or the tick already identifies quiescent states?

Here, rcu_read_lock/unlock keeps the read-side critical section from entering the scheduler, which lets the scheduler and tick identify quiescent states.
  
## Usage
## Open questions
## Implementation
## Reference
[whatisRCU](https://www.kernel.org/doc/html/next/RCU/whatisRCU.html)
