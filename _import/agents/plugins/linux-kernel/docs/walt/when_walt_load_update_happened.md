# When WALT updates load
## Motivation
When reading a trace, a common question is whether a task **waking, running for a long time, or migrating** will **raise the CPU frequency**.

Frequency increases often follow **changes in load**.

To understand when that happens, look at **when WALT updates its load estimates**.

## Update triggers
`walt_update_task_ravg` is the entry point for WALT load updates.

Start with its call sites.

![1669081982904](https://user-images.githubusercontent.com/31315527/203197627-7aad4f8b-2928-43ec-888b-1d4e79d15dca.png)

The call sites include `__schedule`, `tick`, `try_to_wake_up`, `walt_irq_work`, `transfer_busy_time`, `cpufreq_notifier_trans`, `fixup_busy_time`, and `walt_sched_account_irqend`. They fall into the following event types.

![823120ceb7728c757ca03e21072f8bb](https://user-images.githubusercontent.com/31315527/203198858-4236ec37-97da-4e11-aed4-6ddd4b9d84d5.png)

The six events cover switching onto a CPU, switching off, waking, migrating, updating runtime, and updating interrupt time.

Each trigger works as follows.

### __schedule

![1669082969343](https://user-images.githubusercontent.com/31315527/203199986-e94ceab5-5c9c-4288-b555-733074189fcb.png)

After picking the next task, update WALT load before the context switch.

![1669083093653](https://user-images.githubusercontent.com/31315527/203200220-69378990-5a2e-412c-b450-ee5b74fc3738.png)

If the next task differs from the current task, update prev with `PUT_PREV_TASK` and next with `PICK_NEXT_TASK`. **Why update next here if it was already updated when it last switched off the CPU?**

If the same task continues running, issue a `TASK_UPDATE`.

**Does every load update change CPU frequency?** Only some paths do.

In the `__schedule` path, xx_schedutil handles a frequency update after the load update.

### scheduler_tick

![8c10147a8fd887abeeee79e6ab3e804](https://user-images.githubusercontent.com/31315527/203208400-bf529742-a07b-417a-b198-882e3b58f848.png)

At the tick entry point, update the load first.

![1669089106898](https://user-images.githubusercontent.com/31315527/203217074-4b1993f1-c8ee-4489-bd4f-77a330bfe0dc.png)

A tick uses a regular `TASK_UPDATE`.

If the tick also leads to scheduling, the `__schedule` path runs as well.

With xx_schedutil, the tick also triggers a frequency update.

### try_to_wake_up

![3f6ec521371b9b1ac687a18ecd50382](https://user-images.githubusercontent.com/31315527/203217789-74425927-e9a8-4391-92e1-0aa42137978a.png)

Update load before selecting a runqueue for wakeup.

![1669089577855](https://user-images.githubusercontent.com/31315527/203218034-04244ef7-8b18-4e5f-b9a6-220543fa02b8.png)

The waker updates itself with `TASK_UPDATE` and the task it is waking with `TASK_WAKE`.

### walt_irq_work

![1669097950892](https://user-images.githubusercontent.com/31315527/203239550-46c766d5-1560-4f08-a8be-51626d0db02b.png)

The end of `update_task_ravg` can queue `walt_irq_work`. It acquires all CPU runqueue locks and runs `update_task_ravg` using `TASK_UPDATE` on each CPU.

Window rollover is the only event that queues walt_irq_work, which prevents recursive queueing.

![1670916696948](https://user-images.githubusercontent.com/31315527/207253541-7e4e0ab2-1454-4827-8e2d-5be7727820c1.png)

If the next window has yet to start when `update_task_ravg` runs, return immediately.

If the window has rolled over and the update still needs handling, queue `walt_cpufreq_irq_work` in hard IRQ context.

The key operation is `atomic64_cmpxchg(a, b, c)`.

It compares the value at a with b.

If the values are equal,

it stores c at a.

If the store succeeds,

it returns b.

In this case, if `walt_irq_work_lastq_ws` equals `old_window_start`, **IRQ work has yet to be queued for the new window**.

Update `walt_irq_work_lastq_ws` to the new `wrq->window_start`.

Then queue `walt_cpufreq_irq_work`.

**`walt_cpufreq_irq_work` only runs on window rollover in this path.**

### transfer_busy_time

![1669101722252](https://user-images.githubusercontent.com/31315527/203250419-2dc50407-bb74-4683-8c27-1859ffecc250.png)

This function fixes up group load when a thread joins or leaves a group.

Use `TASK_UPDATE` first for the runqueue's curr, then for the thread about to join or leave.

### cpufreq_notifier_trans

![79e9256c6069db06abd9b1722a96b1a](https://user-images.githubusercontent.com/31315527/203255198-84765b3e-0e8d-46bc-a40d-387284658e8e.png)

When the frequency is about to change, issue `TASK_UPDATE` on every CPU in the affected CPU's cluster.

### fixup_busy_time

![1669103424048](https://user-images.githubusercontent.com/31315527/203256070-a37c86f6-186e-4cbd-af1d-02d0d40f6de3.png)

Migration requires a load update.

First, use `TASK_UPDATE` for curr on the migrating task's current CPU.

Then use `TASK_UPDATE` for curr on the destination CPU.

Finally, apply `TASK_MIGRATE` to the migrating task on its current runqueue.

In short, update curr and p on the source CPU and curr on the destination.

### walt_sched_account_irqend

![28c3a305e58388d599f41b32d74c455](https://user-images.githubusercontent.com/31315527/203260911-0ee2e115-268e-4081-a9c8-a3003f5440a2.png)

Use `IRQ_UPDATE` to account for interrupt load.

## Questions
### Which events update per-task load?
`account_busy_for_task_demand` decides.
![8c7d9dcdff9548cd4330e330e895638](https://user-images.githubusercontent.com/31315527/203496177-2782f78a-03a6-4f6a-81c9-84220fbe1332.png)

* Skip the idle task.
* Skip a task that just woke.
* When switching from idle to the next task p, skip p. If the CPU was idle, p was apparently not waiting to run.
* A normal pick or migration counts runnable time.
* A normal task_update counts curr and tasks on the runqueue. It skips tasks off the runqueue.
### Which events contribute to CPU busy time?
`account_busy_for_cpu_time` decides.
![1669107295232](https://user-images.githubusercontent.com/31315527/203269655-ad712f79-510f-4eb2-8278-04060e202203.png)

* When switching away from idle, updating idle, or handling an interrupt during idle, count **interrupt time** or **I/O wait time** as load.
* Skip tasks that just woke up.
* Count a non-idle task that just switched off the CPU, or an update triggered by an interrupt.
* For a regular task update, count the CPU's curr. If the task is waiting runnable, count its wait time only with `SCHED_FREQ_ACCOUNT_WAIT_TIME` enabled.
* For migration or picking the next task, `SCHED_FREQ_ACCOUNT_WAIT_TIME` likewise decides whether to count the task's time toward runqueue load. Before migration, the task may have waited on the source CPU. Before `pick_next_task` selects it, it may have spent time ready on the runqueue. Counting that time before the switch captures demand the CPU had yet to serve.

If the event does not contribute to runqueue load, update_cpu_busy_time returns.

### How does execution time become load?

![1669118580243](https://user-images.githubusercontent.com/31315527/203309224-8a630639-8841-4f50-b650-bce50069cada.png)

`scale_exec_time` scales the time.

![e6fee613bed71f6db08e1881447e5b5](https://user-images.githubusercontent.com/31315527/203309499-fe3e402c-8a77-4d43-81f8-facc94487b3c.png)

It multiplies the time by a factor computed as follows.

![1669118739778](https://user-images.githubusercontent.com/31315527/203309700-88be2cc9-b27c-4ce4-9e81-a536ab4594ec.png)

`update_task_rq_cpu_cycles` updates `task_exec_scale` at the beginning of each `update_task_ravg`.

Multiply the ratio of cycles actually used to the maximum cycles this CPU could run in the interval by the CPU's normalized capacity.

That applies two scaling factors.

* This CPU's capacity relative to that of the most capable CPU.
* This CPU's current frequency relative to its maximum frequency.

For example, a task that fills a window on a big CPU (capacity = 1000) at its maximum frequency (3000 MHz) contributes 1 to the CPU's load.

A task that fills a window on a medium CPU (capacity = 500) at half its maximum frequency (2000 * 0.5 MHz) contributes (500 / 1000) * 0.5 = 0.25.

The values 1 and 0.25 are the tasks' **absolute contributions** on the same scale.

### What does load represent?
At its core, load reflects **how many useful instructions it takes to complete the task**.

On a particular CPU, this can be expressed as **how many cycles the task needs**.

From there, consider **how much energy the CPU needs to finish the task**, or its **energy cost**.

That energy cost assumes no deadline. A deadline may require using more energy to finish sooner.

### Do the windows roll over at the same time on every CPU?
Yes.

### How does load update from the task's perspective?
See the discussion of mark_start below.

### How does load update from the runqueue's perspective?

Tasks come and go. Runqueue load drives frequency changes. The `update_task_ravg` declaration shows its inputs.
```c
static void walt_update_task_ravg(struct task_struct *p, struct rq *rq, int event, u64 wallclock, u64 irqtime);
```
An update identifies the task, runqueue, triggering event, time, and whether it is accounting for an interrupt.

These inputs determine whether the interval counts toward task load and whether that change also updates the runqueue.

A task can be **running on the runqueue**, **waiting on the runqueue**, or **off the runqueue**.

### How is wts->mark_start updated?

![3ba1e674a0096e37f235c81a50d7bf4](https://user-images.githubusercontent.com/31315527/203498150-fc58e9c5-c041-4eff-a30e-6a854a2f5d4e.png)

Each `update_task_ravg` call ends by updating the `task`'s `mark_start`.

Consider a concrete example.

A task starts running 5 ms into a window, runs until 10 ms, sleeps for 5 ms, and then runs for 3 ms.

The running intervals are [5, 10] and [15, 18].

Assume the task wakes and is enqueued shortly before 5 ms.

A `TASK_WAKE` event updates its load and sets mark_start to the wakeup time.

Just before it runs, the CPU switches from `curr` to the task. The `PICK_NEXT_TASK` event sets mark_start to the time of the pick.

The task runs until a tick triggers `TASK_UPDATE` and updates mark_start again. The interval from `PICK_NEXT_TASK` to `TASK_UPDATE` generally counts toward both task and runqueue load.

When a context switch takes the task off the CPU, it either stays runnable or blocks. The `PUT_PREV` event updates mark_start again. The interval between `TASK_UPDATE` and `PUT_PREV_TASK` counts toward both task and runqueue load.

Suppose the task stays runnable after being switched out and then **migrates to another CPU**.

Migration first updates curr on the old and new CPUs. It then updates p's load on the old CPU with `TASK_MIGRATE`. The interval from `PUT_PREV_TASK` to `TASK_MIGRATE` is runnable time. In this case, it counts toward task load only.

The migration goes through fixup_busy_time. After updating the load metrics, `inter_cluster_migration_fixup` adjusts runqueue load to account for the task moving.

![64823429f7b6bb14efe25d255a90997](https://user-images.githubusercontent.com/31315527/203720088-71105bcb-12ac-4601-8deb-1b48708725b2.png)

### Why do enqueue and dequeue skip their own load updates?

Enqueue. The task is migrating or waking. Both paths can call set_task_cpu, which calls `fixup_busy_time`.

Dequeue. The task is going to sleep or migrating. For sleep, the running interval ends without a subsequent runnable interval. `PUT_PREV_TASK` accounts for it and the next wakeup performs the next update. For migration, `fixup_busy_time` has already updated the load.

### Which variable does WALT use for load balancing?

## Additional notes
`inter_cluster_migration_fixup` is what transfers a task's load when it migrates.

The frequency path uses `prev_runnable_sum`. This excludes time spent waiting runnable and differs from cumulative_runnable_xxx.

# Approaches
# Insights
# Opinions
