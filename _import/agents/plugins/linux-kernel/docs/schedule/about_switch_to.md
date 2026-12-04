# About switch_to

## 1. Why look at switch_to?
A thread can enter the scheduler for many reasons.

Futex waits and synchronous Binder calls are examples.

These paths can reach `__schedule`.

See [the main scheduler path](https://github.com/Rust401/OS-kernel-dev-config/blob/main/notes/schedule/key_path_schedule.md) for the core of `__schedule`.

Its main job is to **pick next and switch to it on the CPU**.

How does the CPU start running the new task?

The path goes through `context_switch`.

The central operation in `context_switch` is `switch_to`.

## 2. switch_to

`switch_to` is the point where the CPU changes contexts.

```txt
AAA

switch_to

BBB
```

Consider this sequence as seen by one CPU.

At AAA, before switch_to, the CPU is using `prev`'s stack.

switch_to restores next's stack and registers.

At BBB, the CPU is using next's stack.

**The switch includes the entire call stack, including the kernel stack.**

From the task's perspective, execution is continuous.

```txt
AAA1

switch_to (task switches off the CPU and later resumes without observing the switch)

AAA2
```

From the task's perspective, AAA1 and AAA2 **run on its own stack, possibly on two different CPUs**.

The task appears to enter the kernel and return **without interruption**.

It unwinds the same call stack it entered on, then returns to userspace.

The task sees a continuous stack. Inside context_switch, last overwrites prev after switch_to, but the task cannot observe the scheduling gap at switch_to.

## 3. Questions
### From the CPU's perspective, what are prev and next before and after switch_to?

Suppose the CPU switches from A to B.

* Before the switch, the CPU still uses the current task's stack.
prev is curr, which is A.
next is the task selected to run, which is B.

* After the switch, the CPU uses the incoming task's stack, which is B's.
prev was curr when B switched out, so it starts as B. **Inside context_switch, last overwrites it with the task that just ran on this CPU, which is A. When context_switch returns, prev in the caller is still B.**
next is the task B switched to when B last stopped running. In this example it is A.

### Are prev and next in context_switch the same as in __schedule?

They can differ. Inside `context_switch`, last overwrites prev with the task that ran on this CPU immediately before the current switch.

## 4. Reference
[Wowo Tech on process switching](http://www.wowotech.net/process_management/context-switch-arch.html)





