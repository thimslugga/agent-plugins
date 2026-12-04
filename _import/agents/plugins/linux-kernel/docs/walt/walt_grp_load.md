# WALT group load
## Overview
Without groups, WALT tracks load at two levels, the task and the runqueue.

Groups make the model and the implementation more complicated.

There are two ways to think about where a group fits in this model.

* Groups and tasks both contribute load to runqueues.
* Groups and runqueues both receive load contributions from tasks.

The current implementation is closer to **the second model**.

A `task` is treated differently once it joins a group.

It still runs on a runqueue and its per-task load is calculated as usual. Its load contribution goes to its group.

To see how group load is calculated, follow a **task that belongs to a group** through these events.

1. A regular update using `update_cpu_busy_time`.
2. Joining or leaving a group using `transfer_busy_time`.
3. Migrating to another CPU using `fixup_busy_time`.

## Detailed accounting

### Joining or leaving a group with `transfer_busy_time`

![1670919820864](https://user-images.githubusercontent.com/31315527/207263672-87bf1b58-f986-4f08-8d71-faa30e0164ab.png)

The call chain reaches this function when a thread joins or leaves a group.

transfer_busy_time(rq, grp, p, ADD_TASK);

Start with the function declaration.

This function runs when a thread changes groups.

The main inputs are
* the task p
* p's current runqueue
* the group to join
* the event type

Which runqueue does the function use if the task joins a group while asleep?

The following describes the main steps.

#### Joining a group

Joining a group **moves the task's load contribution from the runqueue to the group**.

Transfer sequence
1. Subtract the task's `prev_window_cpu[cpu]` and `cur_window_cpu[cpu]` from the runqueue's `prev_runnable_sum` and `current_runnable_sum`, respectively.
  * Use the per-CPU values. wts->prev/curr_window can include contributions from more than one CPU.
  
&nbsp;

2. Run `update_cluster_load_subtractions` to collect the task's contributions to other CPUs in the same cluster for the two tracked windows. Apply them later.
  * The tracked windows are the previous and current windows.
  * Step 1 removes the contribution only from the task's current runqueue. **The other runqueues in the cluster still have contributions from the task, and their load is awkward to update here.** Record those contributions for later subtraction.
  * walt_irq_work runs in a context where it can acquire the runqueue locks and use `account_load_subtractions` to update the previous and current window accounting on the other CPUs in the cluster.

&nbsp;

3. Add the task's `prev/curr_window` load for the two tracked windows to the group.
  * The group receives the task's entire load contribution.
  * The runqueues may still hold some of that load until rollover. The intermediate total therefore counts some contributions twice.

&nbsp;

4. Reset the task's `prev/curr_window_cpu` for the tracked windows to reinitialize its load distribution.
  * This updates bookkeeping that has little effect on this path.

&nbsp;

Think of it as a bank transfer.
* A person has eight accounts at each of two banks, A and B. All the money belongs in one bank at a time.
* For a transfer from A to B, take the money out of A1 immediately and record deductions for the other accounts. Credit all of A's money to B. Until bank A settles the remaining deductions, **the total across both banks is temporarily too high**.
* When a task joins a group, the money that was spread across eight accounts is consolidated in the current account.


#### Leaving a group

Leaving a group reverses the transfer, moving **the task's load contribution from the group back to the runqueue**.

In the bank analogy, this moves the money from B back to A.

Transfer sequence
1. Subtract the task's `curr/prev_window` from the group's `current_runnable_sum` and `prev_runnable_sum`, respectively.
  * Leaving uses the aggregate window values.
  * One possible explanation is that the load is aggregated when the task joins. Think of bank B holding the money in one account, so the transfer back to A debits that account in full.
  
&nbsp;

2. Zero `prev/curr_window_cpu[i]` for all CPUs.
  * The reason is unclear. It relates to `inter_cluster_migrations`, and the implementation's explanation says the per-CPU values are inaccurate.

&nbsp;

3. Add the task's `prev/curr_window` load for the tracked windows to the runqueue.
  * This returns the task's contribution from the group to the runqueue.

&nbsp;

4. Reassign the task's `prev/curr_window_cpu` for the tracked windows to reinitialize its load distribution.
  * In the analogy, gather whatever money may be spread across bank B's accounts and deposit it into one account at A.

&nbsp;

Back to the bank analogy.
Even if the money has spread across several accounts at B over time, move the entire amount to A and put it in one account.
This transfer avoids an inflated intermediate total.


### CPU migration with `fixup_busy_time`

The call chain is set_task_cpu => fixup_busy_time.

![1670979018111](https://user-images.githubusercontent.com/31315527/207477307-8ada7b3d-cf8b-41e3-8a07-ae14e9b673e4.png)

The main update follows.

### Migrating a task that belongs to a group

Remove the task's load from the group accounting on src_rq and add it to dest_rq. The task's own bookkeeping stays in place.


```
A runqueue's grp_time sums load from all tasks on that runqueue that belong to any group. Contributions can come from several groups.
```

After the transfer, `walt_migration_irq_work` handles deferred accounting such as load_subtractions.

Most CPU migrations involve tasks without a group.

### Migrating a task without a group

This path calls `inter_cluster_migration_fixup`.

A move within the same freq_domain (cluster) requires no further fixup here.

```
This explains what prev/curr_cpu_window tracks.
A move within a cluster leaves the task's per-CPU bookkeeping as it was.
If a task has run on several CPUs in cluster 0, it may have data in multiple entries of prev/curr_cpu_window[0-3].
When it moves from cluster 0 to cluster 1, the contributions in prev/curr_cpu_window[0-3] move together.
```

The remaining steps resemble joining a group.

* Aggregate the task's bookkeeping into wts->prev/curr_cpu_window[new_cpu].

* Add wts->prev/curr_window, the aggregated load, to dst_rq.

* Subtract the task's prev/curr_cpu_window[src_cpu] contribution from src_rq. This uses the source CPU's individual value.

* Clear the task's prev/curr_cpu_window[src_cpu].

* update_cluster_load_substraction records the remaining adjustments for the next irq_work.

The totals reconcile when irq_work applies the deferred adjustments.

### Why does WALT track wts->prev/curr_window_cpu?
* To remember the task's load contribution to each CPU.
* **To prevent sudden per-CPU load changes on group joins or inter-cluster migrations**, which can cause mismatched totals or inaccurate frequency and load-balancing decisions.
* Removing the fields may be possible, but **accounting precision, frequency selection, and load balancing could suffer**. Evaluate the CPU cost first.

## Example diagrams
1. Migration within one cluster (ungrouped task)

![1676614889848](https://user-images.githubusercontent.com/31315527/219565080-39313d0b-291d-4bed-ad64-190889e05f11.png)

* The task moves from CPU 1 to CPU 2 within the cluster.
* The recorded CPU duty cycle and the distribution of cycles stay the same. **New contributions go to the destination CPU.**
* Per-CPU accounting runs before `inter_cluster_migration_fixup`.

2. Migration between clusters (ungrouped task)

![1676614856360](https://user-images.githubusercontent.com/31315527/219564983-e9f005af-9a9b-4b10-a71b-4ed9ab7a3cb7.png)


* The task moves from CPU 3 to CPU 4.
* The load from cluster 0 is added to CPU 4 together.
* The contributions on CPUs 0–2 are subtracted during walt_irq_work.
* CPU 3 drops only the task's contribution to CPU 3 in the tracked windows.
* CPU 4 receives all the task's load from cluster 0 for the tracked windows.
* The totals reconcile after walt_irq_work runs.

3. Migration within one cluster (grouped task)
![1676615919994](https://user-images.githubusercontent.com/31315527/219568340-df55d3cf-1ca8-4eb9-a949-9f3b67be3951.png)

* The task moves from CPU 1 to CPU 2 within one cluster. Its load is tracked in group accounting.
* Move the task's entire load for the tracked windows from CPU 1's grp_time to CPU 2's grp_time. Why is the full transfer needed?

4. Migration between clusters (grouped task)
![1676617256045](https://user-images.githubusercontent.com/31315527/219572507-44c0800f-6560-4628-aa1a-17c89dc27a29.png)


* The task moves from CPU 1 to CPU 2 across clusters. Its load is tracked in group accounting.
* As in example 3, the task's contribution in the tracked windows moves directly to the destination CPU's grp_time.

5. Joining a group
![1676618750068](https://user-images.githubusercontent.com/31315527/219577912-2f444dd3-a543-4bda-a959-7088e18bc8d2.png)

* The task joins a group while on CPU 3 and stays on that CPU.
* Collect the task's contributions from the tracked windows across CPUs and put their sum in grp_time on the task's runqueue.
* As with migration, the deductions from CPUs 0–2 wait for walt_irq_work.
* The totals reconcile after walt_irq_work runs.

6. Leaving a group
![1676619517395](https://user-images.githubusercontent.com/31315527/219580907-aa7a54a9-8a16-4b2e-a784-f421753e7612.png)

* The task leaves a group while on CPU 3 and stays on that CPU.
* Gather the task's contributions in the tracked windows and assign them to its current CPU. The deductions on the other CPUs happen immediately without waiting for IRQ work.
* Return the task's full group load contribution to its current runqueue.

**Why not return each contribution to its original runqueue?**

**The per-CPU values are inaccurate.**

**When a grouped task migrates, it becomes hard to attribute its contributions to individual CPUs.**


