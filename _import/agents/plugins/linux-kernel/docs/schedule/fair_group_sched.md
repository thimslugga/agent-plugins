# Fair group scheduling
Notes on CFS group scheduling.

## Diagram
![1675149243682](https://user-images.githubusercontent.com/31315527/215691665-18768e3e-ceb0-4c17-9118-af8cefeae67f.png)
(Diagram from Wowo Tech)

## Basic concepts
Three structures are easy to confuse. They are `se`, `cfs_rq`, and `task_group`.

### se(sched_entity)
An se is a sched_entity, the entity the scheduler operates on and the element stored in the red-black tree.

There are two kinds, `task_se` and `group_se`.

* A `task_se` belongs to a `task_struct` and represents a thread that can execute.

* A `group_se` represents a group. The scheduler descends into it to reach `task_se` instances or nested `group_se` instances.

An se has three important pointers, `cfs_rq`, `my_q`, and `parent`.

* `cfs_rq` points to the runqueue to which the se belongs.

* `my_q` points to the cfs_rq that the se owns. Only a group_se owns a runqueue.

* `parent` points to the `sched_entity` one level up. A `sched_entity` attached directly to the root has a null parent because the root cfs_rq has no entity of its own. Following parent pointers is how the scheduler walks up the hierarchy.

### cfs_rq
This structure holds the red-black tree and keeps related state such as curr, next, nr_running, h_nr_running, and load.

Every `group_se` owns a cfs_rq. Its rb_root_cached anchors the tree of entities in that runqueue.

Each rq also has a `root cfs_rq` with no owning `sched_entity`. It serves the same purpose as an ordinary cfs_rq and tracks the rq's scheduling state.

### task_group
A task group is shared across CPUs. It has its own `group_se` and corresponding `cfs_rq` on each CPU.

Groups can nest, so a group can have a parent group.

A root task_group sits at the top.


## How the structures fit together
Users typically care about the groups. You can work out how resources are distributed once you know the group hierarchy.

The cfs_rq and se structures refer to each other. A group se owns a cfs_rq, and that cfs_rq holds its entities in a red-black tree.

This forms a nested hierarchy.

The tree can contain group entities whose runqueues hold trees of their own.

## Questions
### When a group_se has no tasks left, does it still exist? Is it still on its cfs_rq?
The group_se survives as long as the group exists. It is simply dequeued from the cfs_rq.

A search starting at the root red-black tree will therefore miss it.

### How do the lifetimes of task_struct, se, and the group relate?
Think of enqueueing and dequeueing an se just as you would a task, with the addition of a hierarchy of cfs_rq instances.

The task se is tied to its task and has essentially the same lifetime.

A task relates to an rq the way an se relates to a cfs_rq.

A task belongs to a group regardless of its state, even when it is in state S.

For scheduling, a task in state S is absent from the group's per-CPU cfs_rq instances.

# Reference
[Wowo Tech on group scheduling](http://www.wowotech.net/process_management/449.html)
