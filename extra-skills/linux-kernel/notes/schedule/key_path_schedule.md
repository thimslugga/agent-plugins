# The main scheduler path
![355e00e0368f040af271ae6e5e82954](https://user-images.githubusercontent.com/31315527/215656911-5ef0b649-f2b7-493d-a914-960514e641e6.png)

The main operations are listed below.

* Deactivate `prev` when it is dequeued to sleep.
* `pick_next`
* Update rq-curr.
* `context_switch`

The diagram shows when the key variables `on_rq/on_cpu` change.

Use it to look up the value at each point in the scheduling path when debugging.
