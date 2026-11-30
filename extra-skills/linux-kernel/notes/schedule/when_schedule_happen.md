# When scheduling happens
Like other familiar kernel mechanisms such as CPU frequency scaling, scheduling has three stages. **Set a flag**, **check the flag**, and **switch execution**.

For an overview, read the comment above `__schedule` in `kernel/sched/core.c`.

```cpp
/*
   * __schedule() is the main scheduler function.
   *
   * The main means of driving the scheduler and thus entering this function are:
   *
   *   1. Explicit blocking: mutex, semaphore, waitqueue, etc.
   *
   *   2. TIF_NEED_RESCHED flag is checked on interrupt and userspace return
   *      paths. For example, see arch/x86/entry_64.S.
   *
   *      To drive preemption between tasks, the scheduler sets the flag in timer
   *      interrupt handler scheduler_tick().
   *
   *   3. Wakeups don't really cause entry into schedule(). They add a
   *      task to the run-queue and that's it.
   *
   *      Now, if the new task added to the run-queue preempts the current
   *      task, then the wakeup sets TIF_NEED_RESCHED and schedule() gets
   *      called on the nearest possible occasion:
   *
   *       - If the kernel is preemptible (CONFIG_PREEMPTION=y):
   *
   *         - in syscall or exception context, at the next outmost
   *           preempt_enable(). (this might be as soon as the wake_up()'s
   *           spin_unlock()!)
   *
   *         - in IRQ context, return from interrupt-handler to
   *           preemptible context
   *
   *       - If the kernel is not preemptible (CONFIG_PREEMPTION is not set)
   *         then at the next:
   *
   *          - cond_resched() call
   *          - explicit schedule() call
   *          - return from syscall or exception to user-space
   *          - return from interrupt-handler to user-space
   *
   * WARNING: must be called with preemption disabled!
   */
```
**When I was young, I missed the meaning of the song. By the time I heard it again, I was living it.**

The comment above explains the mechanism remarkably well.

Hats off to its author.

Before reading the code, consider an example with **a preemptible Linux kernel** (CONFIG_PREEMPTION=y).

There are two CPUs, 1 and 2.

CPU 1 is running **an ordinary task A**. CPU 2 places **an RT task B on CPU 1**, either by waking or migrating it.

CPU 2 compares the priorities of A and B. **If B has higher priority, it sends an interprocessor interrupt to CPU 1.**

A handles the interrupt, sets its own `TIF_NEED_RESCHED` if appropriate, and calls `schedule()` on the interrupt return path to switch itself out. This is the second rule described above.

In a non-preemptible kernel, CPU 2 sends no interrupt when B is queued on CPU 1. CPU 1 waits for a scheduling point.



