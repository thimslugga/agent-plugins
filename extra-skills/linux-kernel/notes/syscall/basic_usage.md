# Call a kernel function through a system call
Some kernel functions expose a syscall entry point.

For example:

![1675842127476](https://user-images.githubusercontent.com/31315527/217465593-524ad1ee-e1e5-4d00-a93e-e6897d68d950.png)

How do you call `sched_setattr` from userspace?

![1675842474625](https://user-images.githubusercontent.com/31315527/217466818-c2916343-a169-4db6-8b8a-261b5b46684e.png)


## 1. Find the system call number

![1675842389687](https://user-images.githubusercontent.com/31315527/217466479-b3f20a94-e6fc-426a-8c25-f3ef7c09d4e0.png)

Search for the prefixed symbol `__NR_sched_setattr`.

![1675842516967](https://user-images.githubusercontent.com/31315527/217466965-1fa33a7f-d15e-4221-bbdf-c3acc79df251.png)

It is in `include/uapi/asm-generic/unistd.h`.

The number 274 is the syscall number in this example. It may vary across kernels.

## 2. Use the system call
![image](https://user-images.githubusercontent.com/31315527/217467887-e7c3b4ab-3a8b-4dd3-8daf-c2c0c773f047.png)

Wrap the syscall using this pattern.
