# How futex priority inheritance uses rt_mutex

A futex without priority inheritance is straightforward.

A PI futex uses `rt_mutex` underneath, reusing its priority inheritance logic.

The idea is to connect the two implementations.

Associate the kernel object that backs the userspace lock with an rt_mutex.

One way to sketch the relationship is as follows.
* **Add an `rt_mutex` object to `futex_hash_bucket`.**
* **Add an `rt_mutex_waiter` to `futex_q`.**

This ties the two together at both the lock and task levels.

That leads to two operations.

* A futex wait now takes both the futex lock and the rt_mutex lock.
* A futex wake now handles both the rt_mutex wakeup and the futex_q wakeup.

**The rt_mutex object is created when a userspace caller first fails to take the lock and blocks through futex_pi_lock.**

This takes two steps.
1. Make the futex owner the owner of the rt_mutex.
2. Block the task that failed to acquire the futex on that rt_mutex.

The first contention needs setup. Later `futex_pi_lock` operations can use the corresponding rt_mutex_lock.

The Linux implementation is shown here.

![1692617098440](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/a939a35f-ea55-439d-b430-4d12f76fcdc3)

* `pi_state` provides access to the rt_mutex. Several `futex_q` objects can refer to the same rt_mutex through `pi_state`. In the simplified bucket model, a `futex_hash_bucket` corresponds to an rt_mutex.

* `rt_waiter` lets the futex_q participate in rt_mutex accounting as an rt_mutex_waiter.

The implementation evolved beyond the initial sketch. The simple model is still a reasonable starting point.

This diagram shows how futex uses rt_mutex to implement PI.

![image](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/769c5dfd-f7fc-4d80-a17d-c21610180770)

The futex lock and task objects map to corresponding rt_mutex objects.

The object-oriented analogy is that rt_mutex is the base and futex builds on it.

The relationship also resembles frameRTG and rtg.

How could frame support prefer_cluster, aggregate load tracking, and min_util?

It can reuse a container that already supports those features.

**The relationship between futex_pi and rt_mutex resembles the relationship between frame and rtg.**

In both cases, one set of objects maps onto another.





