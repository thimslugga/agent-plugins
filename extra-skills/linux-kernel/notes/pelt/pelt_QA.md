# PELT questions and answers
## What do load, runnable, and running represent?
![1678240865672](https://user-images.githubusercontent.com/31315527/223600029-bac390d2-6598-48d1-8ee2-6894aa5113c4.png)

This function updates the load of a blocked entity. The `0, 0, 0` arguments are worth a look.

![1678240969794](https://user-images.githubusercontent.com/31315527/223600263-f2d0e612-7e3e-4d33-9669-2bd3cac4ff9c.png)

The three zeros correspond to `load`, `runnable`, and `running`.

The names describe three increasingly broad ways to look at a task's load.

Running tracks a task actually executing, measured by utilization.

The runnable metric includes time a task was ready to run and waiting for a CPU.

Load is the broadest measure. It accounts for residual pressure even when a task is no longer running.

![5e518d7b29f3784f51b24e8ca62b69c](https://user-images.githubusercontent.com/31315527/223602605-62096e97-ee71-4447-a6ed-110226e9398e.png)

The diagram above illustrates the distinction.

Entity updates pass different values for load, runnable, and running, so the accounting step increments only the applicable metrics.


## What do the load, util, and runnable sums and averages mean?

A `*_sum` is a weighted sum across historical windows. The corresponding `*_avg` divides that sum by a divider, which can be understood as the upper limit of the geometric series.

The `*_sum` fields are usually intermediate values. Other code usually consumes `*_avg`.

**Focus on `*_avg` and start with a task_se to keep the example simple.**

* `load_avg` includes runnable and running time and is **weighted** by `se_weight`.
* `runnable_avg` includes runnable and running time **without task weighting**.
* `util_avg` is **unweighted** and includes only running time.

Here is how the weighting works.

![1678006079097](https://user-images.githubusercontent.com/31315527/222950855-d903a5b5-8021-4f4f-872e-020419a58276.png)

**This delta is PELT time in microseconds, already scaled for CPU frequency and capacity.**

The delta therefore represents normalized load in units of time.

From line 204, the util and runnable increments multiply delta by 1024. Load uses the normalized time as it is.

At the `*_sum` level, `load_sum` therefore lacks the factor of 1024 present in `util_sum`.

The `*_avg` calculation supplies that factor later.

![1678006444550](https://user-images.githubusercontent.com/31315527/222951110-7f21e23f-214c-4a27-b50d-3e1c72cbe5b5.png)

At line 327, the extra load multiplier is `se_weight`, the weight associated with the nice value. When the priority goes from 20 to 19, se_weight goes from 1024 to 1024*1.25.

The load multiplier supplies the factor of 1024 missing from `*_sum`.

For an se, `load_avg` is `runnable_avg` weighted by the entity's weight.



**The cfs_rq calculation works differently from the se calculation.**

![1678009666461](https://user-images.githubusercontent.com/31315527/222953307-80e9ef21-833d-4945-b774-54ab386b594b.png)

For an se, load, runnable, and running are each 1 in this example.

For a cfs_rq update, pass the actual values.

* load = the total load_weight carried by the cfs_rq. For three tasks with nice values of -1, 0, and 1, this is 1024/1.25 + 1024 + 1024*1.25.
* runnable = `h_nr_running` on the cfs_rq, counting individual tasks across the hierarchy.
* running = cfs_rq->curr != NULL. Update running time only when the cfs_rq has a current task.

**This part of the reasoning is still incomplete.**

The load argument is also omitted from `___update_load_avg`. `___update_load_sum` has already put the values on the same scale by taking the actual load instead of 1.

**Similar-looking functions appear to handle their own cases, such as `update_rt_rq_load_avg`.**

![1678010439816](https://user-images.githubusercontent.com/31315527/222953782-53666412-cd54-43d4-8da2-6c7cf13362be.png)

## Timekeeping in PELT
![1678007253914](https://user-images.githubusercontent.com/31315527/222951660-82598dc4-376d-4eff-bb23-a0934dd3d663.png)

The now value comes from the PELT clock.

![1678007316226](https://user-images.githubusercontent.com/31315527/222951704-37fc5141-18b3-46d4-8a48-96b2519329d5.png)

This is the runqueue's `clock_pelt`.

![1678007401394](https://user-images.githubusercontent.com/31315527/222951753-cf0411cb-eda8-457a-bfd3-bfcb9e46e836.png)

**When the CPU runs slower, PELT time also advances more slowly.**

**The code shows the two scaling steps for frequency and capacity.** The idle case comes later.

This delta is an input. Here is the full call chain.

```
update_rq_clock =>
  update_rq_clock_task =>
    update_rq_clock_pelt =>
```

**This delta is in nanoseconds and represents the CPU time used by the scheduler.**

See `sched_clock`.

![1678007864475](https://user-images.githubusercontent.com/31315527/222952075-38783423-1514-42de-8d33-3f7a6bf38a77.png)

**With this setup, `clock_pelt` gives the time base for PELT load increments.**








