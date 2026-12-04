# Android vendor hooks

## Motivation
I need to port vendor hooks to a vanilla Linux kernel. Before porting, I want to understand the mechanism and the patches I would replay.

## Preparation
android_vendor_hook comes from AOSP. Start by downloading [Code Aurora's msm-5.10 tree](https://source.codeaurora.org/quic/la/kernel/msm-5.10/).

Use the `kernel.lnx.5.10.r1-rel` branch, which already includes the Qualcomm changes.

## Vendor hook architecture
Start with the build configuration.

The option is `CONFIG_ANDROID_VENDOR_HOOKS`. First locate the files it affects.

![1ac2ef17707864b7ef0af104a450099](https://user-images.githubusercontent.com/31315527/194986491-566320de-3bd8-4d20-9b75-6eb5d219f37f.png)

These are the main files.
`./kernel/tracepoint.c`
`./include/trace/hooks/vendor_hooks.h`
`./drivers/android/Makefile`
`./drivers/android/vendor_hooks.c`

### Makefile
Start with the Makefile.

![1b728e6eb4a5d41b39f35d45582106d](https://user-images.githubusercontent.com/31315527/194986980-60f2e425-3ae7-4441-9916-3bafb2db04d9.png)

The `Makefile` adds `vendor_hooks.c` to the build. That file belongs to the `driver/android` subsystem.

### Kconfig
Next, look at Kconfig.

![9058db7953aacf7590ff101f632e01a](https://user-images.githubusercontent.com/31315527/194987335-17173841-1edb-45ea-ae34-257d10fbc330.png)

The option lets modules register callbacks at hook points in the kernel.

### vendor_hooks.c
Now look at what `vendor_hooks.c` does.

![74a58a3fd5ece5069cbf7d3e8e00e02](https://user-images.githubusercontent.com/31315527/194987858-eb062653-f516-4d6f-9b92-f103b53e1bec.png)

It has a series of `trace/hooks/xxx.h` includes followed by `EXPORT_SYMBOL` declarations. The relationship is easy to miss at first.

Look at `EXPORT_TRACEPOINT_SYMBOL_GPL`.

![1665457782820](https://user-images.githubusercontent.com/31315527/194988318-6e66e4ce-b682-4b16-9185-639bb291360f.png)

It exports three symbols, `__tracepoint`, `__traceiter`, and `tp_func`.
Their definitions lead back to the `trace/hooks/xxx.h` headers.

For an example, open `trace/hooks/sched.h`.

![30d37d4d98c53f4af9603356e48b380](https://user-images.githubusercontent.com/31315527/194988877-bf05c0bf-836c-400d-8415-3201737a7469.png)

This is where the hook is defined.

Look at the implementation of `DECLARE_RESTRICTED_HOOK`.

![1665458151208](https://user-images.githubusercontent.com/31315527/194989054-44442743-112b-49a7-8a11-66d9489c0dde.png)

One `DECLARE_RESTRICTED_HOOK` invocation generates several definitions.

1. `__traceiter_##name`. Set this aside for now.
2. `DECLARE_STATIC_CALL`. Set this aside for now.
3. `struct tracepoint __tracepoint_##name`, with the structure shown below.

![1665458973241](https://user-images.githubusercontent.com/31315527/194990653-f6626777-fc0c-4649-8295-7d6c0e5f6d5b.png)

Keep the structure in mind when reading the next step.

4. `trace_##name` is the call site. It uses `DO_HOOK` to invoke the callback in the __tracepoint_##name object from step 3.

5. `trace_##name##_enabled` checks whether a callback is registered for the tracepoint.

6. `register_trace_##name` registers a callback at the tracepoint. It calls `android_rvh_probe_register` in `trace_point.c`.

These macros provide the interface for restricted hooks.
`DECLARE_RESTRICTED_HOOK` defines the interfaces for **calling** the tracepoint and **registering** its callback.

`DECLARE_HOOK` uses the similar `DECLARE_TRACE` path.

### vendor_hooks.h
This is the macro header examined above. It contains the core of the vendor_hooks mechanism.


### tracepoint.c
This function implements callback registration at the tracepoint.

## How modules use hooks
WALT is the example here.

![ef96cecbe7d11d4c89b081aa2e56275](https://user-images.githubusercontent.com/31315527/194993632-f601dda8-73df-4c64-b08c-6896ef530d42.png)

Include the headers for the tracepoints WALT uses.

![4066a7fff4b08288c6d3ce9bf121a3c](https://user-images.githubusercontent.com/31315527/194993711-99ee295f-25c2-40ab-845d-d156f460c0df.png)

Module initialization registers the callbacks and activates those tracepoints.

![1665460602413](https://user-images.githubusercontent.com/31315527/194993798-0dfef72b-f0c1-4439-a98d-bcdbf2b8616e.png)

Each registration supplies the function that implements the behavior.

The kernel and the module each have a role.

1. The kernel defines hook points with `DECLARE_RESTRICTED_HOOK` in `include/trace/hooks/xxx.h`.

2. The kernel adds calls to `trace_##name` at the appropriate places.

3. The module includes the header from step 1 and registers its callback for the hook.

## Porting
Two approaches are to replay patches or port the changes by hand.

When replaying patches, it is hard to find every relevant commit. So far I have been using `git log --oneline <target_path>` to find them.

For example, I overlooked `CONFIG_ANDROID_STRUCT_PADDING`, which also relates to vendor hooks and files such as `include/linux/android_vendor.h`.

I would prefer to replay the patches because a manual port would involve a lot of copying. Replaying patches can also leave gaps if I miss dependencies.

Collect the patches first.

### vendor_hooks.h
```txt
774f1bd29cba ANDROID: Disable CFI on restricted vendor hooks in TRACE_HEADER_MULTI_READ
cc6eed90a467 ANDROID: vendor_hooks: Allow multiple attachments to restricted hooks
ba75b92fefa9 ANDROID: simplify vendor hooks for non-GKI builds
384becf1643b ANDROID: Disable CFI on restricted vendor hooks
4cc2f83c77aa ANDROID: vendor_hooks: fix __section macro
5e767aa07eea ANDROID: use static_call() for restricted hooks
e706f27c765b ANDROID: fix redefinition error for restricted vendor hooks
7f62740112ef ANDROID: add support for vendor hooks
```

### tracepoint.c
```txt
cc6eed90a467 ANDROID: vendor_hooks: Allow multiple attachments to restricted hooks
```

### android_vendor.h
```
b7a6c15a6f06 ANDROID: Configure out the macros in android_kabi and android_vendor
c417bec8b3d9 ANDROID: add macros to create OEM data fields
dc419bab7424 ANDROID: fix copyright notice (apply later, little practical effect)
626b81751134 ANDROID: GKI: add android_vendor.h (easy to apply)
```

### init_task.c
```
898e7ec950c16
```

Now comes the actual work. Damn.















