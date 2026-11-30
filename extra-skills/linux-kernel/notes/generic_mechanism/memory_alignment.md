## Memory alignment
<img width="774" alt="1697469983070" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/cc222f83-1af2-4019-b2b0-7d52709db284">

This comment in the mutex code caught my attention.

The mutex owner is a pointer to task_struct. Its lowest six bits are always zero, so the mutex can use those bits for flags.

Why are **the six least significant bits of a task_struct pointer always zero**?

It turns out that task_struct is aligned to L1_CACHE_BYTES.

In other words, the starting address of task_struct must be **a multiple of L1_CACHE_BYTES, which is 64 bytes with the default six-bit alignment on arm64**.

**The low six bits are the remainder after division by 64. That remainder is zero.**

It comes down to where task_struct can be placed in memory.

## Memory alignment diagrams

![image](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/38e1a506-cfb6-48d9-9204-3dffe6e24264)

![image](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/5f26c8fa-64c1-4e06-9165-2f0c3bfd0a8f)

Check the alignment when you need it. You can also print it directly.

The goal is to let the CPU fetch the required data in as few accesses as possible.




