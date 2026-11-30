# What blocking does
What happens when a thread calls a blocking syscall through an interface such as sleep or futex_wait?

# nanosleep
sleep is a libc function backed by the `nanosleep` system call.

![1674891104483](https://user-images.githubusercontent.com/31315527/215253349-f897e7c0-91dc-49dc-923b-2ad80b40e4f6.png)

![1674891135202](https://user-images.githubusercontent.com/31315527/215253371-8fc6539b-21c3-4403-8a58-fdd749ba2765.png)

The two functions above are entry points.

![1674891191219](https://user-images.githubusercontent.com/31315527/215253411-0e025fbe-dbb4-4c81-887a-ada4edb1bee2.png)

The red box shows the actual blocking step.

Userspace thread A enters the kernel through a syscall and reaches `freezable_schedule()`.

This calls `__schedule` in non-preemptive mode.

In `__schedule`, `context_switch` saves A's stack with the scheduler at the top and switches execution to thread B.

When A runs again, `context_switch` restores A's stack. Execution resumes inside `__schedule`, **at the `switch_to` call in `context_switch`**.

Only after switching back can the system call return.

A thread may be switched out deep in a system call and later resume at the same point. **It stops at switch_to and resumes from switch_to.**

# futex_wait
The beginning is similar. A system call takes the thread into the kernel.

The path calls `futex_wait_queue_me`.

![1674895470837](https://user-images.githubusercontent.com/31315527/215256436-a23f3066-941a-4cea-93c3-352eabf5b065.png)

The pattern is similar to `nanosleep`.

Both reach `freezable_schedule()`.


# Summary
* Sleeping triggers scheduling. At switch_to inside `context_switch`, execution moves to another thread. **Its kernel stack becomes active too, so the stack values can change.**
* When the original thread runs again, it resumes after `switch_to`.






