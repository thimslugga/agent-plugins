# Synchronous wakeups
A waker that expects to enter the scheduler soon can use sync_wake to wake the other task. **It only needs an upcoming scheduling point, which can be preempt_enable, even if the waker will stay runnable.**

The scheduler favors waking the task on the local CPU and marks it for preemption if appropriate.

When the waker enters the scheduler, the woken task can run on that CPU.

This reduces extra preemption overhead and makes the woken task less likely to bounce between CPUs.

A synchronous wakeup also works when the waker keeps running.

If the preemption flag is set, the woken task can preempt on a subsequent interrupt return.

This is generally fine.

**Notes**

**Enqueueing only requests preemption. The switch happens at a scheduling point such as syscall return, interrupt return, or preempt_enable.**

# How does synchronous Binder trigger scheduling?
![1676556165567](https://user-images.githubusercontent.com/31315527/219385760-3539c94a-b402-4f4e-bd96-dff1ef8081ed.png)

The caller goes straight to restore_priority after the call, which suggests that the Binder thread should have run before priority restoration.

Where does scheduling happen?

`wake_up_interruptible_sync` goes through several functions.

The path reaches `__wake_up_common_lock`.

![1676556358825](https://user-images.githubusercontent.com/31315527/219386577-fc3b103e-59ad-482b-97f0-54d9e606a3d8.png)

Look at `spin_unlock_irqrestore`.

Releasing the spinlock reenables preemption through `preempt_enable`.

That gives the scheduler an opportunity to run.

![1676556613918](https://user-images.githubusercontent.com/31315527/219387584-8cb48ddc-2f8c-4d44-8d72-c98510999c62.png)

The path can perform preemptive scheduling.

![1676556661638](https://user-images.githubusercontent.com/31315527/219387780-ecc506d6-7ee4-4cff-ba8f-dabf0daf6bc3.png)


# Reference
[why_wake_sync](https://stackoverflow.com/questions/16201468/purpose-of-wake-up-sync-wake-up-interruptible-sync-in-the-linux-kernel)
