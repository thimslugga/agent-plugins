# static key
An ordinary if/else reads a value at runtime and uses it to select a branch. The instructions themselves stay fixed.

A static key can **patch the text section** when the key changes.

The value is encoded in the instruction itself. :)

This avoids unnecessary branch checks.

Two diagrams show how it works.

![image](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/101b3331-c899-4fa1-842b-cabb0e6b3481)

The instruction in red can change dynamically. When the static key changes, the instruction in the text section is patched to a nop or a jump.

![image](https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/de885b87-a271-436c-8cde-0a9cca2b1b67)

See this diagram for the related data structures when reading the source.

See numa_balancing in `kernel/sysctl.c` for an implementation.

## Reference

[kernel_doc](https://docs.kernel.org/staging/static-keys.html#:~:text=Static%20keys%20allows%20the%20inclusion,and%20a%20code%20patching%20technique.)

[static key interval](https://terenceli.github.io/%E6%8A%80%E6%9C%AF/2019/07/20/linux-static-key-internals)

[risc-v](https://crab2313.github.io/post/static-key/)

[An article on Linux static keys](https://www.cnblogs.com/schips/p/the_mechanism_of_static-key_in_linux.html)


