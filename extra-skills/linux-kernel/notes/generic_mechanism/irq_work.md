# Overview of irq_work
Some operations are awkward in the current context, such as the scheduler context.

As a last resort, use irq_work to run the operation in a separate context. The callback must avoid functions that can sleep.

![1698398014339](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/d58e3d26-5769-4a26-9a54-9934aff9cf12)

Usually, `irq_work_queue` adds the callback to a local queue.

![1698398074317](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/82bc6483-29b8-4b1e-88a2-da9a66b7140d)

There are two ways to queue the callback.

Lazy work goes on lazy_list and runs at the next tick. Could another interrupt also pick it up?

Regular work goes on raised_list for immediate handling.

Then smp_cross_call sends IPI_IRQ_WORK to the target CPU.

![1698405490426](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/04718495-2fef-4a4f-9be3-b9f1c6d2d81c)

The GIC delivers the interrupt to the local CPU.

The local CPU handles the interrupt in a context with interrupts enabled.

![1698405593122](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/ded0a3b2-0122-4d29-863e-8a1b28492cd9)

Finally, run the callbacks from both lists.

![1698405692875](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/a3785f3e-bda0-4e06-8602-89b3d43cfed1)

That's the whole path.







