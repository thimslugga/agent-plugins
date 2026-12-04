# Overview
Think of crash as a version of GDB tailored to kernel debugging. Plain GDB is commonly used for userspace programs.

crash can debug the kernel.

# Download and build
Choose a working directory.

```
git clone https://github.com/crash-utility/crash.git
```

Enter the source directory.

```
make target=ARM64 
```

The build produces crash in the current directory.

Rename it to something like `crash-arm64` so it is easy to distinguish.

Place it in any directory on PATH.

# Kernel modules
Load a module's symbols.
```
mod -s <moudle_name> xxxx.ko
```
or
```
mod -S /path/to/ko
```
Use the second form when you know which name crash uses for the module.

See `help mod` for other options.

# Enable trace support

This extension is a crash plugin.

It helps you analyze trace events stored in the ring buffer.

[This article](https://www.cnblogs.com/Linux-tech/p/14110330.html) gives a general overview.

Workflow
1. Install trace-cmd.
2. Install trace.so.
3. Export and read the trace.

## Install trace-cmd
The official GitHub repository documents the steps in detail.
[github:trace-cmd](https://github.com/rostedt/trace-cmd)

Install the dependencies.
```
sudo apt-get install build-essential git pkg-config -y
sudo apt-get install libtracefs-dev libtraceevent-dev -y
```

If the dependencies cannot be installed, build `libtraceevent` and `libtracefs` manually.
```
git clone https://git.kernel.org/pub/scm/libs/libtrace/libtraceevent.git/
cd libtraceevent
make
sudo make install

git clone https://git.kernel.org/pub/scm/libs/libtrace/libtracefs.git/
cd libtracefs
make
sudo make install
```

Once the dependencies are ready, build trace-cmd for the host server's architecture, x86-64 in this example.
```
make
sudo make install
```

## Install trace.so
Get the source here.
[github:crash-trace](https://github.com/fujitsu/crash-trace)

Alternatively, use tag 7.2.9 in the [crash repository](https://github.com/crash-utility/crash).

Find trace.c in `extensions` and copy it to the `extensions` directory in your local crash source tree.

```
make extensions target=ARM64
```

Put trace.so in the same directory as vmlinux and vmcore.

## Export and read a trace
Export the trace first.
```
crash> extend trace.so
crash> trace dump -t trace.dat
crash> exit
```

Then decode the trace.
```
trace-cmd report trace.dat > trace.txt
```


# Reference
[crash-github](https://github.com/crash-utility/crash)

[Guide to using crash](https://www.cnblogs.com/Linux-tech/p/14110330.html)
