# SCHED_FLAG options

## 1. SCHED_FLAG_KEEP_POLICY
<img width="458" alt="1709129677600" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/1530a6ec-324f-4f8d-94d0-2f1e4d857bd4">

These two flags are worth a closer look.

`SCHED_FLAG_KEEP_POLICY` causes the scheduler to use `SETPARAM_POLICY` as the `sched_policy` value.

This preserves the scheduling policy when other scheduling attributes change.

<img width="665" alt="1709129831263" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/d213b491-9407-4f47-b30a-80fabc9735e1">

The relevant step is passing `SETPARAM_POLICY`.

What does `SETPARAM_POLICY` do?

<img width="611" alt="1709130091979" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/b2881ccd-418a-4feb-b670-add7611ede56">

It appears to preserve the policy while the task is dequeued for the update.


## 2. SCHED_FLAG_KEEP_PARAMS

The other flag behaves differently.

<img width="665" alt="1709130182493" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/ee58c7a6-733c-4949-8877-ae1c61ae3e7a">

With this flag set, the code skips changes to policy, static_prio, and rt_prio. It appears to be intended for settings such as uclamp and latency_nice.

## Observations

The code is tightly coupled, with a lot of historical baggage. It could use a refactor.

* Using both flags preserves both policy and priority parameters.

* KEEP_POLICY alone still allows RT priority changes.

* I have yet to see the second flag used alone, though it should work in principle.










