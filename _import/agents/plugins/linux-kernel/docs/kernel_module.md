# linux kernel module
## How `insmod` loads a module
Before reading the code, sketch how you would design the loading process for a `.ko` file.

```txt
Read the .ko file into memory =>
    Parse the .ko file layout =>
        Check whether the .ko metadata matches the running system =>
            Load the .ko sections into memory so they become part of the kernel =>
                Set memory permissions =>
                    Initialize the module =>
                        Clean up
```
                        
The process looks straightforward, and this is essentially how the kernel loads a module.

Two questions matter here.
1. **Where in virtual memory does the kernel load each section of the `.ko` ELF file?**
2. **How does the kernel set permissions on each section?**

The permissions question is simpler, so start there.
```c
__arm64_sys_init_module =>
        load_module =>
             complete_formation =>
                    module_enable_ =>
```
![d5e5933174561fd6a2040c3ecee772f](https://user-images.githubusercontent.com/31315527/197718434-8e65c593-62a6-42c4-9d4b-7b578b3b0b81.png)

The diagram shows the `module` sections laid out together in memory. `text` holds code, `ro` holds read-only data, `ro-after-init` holds material used during initialization, and `writeable` holds read-write data.

Next, look at the code that sets permissions.

![adb274b0a195eaf186d8f8fd30111c7](https://user-images.githubusercontent.com/31315527/197720215-d8017a9f-fa47-46cf-8ae6-01fd642164ed.png)

The module uses three main permissions, ro (read-only), nx (non-executable), and x (executable).

Start with `module_enable_ro`.

![97df0cbb362df9ec9e05a1a0d018432](https://user-images.githubusercontent.com/31315527/197720819-cd6fa326-d10c-4bde-8d35-7766e5148a29.png)

It makes the ro and text sections of `core_layout` and `init_layout` read-only. After initialization, it also makes `ro_after_init` read-only.

Why have separate `init_layout` and `core_layout` structures? Could one layout work?

Set that question aside for now.

![1666686210230](https://user-images.githubusercontent.com/31315527/197722493-d4b48d5c-5cba-4d24-8cfb-1244cceb1af8.png)

It makes sense to mark ro and writable as nx to prevent execution. Why does `ro_after_init` in `core_layout` also get nx? Is initialization code excluded from `core_layout` entirely?

![1666686436588](https://user-images.githubusercontent.com/31315527/197723310-c456a1a2-e281-476b-9de9-a3616763d5e9.png)

The x permission applies only to the text section.

After these steps run in the `before_init` case, the sections have the following permissions.

```
core_layout:
    text: x, ro
    ro: nx, ro
    ro-after-init: nx
    
init_layout:
    text: x, ro
    ro: nx, ro
    ro-after-init: NULL
```
    
There appears to be little control over `ro-after-init` and `writable` at this point.

Return to the first question. **Where in virtual memory does the kernel load each section of the `.ko` ELF file?**

Call chain
```
load_module() =>
     layout_and_allocate() =>
            move_module() =>
                    module_alloc()
```

![d508c17f6ee80a0d3c588588c131353](https://user-images.githubusercontent.com/31315527/197972135-836381d4-f6dd-46f8-b7f5-0d78f53381ed.png)

`move_module` does two things.
* Allocates two address ranges in the `module` area of virtual memory.
* Copies each section from `info` into its assigned location.

![fe9fce1cc4cf5a518bc4aa5f6010570](https://user-images.githubusercontent.com/31315527/197979084-b8cc95a5-0df5-46e0-ae29-5731b9e6f239.png)

Check which arm64 implementation of `module_alloc` is in use. The function in module.c is weak, so a non-weak definition with the same name takes precedence.

## VA_BITS
![2a41567f2764c4d76335ede5025068b](https://user-images.githubusercontent.com/31315527/197733766-8177fb58-e540-4dfe-b528-14cf39683e74.png)

Virtual address range

The Android devices I have seen appear to use 39-bit addresses, so many addresses start with ffffffe.

## Reference
[Analysis of the insmod flow](https://www.cnblogs.com/aspirs/p/15522142.html)











