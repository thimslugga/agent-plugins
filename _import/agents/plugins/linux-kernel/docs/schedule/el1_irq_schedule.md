## Scheduling on interrupt return
Scheduling can happen at several points, including [system call return from the kernel to userspace through ret_to_user](https://github.com/Rust401/OS-kernel-dev-config/blob/main/notes/schedule/ret_to_user.md) and **interrupt return**.

Interrupt return can be hard to follow, especially when **the interrupt occurred in kernel mode**.

Follow the code to see what happens.

Source path

`arch/arm64/kernel/entry.S`

Find `el1_irq`.


<img width="444" alt="1694789706381" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/f1ed24ba-51ab-410c-873d-3464862a9d6b">

The main handler is `el1_interrupt_handler`.


<img width="801" alt="1694789653468" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/adedb653-c9e2-49d9-8b34-7f2453ba9ee4">

`arm64_preempt_schedule_irq` runs after interrupt handling.

<img width="735" alt="1694789752148" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/46b4b82c-62cc-4d11-9dba-21cb7f2a8240">

It then enters `preempt_schedule_irq`, one of six scheduler entry points.


<img width="781" alt="1694789816076" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/1b520502-328f-48c3-8c95-0d7bcabbc85d">

This entry point performs **preemptive scheduling**, so it passes true for preempt. That argument may have been introduced as the code evolved.

**It leaves `prev` active**, so the previous task remains eligible to run again soon.

Preemptive scheduling leaves prev's eligibility intact. It adds a scheduling opportunity to the normal execution path.














