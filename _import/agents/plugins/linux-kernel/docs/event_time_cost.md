# How long common events take
# Why measure these events?
* To make traces easier to read
* To predict the timing of concurrent events
* To show off

# Observations
## Thread creation
Usually about 20–30 us.

## Thread wakeup
This measures enqueueing and **excludes time spent runnable after enqueueing**.

There are several paths. Set aside wakeups of threads that are already awake or already queued.

The longest path includes CPU selection at wakeup and generally takes about 2–10 us.

Capture a scheduler trace and measure the interval between `sched_waking` and `sched_wakeup`.

For end-to-end wakeup latency, include **time spent runnable after enqueueing**.

Time spent runnable after enqueueing varies widely.

A CPU waking from C1 usually takes about 15 us. With C2, that can rise to 150 us.

In C1, the CPU can run instructions immediately. In C2, it must return to C1 before it can run instructions. Waking from C2 to C0 can account for 100 us of that 150 us.

The time spent runnable after wakeup also depends on the current CPU frequency.

If the woken thread has low priority, it can stay runnable for a long time.

## pagefault
## ipc


# Approaches
# Insights
# Opinions
