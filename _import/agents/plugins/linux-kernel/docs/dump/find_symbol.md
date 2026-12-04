# Locate the source of a problem
## If you have a disassemblable .o file
```
aarch64-linux-gnu-objdump -D -l -g -S xxx.o > dude_test.txt
```

## If the .o file is unusable but you have vmlinux
```
nm vmlinux | grep dude_symbol_name
```
First, use this command to find the symbol's address.

Then **calculate the offset**.

After you calculate it, run the following.

```
addr2line -fCpie vmlinux ffffffc0101d2c94
```

Replace the address in the command with the value you calculated.

## Use vmlinux directly with GDB
```
aarch64-linux-gnu-gdb vmlinux
```
In GDB, run the following.
```
disas /m symbol+100,symbol+200
```
The numbers 100 and 200 are the starting and ending offsets, in decimal.

For a short symbol, use this command.
```
disas /m symbol
```
Or use this one.
```
disas symbol
```
If the output fills the screen, press Enter to continue.

**An inlined function can cause the source location to jump elsewhere. The line number near the middle of the display may be the one you want, but you may have to infer it.**

You can also inspect struct layout.

`p &((struct xxxx*)0)->yyy` gives the offset of a member from the start of the struct.

For example:

```
p &((struct task_struct*)0)->se.group_node
```
p is short for print.
