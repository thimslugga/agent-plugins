# Two questions about RT bandwidth

## 1. Why start bandwidth accounting again when rt_time_exceeded runs?
![1698285233577](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/d9b7a1ac-e789-4f03-ae33-3e05f4247eed)

When an RT task is running on a CPU, the RT period would normally already be active. Forcing the replenishment hrtimer to start here seems redundant.

The change was introduced in commit 268f35245650.

![1698285476179](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/026b63d4-f266-4c20-a999-9ad02d325c1c)

The main point is that **if rt_runtime is INF, the period never becomes active**, even when an RT task is enqueued.

Suppose rt_runtime is suddenly capped at 0.95 s.

**The period was inactive and the replenishment hrtimer never started**, so the RT task would stay throttled.

## 2. Why expire the timer immediately when start_rt_bw runs?

![1698285842591](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/d510c697-d0b3-48f6-bcab-fbc2340baf92)

This came from commit c3a990dc9fab59, `sched/rt: Kick RT bandwidth timer immediately on start up`.

DL tasks add time to rt_rq->rt_time. If a CPU only runs DL tasks, rt_rq->rt_time stays high.

The first RT task would then be throttled as soon as it starts running.

Let the timer run its expiry callback as soon as an RT task is enqueued so it can clear the old runtime.










