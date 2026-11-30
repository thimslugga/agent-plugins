# The main wakeup path
![e346eb4c66a0fa35072e6b1e9da86ef](https://user-images.githubusercontent.com/31315527/222963471-87425856-113c-4c95-86fa-06d8eab1603d.png)

The wakeup path has five steps in this diagram.

* trace_sched_waking
* Select a CPU.
* set_task_cpu
* Enqueue the task.
* trace_sched_wakeup

The next question is where scheduling can first happen after wakeup.

![1698410679998](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/4c34e292-a36a-474f-a5f0-585a801bd275)

Read this comment carefully.

The ttwu path takes the PI lock first and then takes the rq lock in ttwu_queue.

Taking the PI lock disables interrupts. The path also calls preempt_enable before returning.

What matters is what the target CPU is doing.

* If enqueueing should preempt the current task, send the target CPU an IPI. It can respond as soon as interrupts are enabled.
  
If only preemption is disabled, the CPU can receive the IPI. **The interrupt return path checks preempt_count and skips scheduling while preemption is disabled.**

See line 608.
  
![image](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/b2b0e999-723d-4f66-bcab-e23a65e1cc3c)

* Without a preempting enqueue, wait for the target CPU to schedule at preempt_enable or interrupt return.





