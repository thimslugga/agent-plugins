# rt mutex
## 1. What is an RT mutex?
It is a mutex that **supports priority inheritance (PI)**.

In simple terms, **the owner's priority is boosted to match its highest-priority waiter**. A task may own multiple mutexes, each with multiple tasks blocked on it.

You can also explain this as a graph.

## 2. Why RT mutexes exist
They address priority inversion. The diagram illustrates the problem.

![image](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/cac3f62b-a04e-42da-99fa-892e7980ce30)

1. Threads A, B, and C have priorities A > B > C, so A should run first.
2. C holds a lock that A needs. A blocks waiting for it.
3. B has higher priority than C and preempts C while C is in the critical section.
4. A can continue only after B finishes and C leaves the critical section.

Expected order: A->B->C
Actual order: B->C->A

This delays the highest-priority thread.

Avoid the inversion by raising C to the same priority as the waiter while C owns the lock.

That is what rt_mutex provides.

## 3. Use cases
1. The kernel appears to have few direct users.
<img width="1017" alt="1692505543759" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/d2e8e8a7-15ab-4823-832c-de8e10b26ce4">

2. futex_pi
This is the most common use I know of, and it serves userspace.

## 4. How it works
Before looking at Linux's implementation, sketch how the mechanism could work.

Start with the task, whose priority may need to change.
* **Which mutexes do I hold?**
* **Which tasks are blocked on each mutex I hold?**
* **Who is the highest-priority waiter (top_waiter) on each mutex?**
* **What priority should I inherit?**

These questions describe the task side of the mechanism.

The mutex side needs its own information. This is a simplified model.
* **Who owns me?**
* **Who is blocked on me?**
* **Which of those tasks has the highest priority (top_waiter)?**

The design has two main objects, `task` and `mutex`.

The task needs to know which mutexes it owns.

The mutex needs to know its owner, its waiters, and its top waiter.

This diagram shows the initial design.

<img width="729" alt="1692507467433" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/bda7dd06-d034-4bce-a7a2-439199747d22">

**Set aside implementation details and efficiency** for now. The basic relationship is as follows.

* A task tracks the mutexes it holds.
* A mutex tracks the tasks blocked on it and the highest-priority one.

In the diagram, the task holds mutexes A, B, and C. Each has a top waiter, and C's top waiter has the highest priority.

The task should inherit the priority of C's top waiter.

This relationship needs to update as waiters change.

If a task with even higher priority blocks on mutex C, update C's top waiter and then the priority of C's owner.

That covers a single update.

## 5. Priority inheritance chains
The model above needs one more concept.

**PI_CHAIN**

The example covers one level. Nesting several task and mutex relationships shows how priority propagates through a chain.

![image](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/6f859fe8-652a-4fe0-be62-4ec0a16c9d66)

In this diagram, task14 gains a high priority. That priority propagates through mutexE to task6, then through mutexC to task0.

The red path is a **PI_CHAIN**.

## 6. Key data structures
1. `rt_mutex`
   
This is the mutex structure itself.


<img width="822" alt="1692509958356" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/a099d1f3-829e-47e8-9f80-051dc1dc07f9">

* The waiters are the tasks blocked on this mutex.
* The owner is the task that currently holds it.

2. `rt_mutex_waiter`

**The waiter structure connects a task with the mutex it is waiting for.** A task that blocks on a mutex first creates a waiter to represent itself.

<img width="840" alt="1692510269159" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/74b113a9-5d82-4d1e-9800-d14b4a8822d6">

* tree_entry links the waiter into the mutex's waiter tree.
* pi_tree_entry links the waiter into the PI waiter tree of the task that blocks it.
* task_struct identifies the waiting task itself.

3. `task_struct`

<img width="775" alt="1692509704132" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/19441b89-0fe2-414c-aaf7-52a22c538f00">

* **pi_waiter** refers to the waiters blocked by this task.
* The task_struct of the highest-priority waiter.
* The task that blocks this task.

## 7. Key code paths
This can wait until there is a good example to add.

## Reference

[wowo](http://www.wowotech.net/kernel_synchronization/futex.html)

[zhihu](https://zhuanlan.zhihu.com/p/372146187)

[kernel doc](https://docs.kernel.org/locking/rt-mutex-design.html)


