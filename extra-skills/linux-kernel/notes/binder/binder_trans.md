## How Binder interacts with the scheduler

Start with this Binder diagram.

<img width="551" alt="1702393322962" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/04bcd867-17eb-4370-84a6-6fd914da1686">

Here is the interaction diagram.

<img width="592" alt="1702394067158" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/1a4f986a-cc55-4ab5-b0b2-1c902b0345f1">

It becomes more interesting when you add scheduling to the diagram.

<img width="1430" alt="64258820d29c0afa66e93d97accf41a" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/e547cec1-c263-406b-8fcb-f0b1be5562cf">

You probably will not find another diagram quite like this one.

Think about why Binder uses a synchronous wakeup.

<img width="1401" alt="a1f6636f2430ed29cc5bccd8d68153b" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/27485651-834a-40a5-bedd-7d68d242bc22">

The diagram gives a clue.

The woken worker can continue on the client's CPU.

**The work continues on the same CPU even though a context switch hands it to another process.**

It feels as though **one scheduling context runs with two different process contexts**.

The scheduler still performs a context switch.

Could we make a new IPC mechanism by switching only the address space and keeping the same scheduling entity?

The idea is to reduce the small costs of context switching and load-balancing ping-pong.

The goal is to improve end-to-end performance.

This is the idea of **separating the scheduling context from the address space**.

If the scheduling context is shared, the priority must stay the same.

So **a synchronous Binder call has to propagate its priority**.

That raises another point. **The service also needs resource controls.**

A service's load depends on how many requests its clients send. The service is a resource that does work for those clients.

Charge the quota for that work to the caller.

The customer pays and the service does the work.

## Earlier notes

BC and BR are worth a look.

BC stands for binder_command and goes from userspace to the kernel.

BR stands for binder_reply and goes from the kernel back to userspace. How is it delivered? cpunetlink?




Binder resembles an HTTP server. Both use a client-server model and have a thread pool.

When an HTTP server gets a request, it dispatches a worker to handle it.

Binder likewise dispatches a worker when work arrives.

A typical example on a device is the main UI thread requesting a service from system_server. A Binder thread handles the request, and the UI thread waits for it to finish before continuing.

This is a synchronous Binder call. The caller blocks.

To prevent priority inversion, set the synchronous Binder worker's priority. Otherwise, a critical thread can take a long time to finish.

This is why priority "propagation" comes up so often.

We want to pass as many applicable scheduling attributes as possible to the worker handling a synchronous Binder call.

Where should the code for that go?

<img width="797" alt="1701963786935" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/1332d65c-a2e7-4321-bb0c-89ee195f4fef">

`binder_proc_transaction` is a key function. It assigns a transaction to a particular thread or process.

A oneway transaction and a specific target thread are mutually exclusive.

The red box shows the core synchronous Binder path. It assigns a transaction to the thread and then wakes the thread.

To propagate scheduling attributes, set them on the target thread in the first red box.

The context is safe for applying the attributes directly without deferring to IRQ work.

## Reference
[Introduction to Binder](https://wangkuiwu.github.io/2014/09/01/Binder-Introduce/)

[Binder data structures](https://wangkuiwu.github.io/2014/09/02/Binder-Datastruct/)









