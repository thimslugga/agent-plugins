# Group shares
A Linux system often has several cgroups.

Each cgroup can have a different scheduling weight.

Changing group_shares lets the `cfs_rq` instances for different `task_group` objects receive different amounts of CPU time on the same CPU.

## Interface
```sh
/dev/cpuctl/<group_name>/cpu.shares
```

Write to this node to change the share value.

![1679493678869](https://user-images.githubusercontent.com/31315527/226928286-21e289cf-67eb-4ae0-8a1f-979a091134a7.png)

This is the function that runs. When the task group's shares change, each of its cfs_rq instances needs an update through the hierarchy.

The path always reaches `update_cfs_group`.

## Update path
The core function, `update_cfs_group`, recomputes the current cfs_rq's weight.

![1679494011856](https://user-images.githubusercontent.com/31315527/226929667-1a522fd8-1fe3-4fe3-9844-e50a28c4b233.png)

Its callers are shown here.

It runs in three cases, **enqueue or dequeue**, **load updates on a tick**, and **changes to a group's shares**.

All three events trigger an update to the group's load.weight.

![1679494144321](https://user-images.githubusercontent.com/31315527/226930347-52bd8b9c-c490-40b5-8cf2-3764d73f071c.png)

First recompute the shares, which are in the same units as load.weight, then reweight the entity.

## Share calculation
The main calculation recomputes the shares on the 1024*1024 scale.

![1679494347947](https://user-images.githubusercontent.com/31315527/226931270-8e7c54a0-d2de-4b01-b6dd-68baa34ae484.png)

This is the core formula. The load adjustments are less important here than the units and magnitude.

$\frac{load}{tg\\_weight} * tg\\_shares$

The first part computes the fraction of the task group's total load accounted for by this cfs_rq.

Multiply that fraction by tg_shares to get the shares assigned to the cfs_rq.

This relies on two properties.

A `task_group` has a `cfs_rq` on each CPU.

The load of all cfs_rq instances in a task group adds up to the task group's load.

## Effect
Increasing a task group's entity weight lets its cfs_rq instances claim more CPU time when they compete for it.



