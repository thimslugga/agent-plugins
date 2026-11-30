# Motivation
Provide a unified QoS mechanism on Linux.

The design should support these features.

1. Control several thread attributes, including latency, CPU allocation, time slice, and CPU selection.
2. Propagate QoS through mutexes, semaphores, and Binder.
3. Let threads move ahead in a queue.
4. Configure scheduling attributes, propagation, and queue priority at the global, process, and thread levels.
5. Make new scheduling attributes easy to add.


The `qos_entity` structure looks like this.

```
struct qos_entity {
  int owner;
  int qos_level;
  int attr_flag;
  int trans_flag;
  bool insert;
  bool is_trans;
};
```

Each task maintains a linked list of `qos_entity` objects. A task can have multiple entities assigned by different sources.

A `qos_entity` can propagate between `task_struct` instances.

# A simple example

When applying a thread's QoS label, take `attr_flag` and `trans_flag` from its `qos_entity` and use the system mapping table to compute the effective scheduling parameters.

# Example with two `qos_entity` objects
A thread has three execution stages, 1 through 3. System A assigns a QoS label for the thread's entire lifetime. System B assigns a QoS label that applies only during stage 2.

Stage 1 uses A's QoS, stage 2 uses both A's and B's, and stage 3 uses A's.

QoS is applied three times, when the thread is created, when stage 2 starts, and when stage 2 ends.

When stage 2 starts, two `qos_entity` objects are attached. For parameters that both entities specify, the larger value wins.

When stage 2 ends, one `qos_entity` is removed. Apply the scheduling parameters from A's `qos_entity` again.

# Propagation example
When QoS propagates, the receiving thread gains a propagated `qos_entity`. The scheduling parameters are recomputed using the original and new entities. When propagation ends, only the original entity remains, and its parameters are restored.

The same rule applies to propagation across multiple levels.

# `qos_entity` attributes developers can change
Developers can set only `level`.
The system sets queue priority, propagation, and supported attributes.

# Summary
A thread can have several `qos_entity` objects from different modules or from propagation.

Before applying the scheduling parameters, compute them from the rules of each entity.
