## Compile

```
git clone https://github.com/bminor/glibc/tree/release/2.37/master
```

must build in another dir
```
mkdir build
cd build
```

prefix must be config
```
export glibc_install="$(pwd)/install"
../configure --prefix "$glibc_install"
make
make install
```

If you use Bear, make sure it generates `compile_commands.json` in the right location.
```
bear -o ../compile_commands.json make
```

## Notes
The code carries a lot of historical baggage and is tedious to read.

[musl-libc](https://git.musl-libc.org/cgit/musl) is easier to read.

## Reference
[glibc](https://www.gnu.org/software/libc/)

[glibc-wiki](https://en.wikipedia.org/wiki/Glibc)
