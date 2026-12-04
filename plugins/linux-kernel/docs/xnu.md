# Architecture diagram
![a23e4052c8822bdc65a03c87c9f4576](https://user-images.githubusercontent.com/31315527/204992060-17b58881-bcdf-4011-8b3d-10ca57b8a9f2.png)

XNU is a hybrid kernel made primarily of Mach and FreeBSD. Mach handles scheduling, and the BSD layer provides system calls and the POSIX interface.
 
The XNU process and thread model resembles Linux's.

A `task` is the smallest unit of resource management. A `thread` is the smallest unit of scheduling.

# Reference
[darwin-xnu-github](https://github.com/apple/darwin-xnu)

[apple-opensource](https://opensource.apple.com/releases/)

[xnu-arch](https://developer.apple.com/library/archive/documentation/Darwin/Conceptual/KernelProgramming/Architecture/Architecture.html)

[mach-scheduling](https://developer.apple.com/library/archive/documentation/Darwin/Conceptual/KernelProgramming/scheduler/scheduler.html#//apple_ref/doc/uid/TP30000905-CH211-BEHJDFCA)

[An overview of XNU by other developers](https://juejin.cn/post/7028399813720801288)

