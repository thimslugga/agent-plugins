# Build the kernel selftests
Build the tests first.

Change to the kernel source root.
```
make ARCH=arm64 CC=aarch64-linux-gnu-gcc -C tools/testing/selftests TARGETS=pidfd
```

**Set CC to an arm64 compiler.**

`TARGETS` selects test groups.

![1673314913223](https://user-images.githubusercontent.com/31315527/211442578-91b61fa7-bd69-41a3-909b-e2700c8d23c8.png)

Each subdirectory shown above is a test group.

Omit TARGETS to build everything. Usually you only need the test groups you plan to run.

The build produces files like this.

![1673315059561](https://user-images.githubusercontent.com/31315527/211442926-d0215094-1e86-489d-94c7-6059098f1997.png)

Run the resulting binaries on the target machine.

Change ARCH to build for x86.

# Reference
[kernel self test](https://www.kernel.org/doc/html/v5.0/dev-tools/kselftest.html)
