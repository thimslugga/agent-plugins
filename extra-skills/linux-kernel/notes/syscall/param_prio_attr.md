# Functions that set scheduling priority
<img width="1275" alt="1705498055904" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/24623dce-7392-49ad-acbc-224c1ed439f1">

These functions look similar. Why are there so many separate calls?

Read the comments in the example for the differences.

<img width="1002" alt="1705498188874" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/6ae9e424-5039-4c2b-b880-0290bec6c650">

Summary

`setscheduler` changes only the scheduling class and RT priority. When switching back from RT to CFS, **the nice value stays the same and must be changed separately**.

`sched_setparam` changes only RT priority. The scheduling class stays the same.

`sched_setattr` can change all those attributes.

There is also `set_user_nice`.

It uses a separate path from the three calls above.

The nice entry point is in libc.

<img width="585" alt="1705498485267" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/520d6b3c-a0ef-424d-825e-23981b974fd1">

It makes a system call.

<img width="601" alt="1705498667860" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/56680b72-7f71-4643-9c61-c4f6e2fdfa0d">

<img width="801" alt="1705498756277" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/dda7bbe4-f3df-47bd-a409-b5bbbb0e456d">

The call can target a thread ID, a process group, or a user ID.

In the kernel, the path leads to set_user_nice.

That's the path.












