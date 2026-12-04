# Enqueue and dequeue in fair group scheduling

The CFS group scheduling code has a reputation for being hard to read, even though the design is straightforward.

The consecutive `for_each_sched_entity` loops are especially confusing.

I end up working through the logic every time I revisit it, so I wrote it down.

![1695802973768](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/01f39be2-b38f-4964-9869-8d38b1f107f6)

Start with `enqueue_task_fair`.

The red box highlights the relevant code.

Consider an ordinary task.

Enqueueing the task means adding its scheduling entity to a runqueue.

This entity is a task_se.

**On the first pass, se->on_rq is false.**

**That pass always calls enqueue_entity.**

For a task outside any group,

the loop runs once.

One call to enqueue_entity is enough.

For a task that belongs to a group,

the first pass still calls enqueue_entity.

If the group entity for its cfs_rq is not on the runqueue yet, the loop enqueues it as well.

If the group entity is already on the runqueue, the first loop stops to avoid a duplicate enqueue. The second loop updates the group in place with update_cfs_group.

## What enqueue_entity does

![1695804444988](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/f69cf964-aa15-4923-933a-98b3e29f564d)

* **Step 1 updates the group_se weight only. The change does not propagate upward because the entity is still off the cfs_rq.**
* Step 2 adds the entity's weight before the tree insertion. **The se's load weight is added to the cfs_rq it belongs to.**
* Step 3 inserts the entity into the red-black tree.

## What update_cfs_group does
![1695804854797](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/578b3ab9-88f1-458a-898c-c39aedbe9fb7)

Reweighting is the main operation. The preceding code computes the value.

![1695804980536](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/72ca6aa7-f36d-496b-89f2-639aab6b1875)

Reweighting depends on whether the entity is on the runqueue.

There are two cases.
* For an entity with on_rq set, remove its old contribution from the parent, update its weight, and add it back.
* For an entity off the runqueue, change its weight directly. The enqueue path will add it later.

This explains why there are two for_each_sched_entity loops.

**The loops split at the first group_se that is already on the runqueue.**

* For an off-runqueue se, enqueue_entity attaches it to the next level. It also updates the se's load weight and adds it to the containing cfs_rq.
* For an se already on the runqueue, which must be a group entity here, update_cfs_group updates the se's load weight and the weight of its cfs_rq. This continues up the hierarchy.

The code handles the split cleanly.

Each function has a distinct job.

**Dequeue follows much the same pattern.**
Once dequeuing reaches a level where the parent group must stay on the runqueue, the rest of the hierarchy only needs weight updates.

The two loops play the same roles.

**Now look at task_tick_fair.**

![1695806276034](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/a5e94795-3a4d-4045-9934-71017ef0dd5a)

![1695806314974](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/695ec01b-390e-4532-ab4d-2f05b305b1da)

The tick treats every level the same because there are no entities to enqueue or dequeue.

## Summary
* The two for_each_sched_entity loops in the enqueue and dequeue paths handle entities differently depending on their runqueue state.
* update_cfs_group centers on reweight_entity, which behaves differently depending on whether the group_se is on the runqueue. When it is, the weight change also updates the cfs_rq.
* enqueue_entity calls update_cfs_group before account_entity_enqueue. Since the entity is still off the runqueue, it can update the weight first and then add it once.
* Dequeue mirrors enqueue, with the cutoff determined by whether cfs_rq->load.weight is zero.
* An se can move to another cfs_rq, typically when it joins or leaves a group or when set_task_cpu runs.

## A few more thoughts
Working it out as I go is slow, but it can still yield a few good explanations.

After a few readings, the relationships gradually become clear.

It takes work to understand something well enough to show off about it.

In hindsight, CFS group scheduling is straightforward.

Which leaves me with one thought.

**Life is meaningless.**

Get something down first. Refine it later.

The same goes for short notes like this. Formatting and references can wait.

Once you really understand the topic, the words flow.

You can feel it in how easily you type.

Once you understand it, there's a certain satisfaction in watching someone else wrestle with it.






