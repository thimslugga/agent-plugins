# Why reference counting became necessary
## Overview
This note uses reference counting to make freeing objects safe under concurrent access. The fourth version shows the final implementation.

The problem is **how to free object memory safely under concurrent access while preserving performance**. Several approaches led to the reference-counting design now in use.

## The problem
An `idr` table holds each app's authorization information. The app's `uid` is the key, and the value is an `auth` pointer to the authorization object.

The IDR table provides interfaces for inserting, deleting, updating, and looking up entries.

Multiple tasks can access an `auth` object concurrently.

Consider this sequence.

A task obtains the `auth` pointer for its UID. The table entry is then removed and `kfree(auth)` runs. The task now holds a dangling pointer.

## Version 1 with a single global lock
A lock can guard access to `auth`. Take it before obtaining the pointer from the `idr` table and before calling `kfree`.
```c
main:
  lock()
  auth *dude = idr_remove(uid);
  kfree(dude);
  unlock();

task:
  lock();
  auth *dude = idr_find(); 
  do_sth_to_auth(dude);
  unlock();
```
A global lock makes access safe but performs poorly under contention. Tasks looking up their own authorization information in the IDR table must run serially.

## Version 2 with a lock inside each `auth` object
To allow concurrent access, try protecting each `auth` object with its own lock.
```
struct auth {
  ...
  lock auth_lock;
  ...
};
Tasks that access different `auth` objects can now run in parallel.
```
Ideally the code would use the lock like this.
```
task:
  lock();
  auth *dude = idr_find();
  unlock();
  
  lock(auth->auth_lock);
  do_sth_to_auth(dude);
  unlock(auth->auth_lock);
```
Freeing remains unsafe. `dude` can become a dangling pointer while `do_sth_to_auth` is running.

The main thread cannot take the per-object lock, call `kfree`, and release the lock, since the lock is stored inside the object being freed.

## Version 3 with a lock outside each `auth` object
```
task:
  lock();
  auth *dude = idr_find();
  unlock();
  
  lock(lock_for_dude);
  do_sth_to_auth(dude);
  unlock(lock_for_dude);
  
main()
  lock();
  auth *dude = idr_remove(uid);
  unlock();
  
  lock(lock_for_dude);
  kfree(dude);
  unlock(lock_for_dude);
```
The task's pointer cannot become invalid during `do_sth_to_auth`, but before entering the critical section the task has no way to tell whether the pointer is already dangling.

## Version 4 with a global lock, per-object locks, and reference counting
```
struct auth {
  ...
  lock auth_lock;
  refcount_t usage;
  ...
};

task:
  lock();
  auth *dude = idr_find(uid);
  if (!auth) {
    return;
  }
  refcount_inc(&dude->usage);  // get auth
  unlock();
  
  lock(&dude->auth_lock);
  do_sth_to_auth(dude);
  unlock(&dude->auth_lock);
  
  // put auth
  if (refcount_dec_and_test(&dude->usage)) {
    kfree(dude);
  }
  
 main:
  lock();
  auth *dude = idr_remove(uid);
  unlock();
  if (!dude)
    return;
    
  // put auth
  if (refcount_dec_and_test(&dude->usage)) {
    kfree(dude);
  }
```
`&auth->usage` starts at 1. A task takes a reference by incrementing the count and drops it when done. Deletion drops a reference too. The object is freed when the count reaches 0.

The fourth version preserves performance under heavy concurrency and makes `kfree` safe.

Two details matter.
1. Increment the reference count while holding the global lock.
2. The put operation is atomic and can run outside the lock.

## Reference
1. task_struct
2. driver/block/loop.c
3. driver/cpufreq/cpufreq.c
4. [kref.txt](https://www.kernel.org/doc/Documentation/kref.txt)
5. [csdn analysis](https://blog.csdn.net/qb_2008/article/details/6840387)
