## 0x00 WALT's event model

WALT is an event-driven load tracking model.

It is easier to follow from the runqueue's perspective.

Events on the runqueue trigger load updates.

Between two events, WALT accounts for the cycles that elapsed.

## 0x01 Cycles and energy

**Load reflects energy use. Cycle count is positively correlated with energy use and can serve as a proxy for it.**

This also relates to IPC.

The chain is

**Energy → cycles → instructions → work completed**

This resembles supplying energy to reduce entropy in a closed system, or supplying energy to the human body so it can do work.

IPC is the ratio of `instructions` to `cycles`.

IPC varies by CPU and workload, and can even vary with the CPU's frequency.

One way to improve efficiency is to get more cycles per unit of energy through fabrication process and architecture improvements.

Another is to get more instructions per cycle through hardware architecture and software improvements, increasing overall energy efficiency.

Improving energy efficiency remains a major goal.

## 0x02 Cycle accounting in WALT

WALT uses cycles to calculate load between events.

![1677119644641](https://user-images.githubusercontent.com/31315527/220809178-c7367e21-fefd-462e-9ccd-ca88a9400324.png)

This is where it performs the calculation.

![1677119688936](https://user-images.githubusercontent.com/31315527/220809273-888d61eb-ca46-4a1a-b1bf-73457f3aaf5d.png)

The code above shows the main steps.

`cycles_delta` is the number of CPU cycles that elapsed on this runqueue between events.

Divide cycles_delta by time_delta to get the average frequency for the interval.

Multiply average frequency divided by max_freq by the capacity of the runqueue's CPU.

The result reflects **how much of this CPU's capacity the work between the two events used**.

Task demand also uses this information.

The task uses the runqueue's cycle count when updating its demand.

![1677120154598](https://user-images.githubusercontent.com/31315527/220810151-472b13ae-c079-4ba1-a95f-9714b88dca40.png)

See `update_task_demand`.

## Effect of the cycle counter

Frequency changes no longer require a forced load update.

Without a cycle counter, load can only be estimated from elapsed time and the current frequency.

If the frequency changes without an accounting update, the frequency at the next update no longer represents the average for the whole interval.

This reduces accuracy.

Qualcomm's cycle counter reduces how often frequency changes need to trigger WALT load updates.

## Reference
[msm5.10-codeauora](https://source.codeaurora.org/quic/la/kernel/msm-5.10/)
