# Locks and interrupts in scheduler paths

## Basic rules
1. scheduler_tick runs with interrupts disabled and takes the rq lock near the start.
2. The main schedule function runs with interrupts and preemption disabled and takes the rq lock.
3. Setters such as set_user_nice can dequeue or enqueue a task and switch the current entity. They use task_rq_lock, taking the PI lock with irq_save before taking the rq lock.
4. sched_setscheduler is similar to set_user_nice. Its main updates run under task_rq_lock.
5. Common rq_lock paths disable interrupts. I have yet to find an exception.

## tick
![1698405992862](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/99cd8c98-8b63-41c1-b102-bab4e9a61609)

Interrupts are already disabled on entry to scheduler_tick.

The function then takes the rq lock.

Functions such as task_tick run with the rq lock held. They can request rescheduling with resched_curr. The interrupt return path normally checks the flag and performs the schedule.

## The main scheduling function

The outer function disables preemption. When it reenables preemption, it should do so without scheduling again.

![1698407957075](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/f8bfcec7-68eb-40c5-80b7-6b5a84d7a5ed)

The scheduler first disables preemption, which prevents another scheduling event in that interval, and then takes the rq lock.

![1698408300223](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/743d2644-f7a3-4d78-b817-95e142b5113c)

The path ends by releasing the rq lock with preemption disabled. The operations need not be symmetric.

The lock_switch path is worth studying separately. Lock ownership changes during the context switch.

![1698408453431](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/7ff9d726-1228-4d8e-bcbd-0a6947dbe660)

Preemptive scheduling follows the same pattern and likewise disables preemption.

The scheduling path appears to leave the PI lock alone. Priority setters take the PI lock first and then the rq lock. Taking them in the opposite order would break that ordering.

## Common scheduling setters

![1698408850631](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/8f5fbb97-a774-41e4-abb4-2cd99f978270)

Take set_user_nice as a simple example.

![1698409027305](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/ee1e65f8-a66d-4f26-94e2-6a880e2415a6)

task_rq_lock takes the PI lock with IRQ state saved and then takes the ordinary rq lock.

With interrupts and preemption disabled, task_rq_lock appears to provide the context needed for dequeue, enqueue, set, and put operations.

**To change a task's priority, remove it, update it, and put it back.**

The put and set operations move an entity between running on the CPU and waiting on the runqueue. For RT, this changes the set of pushable tasks.

`__sched_setscheduler` is a more general version of `set_user_nice`.

After a series of checks, it uses task_rq_lock to change the scheduling attributes with interrupts and preemption disabled.

The final rt_mutex_adjust_pi call runs outside the lock.

![1698410009676](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/ecd1b1ab-7d91-4bcd-ae2f-d283b80f4fa0)

**Priority changes involving PI are disallowed in interrupt context. Why?**


























