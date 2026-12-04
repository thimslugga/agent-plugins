# RT group scheduling
The RT group scheduling option is usually disabled. Few articles explain it clearly, especially the rt_bandwidth part.

## RT group scheduling basics
<img width="757" alt="8a7b9d4eb346e19de0de7b14a3785c9" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/ce0d9fc9-5313-449a-8418-d74ce3f69a00">

The overall structure resembles CFS.

Several details matter.
* The top-level group_entity has a **NULL parent**. The parent would be a sched_rt_entity, and root_rt_rq has no entity of its own.
* A group_entity is queued at priority A like a task_entity. This means **the highest priority of any entity in the group is A**. No other entity can have a higher priority. In the diagram, A is 98.
* The group rt_rq instances are nested under top_rt_rq through each group's my_q.

### Pick path
### Enqueue and dequeue paths

## How rt_bandwidth works
### Runtime consumption
### Runtime replenishment
The RT bandwidth replenishment logic is the hardest part to follow.

Read it from the task group's perspective. Each task group has its own rt_bw, which can manage eight runqueues in this example.

The mechanism uses an hrtimer.

**Bandwidth control starts when an RT task in the group begins running.**

RT bandwidth can start from two paths.
1. inc_rt_group in the enqueue_rt_entity path.
2. do_start_rt_bandwidth in the update_curr_rt path.

The first is straightforward. The second needs more explanation.

#### Starting bandwidth control on enqueue

<img width="671" alt="1698162072754" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/2b47b8a6-2bc7-47d2-b1fe-4a7955f03474">

This is where bandwidth accounting usually starts. It is useful once the runqueue has RT work. A runqueue with only CFS work needs no RT accounting.

<img width="664" alt="1698162147471" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/5babf155-d943-4769-a2e7-0f51435bde48">

The code first checks whether bandwidth control is disabled or the bandwidth object bound to the group has unlimited RT runtime. In either case, it returns.

<img width="686" alt="1698162236894" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/44dd56bc-6f61-476b-bcba-ca52b988dc62">

`rt_period_active` indicates whether the RT enforcement period is active. It covers repeated intervals of running and throttling. It is cleared when all CPUs are RT-idle.

That makes it easy to reach the code that starts an inactive period in common workloads.

hrtimer_forward_now and hrtimer_start_expires first trigger an expiry so the timer can clear old runtime.

The rt_period_timer callback is `sched_rt_period_timer`.

<img width="811" alt="1698163198521" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/35eacdbc-c2be-4d16-9a92-be7818524ea9">

Look at its for loop.

**The callback normally runs because the timer has expired, which usually means there is already an overrun to process.**

Here is what hrtimer_forward_now does.
* If the timer has expired, advance its next expiry by one period.
* If the timer has yet to expire, return without advancing the expiry.

In practice, the timer has usually expired.

After advancing the timer, call `do_sched_rt_period_timer` to replenish the RT runqueues.

The function also checks whether the RT-idle conditions are met.

`do_sched_rt_period_timer` is long but follows a simple sequence.
1. Update rt_runtime in case the bandwidth setting changed.
2. Balance rt_runtime by borrowing from other runqueues.
3. Clear spent time from rt_time. Replenishing the budget means removing previously charged time.
4. Finish replenishment, for example by putting the rt_rq back on its parent queue.

Return whether the runqueues are RT-idle.

#### Starting bandwidth control after exceeding runtime
<img width="776" alt="1698164030844" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/8bf05256-fb60-40c0-a932-7424b4a8384e">

An RT task is already running here, so the period is usually active and this path rarely starts it.

<img width="753" alt="1698164109144" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/1078d464-7af8-420c-af10-03f720126d72">

The comment here explains the exception.
DL consumes RT runtime without replenishing it. The analogy in these notes is a man who sleeps with someone else's wife and leaves her husband to pick up the pieces. Her affection is limited, so the husband might miss out on sex while still paying for her upkeep.

The husband keeps paying the other man's bill.

The sequence is straightforward once you see who consumes the budget and who replenishes it.



























