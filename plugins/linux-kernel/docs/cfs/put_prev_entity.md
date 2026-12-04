# Notes on put_prev_entity
`put_prev_entity` comes up often.

Its implementation can look odd at first.

<img width="749" alt="1680712480312" src="https://user-images.githubusercontent.com/31315527/230145911-cbb5186b-4cbb-4abb-86e3-9cc12642bb8e.png">

The name sounds like it removes the entity. Why does it enqueue it?

Its counterpart is `set_next_entity`.

The name sounds like an insertion, but the function dequeues the entity.

<img width="619" alt="1680712643972" src="https://user-images.githubusercontent.com/31315527/230146545-2fdb8dfa-bd94-42a8-8f74-2dda2fe1e6e4.png">

The code also checks `on_rq`.

What are these functions doing?

## A plausible explanation
**`put_prev_entity` puts the previously running task back in the red-black tree.**

**`set_next_entity` removes the task about to run from the red-black tree.**

If the previous task yielded the CPU without blocking, it stays on the runqueue, as indicated by `on_rq`.

Switching tasks on and off the CPU in this situation leaves `on_rq` unchanged.

If the task went through `deactivate_task`, `dequeue_task` already removed it from the tree, so there is no need to repeat the tree operations in put or set.



