# Linux task priorities

The scheduler relies on `prio`, the dynamic priority.

This is the value that controls how the thread is scheduled. When rt_mutex changes RT priority, for example, prio and normal_prio can differ.

In that case, prio is the effective priority.

normal_prio reflects the task's baseline priority.

prio can reflect a temporary boost.

Changing prio can also change the scheduling class.

Priority inheritance can move a task from CFS to RT.

It can go from SCHED_OTHER to SCHED_FIFO.

A temporary RT boost is exempt from RT bandwidth throttling.

Check how the kernel determines whether an rt_rq is throttled.

This diagram can be extended to cover effective priority.

![image](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/ae4bb1da-ff94-4194-8b84-8c3fbed68aaf)

Dynamic priority uses the same range as normal_prio. The scheduler uses the dynamic value to make decisions.
