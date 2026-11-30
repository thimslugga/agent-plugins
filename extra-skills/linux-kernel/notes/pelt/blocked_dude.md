# Background

One common description of PELT says that a blocked task's load continues to count toward its cfs_rq.

That implies that when a task is dequeued to sleep, its task_se load stays on the cfs_rq. In hindsight this is because **no migration took place**.

WALT does the same thing, likely following PELT's implementation.

`update_load_avg` only updates the load metrics.

In the dequeue_entity load update path, the code refreshes the metrics but leaves the entity's PELT contribution on the cfs_rq.

![1678021341298](https://user-images.githubusercontent.com/31315527/222961970-1a5d174d-b4be-47d6-8422-4486abc6c761.png)

**The entity's statistics move when its CPU changes.**

![1678021555207](https://user-images.githubusercontent.com/31315527/222962166-fde12bad-fe89-457a-8090-0a2d5d496dc9.png)

**Detach and remove look similar but work differently.**

* Remove records the contribution for subtraction at the next update.
* Detach subtracts the contribution immediately.

**Waking on another CPU uses remove. Why?**

**Explicit migration uses detach.**

**Look at migrate_task_rq_fair. Migration can happen during CPU selection at wakeup as well as during load balancing.**

Here is a diagram of the wakeup path.

![e346eb4c66a0fa35072e6b1e9da86ef](https://user-images.githubusercontent.com/31315527/222963439-77119c6b-a7eb-4680-9ae7-4aa5f6dff322.png)















