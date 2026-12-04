## Using kernel lists
A kernel linked list uses two pointers embedded in a struct to link it to other objects of the same type. The member that holds the pointers is called `list_head`.

Think of a person who belongs to several organizations, such as a company, a basketball team, and a local political consultative committee. A struct can likewise have several `list_head` members for different lists and be looked up through any of them.

A list needs a head. Define it like this.
```c
struct list_head cluster_head;
```

Define an embedded list node like this.
```c
struct task_struct {

...

#ifdef CONFIG_SCHED_RTG
	int rtg_depth;
	struct related_thread_group	*grp;
	struct list_head		grp_list;
#endif

...

#ifdef CONFIG_PREEMPT_RCU
	int				rcu_read_lock_nesting;
	union rcu_special		rcu_read_unlock_special;
	struct list_head		rcu_node_entry;
	struct rcu_node			*rcu_blocked_node;
#endif /* #ifdef CONFIG_PREEMPT_RCU */

#ifdef CONFIG_TASKS_RCU
	unsigned long			rcu_tasks_nvcsw;
	u8				rcu_tasks_holdout;
	u8				rcu_tasks_idx;
	int				rcu_tasks_idle_cpu;
	struct list_head		rcu_tasks_holdout_list;
#endif /* #ifdef CONFIG_TASKS_RCU */

#ifdef CONFIG_TASKS_TRACE_RCU
	int				trc_reader_nesting;
	int				trc_ipi_to_cpu;
	union rcu_special		trc_reader_special;
	bool				trc_reader_checked;
	struct list_head		trc_holdout_list;
#endif /* #ifdef CONFIG_TASKS_TRACE_RCU */

	struct sched_info		sched_info;

	struct list_head		tasks;
  
  ...
}
```

Before using a list head, initialize it so that `prev` and `next` both point to the head itself.
```c
void init_clusters(void)
{
  ...
  INIT_LIST_HEAD(&cluster_head);
  ...
```

After allocating a struct with an embedded list node, initialize the node with `INIT_LIST_HEAD(&list_head_in_dude)`.

Add a node with `list_add(new, head)` or `list_add_tail(new, head)`.

Remove a node with `list_del(dude_to_delete)`. Removal is O(1) and works without looking up the list's `list_head`.

`list_del_init` is more common. It reinitializes `dude_to_delete` after unlinking it, which avoids problems if the node is reused.

To iterate over the list, look at `iter` and `tmp`.
```c
static void
insert_cluster(struct sched_cluster *cluster, struct list_head *head)
{
	struct sched_cluster *tmp;
	struct list_head *iter = head;

	list_for_each_entry(tmp, head, list) {
		if (cluster->max_power_cost < tmp->max_power_cost)
			break;
		iter = &tmp->list;
	}

	list_add(&cluster->list, iter);
}
```
Use `list_for_each_entry_safe` if you need to delete nodes while iterating.

See the example.

```c
int authority_remove_handler(int id, void *p, void *para)
{
	struct rtg_authority *auth = (struct rtg_authority *)p;
	struct task_struct *tmp;
	struct task_struct *next;
	int i;

	raw_spin_lock(&auth->auth_lock);
	auth->status = AUTH_STATUS_DEAD;

	/* delete all p in auth->tasks[NR_QOS] */
	for (i = 0; i < NR_QOS; ++i) {
		list_for_each_entry_safe(tmp, next, &auth->tasks[i], qos_list) {
			tmp->in_qos = 0;
			list_del_init(&tmp->qos_list);
		}
	}
	raw_spin_unlock(&auth->auth_lock);

	kfree(auth);

	return 0;
}
```
The kernel has plenty of examples to refer to. These operations cover the basics.



