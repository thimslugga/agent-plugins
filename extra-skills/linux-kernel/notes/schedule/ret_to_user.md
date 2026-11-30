# Scheduling in ret_to_user

An earlier note covered scheduling in el1_irq.

[Scheduling in el1_irq](https://github.com/Rust401/OS-kernel-dev-config/blob/main/notes/schedule/el1_irq_schedule.md)

That note mentioned **scheduling on return to userspace**.

This covers several exception paths.

<img width="577" alt="eafe866ddfe9f89feaef5c85b4eb06e" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/2d312f9d-9524-44b0-bec5-906022782428">

EL0 events that enter the kernel, such as el0_sync and el0_irq, go through `ret_to_user` on their way back.

<img width="670" alt="1694790827118" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/3a4f734c-ae6d-4956-8b56-48442d49c4a5">

If the TIF_FLAG check finds work to do, the path calls `do_notify_resume`.

<img width="797" alt="1694790900008" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/68342fde-ee07-40ac-b292-cd3a235bd47d">

An ordinary scheduling call can happen there.

<img width="615" alt="1694790945712" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/9fcb1051-ab20-470a-9180-d3368386cdca">

This path predates `CONFIG_PREEMPTION`. **It uses non-preemptive scheduling, so it can dequeue prev.**

<img width="621" alt="1694791004116" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/3d720aae-77cc-4d91-b853-b5ede6f05b26">

System call return and return from an interrupt that interrupted userspace share this scheduling path.

**Both can schedule in ret_to_user on the return from EL1 to EL0.**












