# futex
## 1. What is a futex?

A futex, or fast userspace mutex, is a mechanism for building mutexes in userspace.

Linux implementations of `pthread_mutex` and `pthread_cond_wait` use futexes underneath.

For examples, look at `pthread_mutex_lock` and `pthread_mutex_unlock` in libc. They use the futex syscall when they need kernel support.

The mechanism was introduced in the Linux 2.6.x stable series in 2003.

## 2. Why futexes exist

Futexes let threads synchronize.

## 3. Use cases

They support a variety of pthread_mutex operations.

You can also build synchronization primitives directly on futexes without using pthreads.

## 4. How futexes work

A simple way to think about it is that a userspace lock maps to a corresponding object in the kernel.

In this model, the kernel needs to know who owns the lock and which tasks are blocked on it. The futex syscall takes the address uaddr, which points to a 32-bit futex word.

* When **locking fails in userspace, take the wait path**. Find the corresponding **kernel lock**, add curr to the wait queue, and schedule it out.

* On **unlock in userspace, take the wake path**. Look up the corresponding **kernel lock** by hash, find the tasks waiting on it, and wake them according to the operation.

The queueing strategy, wake order, and number of tasks to wake can vary.

The main point is how locking and unlocking work.

![1692600578231](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/14a461ef-7943-44e3-b190-3472e193ca90)

This example illustrates the path.

`TASK1` holds the lock and has entered the critical section.

While it is there, `TASK2/3/4` try to acquire the lock and enter the critical section.

Their attempts to acquire the lock fail.

They use the userspace lock to find the corresponding kernel object and put themselves on the waiter list.

When TASK1 leaves the critical section, it finds that list and wakes waiters according to the applicable rule.

## 5. The abstract model

The preceding example covers most of the model.

Three operations make up the core.

1. Map the userspace lock to an object in the kernel.
2. Provide a wait operation that puts the caller on the resource's wait queue and blocks it.
3. Wake the corresponding wait queue when the resource is released.

The remaining details concern implementation.
   
## 6. Key data structures

Now look at the implementation.

![1692602809953](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/47638fb4-55fe-4deb-8c72-528cb25c4823)

* `__futex_data` is the kernel's array of `futex_hash_bucket` objects.

* A `futex_hash_bucket` holds a waiter count and a list for the waiters.

* A `futex_q` represents a waiting task. Its `pi_state` and `rt_waiter` members connect priority-inheritance futexes to the rt_mutex implementation.

A futex without priority inheritance is fairly simple.

Using rt_mutex for priority inheritance makes the implementation harder to follow.

## 7. Key code paths

See `futex_wait` and `futex_wake`.

The details can wait until there is a specific path to investigate.


## Reference

[wowo](http://www.wowotech.net/kernel_synchronization/futex.html)

[zhihu](https://zhuanlan.zhihu.com/p/372146187)

[kernel doc](https://docs.kernel.org/locking/rt-mutex-design.html)


