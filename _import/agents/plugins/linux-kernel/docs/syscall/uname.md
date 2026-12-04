# Get kernel information with uname

The system call is implemented in `kernel/sys.c`.

<img width="668" alt="1705498984305" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/a48351a7-658b-489a-bb92-5d39fbeec31a">

It copies the data from utsname() back to userspace.

<img width="449" alt="1705499031635" src="https://github.com/Rust401/OS-kernel-dev-config/assets/31315527/4fe60c5a-0368-4693-9843-f11a6d84d743">

That's it.

