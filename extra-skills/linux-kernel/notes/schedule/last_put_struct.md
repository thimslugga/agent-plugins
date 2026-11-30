## The final put_task_struct

Call stack
```sh
do_exit=>
  do_task_dead=>
    __schedule=>
      context_switch=>
        finish_task_switch=>
          put_task_struct_rcu_user
```

`do_exit` is an exported kernel function reached through an exit system call. It cleans up the calling thread and then triggers `__schedule`.

The path above is expected to make the final `put_task_struct` call.

Check whether the `task` usage count is 1 before the call. If it differs from 1, another feature probably called `get_task_struct` and still holds a reference.
