## Overview

This is an RT load-balancing optimization for servers.

It replaces the pull operation with a series of pushes triggered by IPIs.

The pushes run in sequence.

The pulling CPU sends an IPI to the first overloaded CPU in the rto mask. That CPU pushes its task and sends an IPI to the next overloaded CPU.

This reduces contention from taking two runqueue locks when **several CPUs lower their priority at once and call pull_rt_task against the same overloaded CPU**.


It mainly targets servers with many CPUs. This situation is rare on end-user devices.

IPI-based push adds three sources of overhead compared with pull.
1. find_lowest_rq
2. IPI overhead.
3. Extra work on an already busy CPU.

I usually prefer pull.

This can add overhead on end-user devices, so it is worth measuring there.

**Notes**:
* Pull triggers on priority changes and in pick_next_task.
* Push triggers in task_wake and on the tick.

## Example
Enqueueing a woken RT task calls `activate_task` and then `ttwu_do_wakeup`.

ttwu_do_wakeup calls `check_preempt_curr` and then `push_rt_tasks`.

![1676541215314](https://user-images.githubusercontent.com/31315527/219331196-ce407d2e-28a8-4541-a430-f5029fec920b.png)

![1676541242801](https://user-images.githubusercontent.com/31315527/219331319-73903579-98c9-4bd9-bbb3-cffa292ad85f.png)


## Reference
[PATCH-RT_PUSH_IPI](https://lore.kernel.org/lkml/20150318144946.2f3cc982@gandalf.local.home/)

[Real-time scheduling and load balancing](https://github.com/freelancer-leon/notes/blob/master/kernel/sched/sched_rt_load_balance.md)
